"""League-scoped, recorded player-week scoring and comparison presentation."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from services.player_comparison import player_matches
from services.player_evidence import bind_retained_actuals
from services.player_statistics import game_samples, scoring_ranks
from src.core.data_platform import data_platform
from src.core.data_platform.storage import SnapshotWarehouse
from src.core.intelligence.season_calendar import season_calendar
from src.core.player_value_projection.sleeper_actuals import scoring_identity
from src.ui.club import game_averages, substitution_board
from tests.test_player_actions import facts_fixture, player_app


def sample_data():
    data = facts_fixture()
    league = data["league"]
    league.setdefault("settings", {}).update(start_week=1, last_scored_leg=3)
    settings = data["scoring_settings"] = {"rec": 1.0, "st_ff": 2}
    league["scoring_settings"] = settings
    fingerprint = scoring_identity(settings)
    ids = ("4984", "10225", "free")
    games = {
        pid: {"non_sleeper_analysis": {"windows": [
            dict(label="Season Average", season=2026, weeks=[1, 3],
                 observation_count=2, scored_count=0, fantasy_points=None,
                 missing_components=["st_ff"])]}}
        for pid in ids}
    data["canonical_player_production"] = dict(league_id=league["league_id"], season=2026,
        completed_week_boundary=3, scoring_fingerprint=fingerprint, players=games)
    data["season_matchups"] = dict(methodology="matchup-season-presentation-v1", league_id=league["league_id"],
        season=2026, calendar_reference=season_calendar(league)["reference"], semantic_generation="m1",
        scoring_fingerprint=fingerprint, weeks={
            str(w): dict(availability="available", rows=[dict(roster_id=1, players=list(ids),
                        players_points=dict(zip(ids, values)))])
            for w, values in enumerate(([0, -2, 8], [87, 99, 100], [-2, 0, 6]), 1)})
    bind_retained_actuals(data, expected_league_id=league["league_id"])
    return data


class PlayerStudioTests(TestCase):
    def test_recorded_results_require_game_evidence_and_share_ranks(self):
        data = sample_data()
        snap = deepcopy(data["canonical_player_production"])
        samples = game_samples(data)
        self.assertEqual(samples["4984"].games, ((1, 0), (3, -2)))
        self.assertEqual(samples["4984"].ppg, -1)
        self.assertEqual(scoring_ranks(data, samples, "4984")["Overall"], (2, 3))
        self.assertEqual(scoring_ranks(data, samples, "10225")["Overall"], (2, 3))
        self.assertEqual(game_averages(data, [{"id": "4984"}])["4984"][0], -1)
        self.assertEqual(snap, data["canonical_player_production"])
        data["season_matchups"]["semantic_generation"] = "m2"
        self.assertFalse(game_samples(data))
        data["season_matchups"]["weeks"]["3"]["rows"][0]["players_points"]["4984"] = 6
        bind_retained_actuals(data, expected_league_id=data["league"]["league_id"])
        self.assertEqual(game_samples(data)["4984"].ppg, 3)

    def test_missing_is_not_zero_and_provisional_duplicate_and_foreign_samples_fail_closed(self):
        data = sample_data()
        pub = data["canonical_player_production"]
        native = pub["sleeper_actuals"]
        scores = native["players"]["4984"]
        scores[0]["points"] = None
        partial = game_samples(data)["4984"]
        self.assertEqual((partial.ppg, partial.unmatched), (-2, 1))
        scores[-1]["state"] = "provisional"
        self.assertNotIn("4984", game_samples(data))
        scores[-1]["state"] = "completed"
        scores.append(dict(scores[-1], points=3))
        self.assertNotIn("4984", game_samples(data))
        for source, key, different in ((data["season_matchups"], "season", "2025"),
                                       (data["season_matchups"], "scoring_fingerprint", None),
                                       (native, "season", "2025"), (native, "league_id", "other"),
                                       (native, "scoring_fingerprint", "foreign"),
                                       (pub, "completed_week_boundary", None),
                                       (data["scoring_settings"], "rec", 0.5)):
            with self.subTest(key=key):
                old = source[key]
                source[key] = different
                self.assertFalse(game_samples(data))
                source[key] = old

    def test_live_profile_and_comparison_use_the_same_observations(self):
        data = sample_data()
        with patch.object(data_platform, "warehouse", SnapshotWarehouse()), TestClient(player_app(data)) as client:
            page = client.get("/players/4984?week=3")
            self.assertEqual(page.status_code, 200)
            self.assertIn("-1.00", page.text)
            self.assertIn("Week 3", page.text)
            self.assertIn("0.00", page.text)
            self.assertIn("PPG", page.text)
            compare = client.get("/players/4984?week=3&compare=10225")
            self.assertIn("Trey McBride", compare.text)
            self.assertIn("Josh Allen", compare.text)
            self.assertIn("Different positions", compare.text)
            self.assertIn("Week 3 projections", compare.text)
            self.assertIn("Gap 0.00", compare.text)
            self.assertIn("Remove comparison", compare.text)
            self.assertIn("Replace", compare.text)
            self.assertEqual(client.get("/players/4984?compare=free&comparison_league=foreign").status_code, 409)
            self.assertIn("Trey McBride", client.get("/players/4984?compare=choose&find=McB").text)
            self.assertIn("No matching players", client.get("/players/4984?compare=choose&find=zzzzz").text)
            self.assertIn("samples differ", client.get("/players/4984?compare=missing").text)

    def test_duplicate_names_punctuation_and_excluded_identity(self):
        data = dict(players={pid: {"full_name": "D’Andre Example Jr."} for pid in ("1", "2", "3")})
        self.assertEqual([r[1] for r in player_matches(data, "1", "D'Andre")], ["2", "3"])
        self.assertEqual(len(player_matches(data, "", "DAndre Example Jr")), 3)

    def test_home_does_not_promote_expired_early_or_automatic_lineup_comparisons(self):
        from datetime import datetime, timedelta, timezone
        from services.front_office_brief import first_action

        now = datetime(2026, 12, 24, 17, tzinfo=timezone.utc)
        for hours, expiry, actionable, mode, show in (
            (48, 1, True, 'manual', True), (49, 1, True, 'manual', False),
            (3, 0, True, 'manual', False), (0, 1, True, 'manual', False),
            (3, 1, False, 'manual', False), (3, 1, True, 'best_ball', False),
        ):
            with self.subTest(hours=hours, expiry=expiry, actionable=actionable, mode=mode):
                plan = dict(kickoff_deadline=(now + timedelta(hours=hours)).isoformat(),
                            valid_until=(now + timedelta(minutes=expiry)).isoformat(),
                            actionable=actionable)
                action = first_action({"roster_id": 1}, 17, plan, [], [], now=now, format_=mode)
                self.assertEqual(bool(action), show)
                if show:
                    self.assertEqual(action["href"], "/teams/1#lineup-action")

    def test_six_assignments_expose_personnel_retaining_the_chain(self):
        people = [dict(player_id=str(i), name=f"Player {i}") for i in range(1, 8)]
        changes = [dict(slot="FLEX", out=old, **{"in": new}, availability="questionable" if i == 5 else None)
                   for i, (old, new) in enumerate(zip(people, people[1:]))]
        html = substitution_board(dict(state="actionable", actionable=True, changes=changes, gain=3.8))
        top = html.split("<details>")[0]
        self.assertIn("Player 7 is questionable", top)
        self.assertIn("Player 1", top)
        self.assertNotIn("Player 4", top)
        self.assertEqual(html.count('class="club-change"'), 6)
        self.assertNotIn("3.80", html)
