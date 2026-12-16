"""Matched packages, identical Market values and scoped manager observations."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch

from services.trade_intelligence import evaluate_trade_request
from services.trade_search_policy import rank_key
from src.core.fois.facts import TradeFact
from src.core.fois.identity import canonical_league_identity, identity_from_team
from src.core.front_office_evidence.service import assemble_front_office_evidence
from src.core.gm_behavioral_intelligence.negotiation import repeated_patterns, trade_side_patterns
from src.core.gm_behavioral_intelligence.service import GMBehavioralIntelligenceService
from src.core.intelligence.manager_evidence import begin_preparation, end_preparation, publish_rows
from src.core.trade_intelligence.engine.trade_generator import generate_proposals
from src.core.trade_intelligence.evidence_context import build_trade_evidence_context
from src.core.trade_intelligence.models import TradeAsset
from tests import test_trade_endorsement_integrity as endorsement
from tests import test_trade_package_adjustment as package


TODAY = datetime.now(timezone.utc).date()


def trade(index, *, incoming=("PICK-2028-R1-ORIG4",), outgoing=("P123",),
          incoming_ages=(), outgoing_ages=(), positions=(), complete=True):
    stamp = (TODAY - timedelta(days=index + 1)).isoformat()
    return TradeFact(
        f"deal{index}", TODAY.year, None, occurred_at=stamp + "T19:00:00+00:00",
        incoming_asset_ids=incoming, outgoing_asset_ids=outgoing,
        incoming_asset_types=tuple("pick" if x.startswith("PICK-") else "player" for x in incoming),
        outgoing_asset_types=tuple("pick" if x.startswith("PICK-") else "player" for x in outgoing),
        incoming_ages=incoming_ages, outgoing_ages=outgoing_ages,
        incoming_positions=positions, quarterback_format="1QB/0SF", package_terms_complete=complete,
        evidence_references=(f"fixture-side-{index}",), history_generation="prepared-fixture",
    )


def profile(rows):
    return {"trade_patterns": trade_side_patterns(rows, "4")}


def publish(data, rows):
    league = data["league"]
    team = data["teams"][1]
    identity = identity_from_team(canonical_league_identity(league), team)
    evidence = assemble_front_office_evidence(
        league_id=str(league["league_id"]), franchise_id=identity.franchise_id,
        gm_id=identity.gm_id, trades=rows,
    )
    behavior = GMBehavioralIntelligenceService().build_profile(evidence=evidence, trades=rows)
    token = begin_preparation(data)
    try:
        publish_rows(data, "front_office_evidence", {"2": evidence.contract()})
        publish_rows(data, "gm_behavioral_intelligence", {"2": behavior.contract()})
    finally:
        end_preparation(token)


def asset(key, owner, *, kind="player", price=100, position="WR", round_number=None, age=23):
    return TradeAsset(
        key, kind, key, position if kind == "player" else None,
        price, None, price, None, 0, owner,
        trade_value=price, round=round_number, age=age,
    )


class PersonalizedTradeBehaviorTests(TestCase):
    def test_exact_picks_recent_counts_scope_and_older_opposite(self):
        recent = [trade(i) if i < 4 else trade(i, incoming=("P456",)) for i in range(6)]
        old = [trade(i, incoming=("P123",), outgoing=("PICK-2027-R1-ORIG4",)) for i in range(6, 12)]
        p = profile(recent + old)
        patterns = repeated_patterns(p, as_of=TODAY)
        self.assertIn("first_in", patterns.eligible)
        self.assertNotIn("first_out", patterns.eligible)
        self.assertEqual(p["trade_patterns"]["rounds"]["out_original"], 6)
        self.assertEqual(patterns.match([asset("2028-R1-4", 1, kind="pick", round_number=1)], [asset("p", 2)]), ("first_in",))
        self.assertEqual(patterns.match([asset("2028-R3-4", 1, kind="pick", round_number=3)], [asset("p", 2)]), ())
        self.assertIn("4 of 6 recent", patterns.describe(("first_in",)))
        self.assertIn("6 of 6 earlier", patterns.describe(("first_in",)))

    def test_spending_picks_for_older_players_and_age_changes(self):
        p = profile([trade(i, incoming=("P123",), outgoing=("PICK-2028-R1-ORIG4",),
                           incoming_ages=(29.5,)) for i in range(5)])
        patterns = repeated_patterns(p, as_of=TODAY)
        pick = asset("2028-R1-4", 2, kind="pick", round_number=1)
        self.assertIn("picks_for_veteran", patterns.match([asset("player", 1, age=29)], [pick]))
        self.assertNotIn("picks_for_veteran", patterns.match([asset("player", 1, age=24)], [pick]))
        self.assertIn("aged 28 or older in 5 of 5", patterns.describe(("picks_for_veteran",)))

    def test_developmental_age_and_consolidation_have_independent_receipts(self):
        young = [trade(i, incoming=("P123",), outgoing=("P22", "PICK-2028-R2-ORIG4"),
                       incoming_ages=(22.8,), positions=("QB",)) for i in range(6)]
        matches = repeated_patterns(profile(young), as_of=TODAY, quarterback_format="1QB/0SF")
        incoming = [asset("qb", 1, position="QB")]
        outgoing = [asset("p1", 2), asset("p2", 2)]
        self.assertIn("consolidate", matches.match(incoming, outgoing))
        self.assertIn("young_in", matches.match(incoming, outgoing))
        self.assertIn("position_QB", matches.match(incoming, outgoing))
        superflex = repeated_patterns(profile(young), as_of=TODAY, quarterback_format="1QB/1SF")
        self.assertNotIn("position_QB", superflex.match(incoming, outgoing))
        self.assertIn("young_in", superflex.match(incoming, outgoing))

    def test_sparse_empty_partial_duplicate_and_old_records(self):
        cases = (
            (), (trade(1),),
            (trade(1), trade(1), trade(2), replace(trade(2), incoming_ages=(30,))),
            tuple(trade(i, complete=i < 2) for i in range(6)),
            tuple(trade(i + 390) for i in range(6)),
        )
        for rows in cases:
            with self.subTest(n=len(rows)):
                self.assertFalse(repeated_patterns(profile(rows), as_of=TODAY).eligible)
        p = profile([trade(1)] * 6)
        self.assertEqual(p["trade_patterns"]["recorded"], 1)
        self.assertEqual(repeated_patterns(p, as_of=TODAY).describe(), "")

    def test_initial_construction_uses_equal_cost_history_and_exact_locks(self):
        match = repeated_patterns(profile([trade(i) for i in range(5)]), as_of=TODAY).match
        earlier_label = asset("a-player", 1)
        first = asset("z-first", 1, kind="pick", round_number=1)
        target = asset("their-player", 2)

        def first_offer(pool, **extra):
            return generate_proposals(1, 2, pool, (target,), required_received_asset_id=target.asset_id,
                                      construction_only=True, **extra)[0]

        neutral = first_offer((earlier_label, first))
        contextual = first_offer((earlier_label, first), construction_preference=match)
        self.assertEqual(neutral.assets_sent, (earlier_label,))
        self.assertEqual(contextual.assets_sent, (first,))
        self.assertEqual(neutral.assets_received, contextual.assets_received)
        cheaper = replace(earlier_label, trade_value=99)
        self.assertEqual(first_offer((cheaper, first), construction_preference=match).assets_sent, (first,))
        self.assertEqual(first_offer((replace(first, trade_value=101), earlier_label),
                                     construction_preference=match).assets_sent, (earlier_label,))
        self.assertEqual(first_offer((first, earlier_label), construction_preference=match,
                                     required_sent_asset_id=earlier_label.asset_id).assets_sent, (earlier_label,))

    def test_shop_mirrors_counterparty_receiving_the_exact_target(self):
        recent = [trade(i, incoming=("P123",), outgoing=("PICK-2028-R1-ORIG4",),
                        incoming_ages=(30,)) for i in range(5)]
        match = repeated_patterns(profile(recent), as_of=TODAY).match
        veteran = asset("veteran", 1, age=30)
        player = asset("a-player", 2)
        first = asset("z-first", 2, kind="pick", round_number=1)
        rows = generate_proposals(1, 2, (veteran,), (player, first), required_sent_asset_id=veteran.asset_id,
                                  construction_only=True, construction_preference=match)
        self.assertEqual(rows[0].assets_sent, (veteran,))
        self.assertEqual(rows[0].assets_received, (first,))

    def test_hard_market_and_partner_gates_remain_before_tie_break(self):
        def rank(row_id, match, ratio=1):
            return {"proposal": {}, "evaluation": {
                "recommendation": "WORTH PURSUING", "values": {"ratio": ratio},
                "dimensions": {"league_partner_context": {"manager_ordering_match": match}},
                "provenance": {"evaluation_id": row_id},
            }}

        a, b = rank("a", False), rank("b", True)
        self.assertLess(rank_key(b), rank_key(a))
        self.assertLess(rank_key(a), rank_key(rank("b", True, 1.25)))
        self.assertLess(rank_key(a), rank_key(rank("b", False)))

    def fixture(self, subclass):
        fixture = subclass()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        for i, team in enumerate(fixture.data["teams"], 1):
            team["owner_id"] = f"fixture-owner-{i}"
        return fixture

    def test_identical_400_exchange_shows_history_with_unchanged_bilateral_results(self):
        f = self.fixture(endorsement.EndorsementIntegrityTests)
        f.configure(sent=400, received=400, delta=4, spare_qb=False)
        before = f.evaluate(strategy="RETOOL")
        rows = [trade(i, incoming=("P123",), positions=("QB",), incoming_ages=(30,)) for i in range(6)]
        publish(f.data, rows)
        after = f.evaluate(strategy="RETOOL")
        for key in ("values", "market_evidence", "recommendation", "legal", "generated_trade_eligible", "lineup_impact", "package_adjustment"):
            self.assertEqual(before[key], after[key], key)
        history = after["dimensions"]["league_partner_context"]
        self.assertTrue(history["manager_ordering_match"])
        self.assertIn("6 of 6 recent recorded deals", history["package_history_match"])
        for group, gain in (("active", 4), ("partner", 8)):
            self.assertEqual(after["dimensions"]["strategic_fit"][group]["production_evidence"]["mean_weekly_delta"], gain)
        # Only their real current need changes. Keep the same owner and trade facts.
        f.publisher.points["2qb"] = 28
        f.publisher.publish()
        publish(f.data, rows)
        changed = f.evaluate(strategy="RETOOL")
        self.assertEqual(after["values"], changed["values"])
        self.assertNotEqual(after["dimensions"]["strategic_fit"]["partner"]["production_evidence"]["mean_weekly_delta"],
                            changed["dimensions"]["strategic_fit"]["partner"]["production_evidence"]["mean_weekly_delta"])
        self.assertEqual(history["package_history_match"], changed["dimensions"]["league_partner_context"]["package_history_match"])
        f.data["teams"][1]["owner_id"] = "replacement"
        self.assertFalse(build_trade_evidence_context(f.data).behavior_by_roster)

    def test_burrow_best_ball_rejection_survives_repeated_exact_pick_and_qb_match(self):
        f = self.fixture(package.TradePackageAdjustmentTests)
        baseline = f.evaluate()
        rows = tuple(replace(trade(i, incoming=("PICK-2028-R3-ORIG4", "QB1"), positions=("QB",)),
                             quarterback_format="1QB/1SF") for i in range(6))
        publish(f.data, rows)
        revised = f.evaluate()
        self.assertEqual(revised["values"]["sent"], 1166)
        self.assertEqual(revised["values"]["received"], 1166)
        self.assertEqual(baseline["recommendation"], revised["recommendation"])
        self.assertFalse(revised["generated_trade_eligible"])
        self.assertAlmostEqual(revised["lineup_impact"]["partner"]["delta"], -20.05, places=2)
        context = revised["dimensions"]["league_partner_context"]
        self.assertTrue(context["package_history_match"])
        self.assertFalse(context["manager_ordering_match"])

    def test_closed_window_retains_manual_evaluation_and_descriptive_history(self):
        f = self.fixture(package.TradePackageAdjustmentTests)
        f.data["league"]["status"] = "in_season"
        f.data["league"]["settings"]["trade_deadline"] = 9
        publish(f.data, [trade(i, incoming=("PICK-2028-R3-ORIG4",), positions=("QB",)) for i in range(5)])
        result = evaluate_trade_request(f.data, dict(
            active_roster_id=1, partner_roster_id=2, assets_sent=["nix", "young", "2028-R3-1"],
            assets_received=["burrow", "skattebo"], strategy="WIN NOW",
        ), projection_reader=f.projections)["evaluation"]
        self.assertTrue(result["legal"])
        self.assertIn("closed", str(result["decision_context"]["lineup_timing"]).lower())
        self.assertIn("5 of 5 recent", result["dimensions"]["league_partner_context"]["package_history_match"])
        self.assertFalse(result["dimensions"]["league_partner_context"]["manager_ordering_match"])

    def test_review_history_renders_through_real_calculator_at_four_widths(self):
        from tests import test_trade_decision_http_browser as browser_fixtures

        f = self.fixture(endorsement.EndorsementIntegrityTests)
        f.configure(sent=400, received=400, delta=4, spare_qb=False)
        f.data["teams"][1]["team_name"] = "A Very Long Recorded Counterparty Franchise Name"
        f.publisher.publish()
        publish(f.data, [trade(i, incoming=("P123",), positions=("QB",), incoming_ages=(30,)) for i in range(6)])
        harness = browser_fixtures.DecisionHTTPBrowserTests()
        harness.setUp()
        self.addCleanup(harness.doCleanups)
        harness.data, harness.f = f.data, f.publisher
        self.enterContext(patch("services.trade_intelligence._trade_projection_service", return_value=f.publisher.reader))
        self.enterContext(patch("src.core.projection_intelligence.projection_service", f.publisher.reader))
        for width, height in ((320, 500), (390, 720), (430, 860), (1280, 850)):
            with self.subTest(width=width), harness.browser(width, height) as page:
                harness.ready(page)
                page.select_option("#trade-partner", "2")
                page.select_option("#trade-strategy", "RETOOL")
                harness.select(page, "sent", "1q")
                harness.select(page, "received", "2w")
                page.get_by_role("button", name="Evaluate Trade", exact=True).click()
                page.get_by_text("Similar past deals:", exact=False).first.wait_for()
                before = len(harness.responses)
                summary = page.locator("#trade-result summary").filter(has_text="Why this partner?")
                self.assertEqual(summary.count(), 1)
                summary.focus()
                if width < 500:
                    summary.click()
                else:
                    summary.press("Enter")
                self.assertTrue(summary.evaluate("el => el.parentElement.open"))
                text = summary.locator("..").inner_text()
                self.assertIn("6 of 6 recent recorded deals", text)
                self.assertIn("Their main concern:", page.locator("#trade-result").inner_text())
                self.assertEqual(len(harness.responses), before)
                self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
