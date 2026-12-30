"""Explicit, account-bound planning. A GET never saves, refreshes or runs Trade."""
from src.ui import customer_experience as cx

import json
from urllib.parse import parse_qsl
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from components import scenarios as ui
from routes.trade_shortlist import _account, _binding, _check_binding
from services.scenario_planner import Preview, market_key, now
from src.core.intelligence.trade_window import planning_window
from src.core.team_identity import canonical_team_name
from services.strategy_session import COOKIE, selected_strategy
from services.personal_rankings import (
    personal_values,
    build_universe,
    PersonalRankingError,
    RELATIVE_METHOD,
)
from src.core.accounts.personal_store import load_personal
from src.core.accounts import scenarios as store, trade_shortlist
from src.core.accounts.scenarios import Conflict
from src.core.request_execution import run_manager_read
from src.platform.league_context import current_league_context
from src.platform.trade_execution import (
    run_trade_operation,
    TradeSearchDeferred,
    TradeSearchTimedOut,
)


def incoming(entry, m, year):
    p = entry["proposal"]
    summary = entry["summary"]
    base = entry.get("baseline") or {}
    if (
        p["active_roster_id"] != m.roster_id
        or str(base.get("league")) != m.league_id
        or str(base.get("season")) != str(year)
        or not all(
            isinstance(p[k], list)
            and 1 <= len(p[k]) <= 24
            and all(isinstance(i, str) and len(i) < 100 for i in p[k])
            for k in ("assets_sent", "assets_received")
        )
    ):
        raise Conflict(
            "Confirm this offer in Trade for the active league and season first."
        )
    date = entry.get("when") or (entry.get("context") or {}).get("identity", {}).get(
        "captured_at"
    )
    original = " · ".join(
        str(x)[:90]
        for x in [
            cx.readable_time(date),
            summary.get("mode"),
            summary.get("strategy"),
            summary.get("verdict"),
        ]
        if x
    )
    if type(base.get("week")) is int:
        original += " · Week " + str(base["week"])
    for field, title in (
        ("neutral", "Market"),
        ("personal", summary.get("methodLabel") or "Custom"),
    ):
        row = summary.get(field) or {}
        if all(type(row.get(k)) in (float, int) for k in ("sent", "received")):
            original += (
                f" · {str(title)[:50]} sent {row['sent']}, received {row['received']}"
            )
    advice = trade_shortlist.recorded_advice(
        entry.get("evaluation") or {}, p["assets_sent"], summary
    )
    return dict(
        kind="trade",
        give=list(map(market_key, p["assets_sent"])),
        get=list(map(market_key, p["assets_received"])),
        other=str(int(p["partner_roster_id"])),
        original=original,
        **({'original_advice': advice} if advice else {}),
    )


def create_scenario_router(*, storage, page, require_data, market_reader):
    router = APIRouter()

    async def respond(request, pairs=None):
        account = _account()
        m = account.membership
        query = request.query_params
        fields = dict(pairs or [])
        op = fields.get("op") if pairs is not None else None
        if pairs is not None:
            _check_binding(account, fields.get("binding"))
            if not op:
                raise HTTPException(400, "Choose a scenario action.")

        def run():
            db = storage()
            data = require_data()
            league = data["league"]
            season = str(league.get("season", ""))
            if (
                str(league.get("league_id")) != m.league_id
                or not season.isdecimal()
                or (pairs is not None and fields.get("season") != season)
                or query.get("league", m.league_id) != m.league_id
            ):
                raise PermissionError
            rid = m.roster_id
            rows = [t for t in data["teams"] if t["roster_id"] == rid]
            if len(rows) != 1:
                raise PermissionError
            ctx = dict(
                hidden=dict(
                    binding=_binding(account),
                    csrf_token=account.csrf_token,
                    season=season,
                ),
                goal=selected_strategy(request.cookies.get(COOKIE), m.league_id, rid)
                or "BALANCED",
                league=league.get("name") or "Active league",
                name=canonical_team_name(rows[0]),
                window=planning_window(league, data.get("week")),
            )
            from services.offseason_plan import scenario_focus

            handoff = fields if op == "create" else query if not op else {}
            if handoff.get("offseason_player") or handoff.get("offseason_pick"):
                ctx["offseason_focus"] = scenario_focus(data, rid, handoff)
                ctx["offseason_unconfirmed"] = not ctx["offseason_focus"]
            if not op and query.get("offseason_goal") in ui.GOALS:
                ctx["goal"] = query["offseason_goal"]

            def view(body):
                result = page("Scenario Planner", ui.shell(ctx, body))
                result.headers["Cache-Control"] = "private, no-store"
                return result

            sid = fields.get("sid", "") if op else query.get("sid", "")
            ids = (
                [sid]
                if sid
                else (
                    [query[f"plan{i}"] for i in range(store.CAP) if f"plan{i}" in query]
                    if not op
                    else []
                )
            )
            plans = store.read(db, account, season, ids)
            if not ids and not op:
                return view(ui.home(ctx, plans))
            doc = plans[0] if sid else None
            rev = int(fields.get("revision", 0))
            if doc and op and rev != doc["revision"]:
                raise Conflict("Another edit was saved. Reopen the latest version.")

            def save(new, copy=False, operation="save"):
                key = store.write(
                    db,
                    account,
                    season,
                    new,
                    sid="" if copy else sid,
                    revision=rev,
                    stamp=now(),
                    operation=operation,
                )
                destination = {}
                if op == "create" and (selected := ctx.get("offseason_focus")):
                    destination = dict(kind=selected["kind"], **selected["query"])
                    if selected.get("other"):
                        destination["other"] = selected["other"]
                return RedirectResponse(
                    ui.address(sid=key, **destination) if key else ui.PATH,
                    303,
                    headers={"Cache-Control": "private, no-store"},
                )

            if doc and op == "delete" and fields.get("confirm") == "yes":
                return save(doc, operation="delete")
            if doc and op == "undo":
                return save(doc, operation="undo")
            if doc and op == "duplicate":
                return save(dict(doc, name=("Copy of " + doc["name"])[:64]), True)
            runtime = current_league_context()
            service = (
                runtime.projection
                if runtime and runtime.league_id == m.league_id
                else None
            )
            if runtime is None and data.get("team_strength"):
                from src.core.projection_intelligence import projection_service

                service = projection_service
            personal = load_personal(db, account.account_id, m.league_id, rid)
            method = ""
            custom = None
            if personal and market_reader:
                try:
                    prices = personal_values(
                        personal,
                        build_universe(
                            data,
                            market_reader(),
                            requested_ids=personal.get("order") or [],
                        ),
                    )
                    custom = prices["values"]
                    method = (
                        "Relative Priced-Order"
                        if prices["method"] == RELATIVE_METHOD
                        else "Absolute Slot"
                    )
                except PersonalRankingError:
                    method = "Check missing prices in My DTOS"
            sim = Preview(data, rid, service, custom, method)
            ctx["hidden"]["basis"] = sim.signature
            if not op and not sid:
                return view(ui.comparison(ctx, plans, [sim.changes(p) for p in plans]))
            stale = sim.changes(doc) if doc else []
            moves = list(doc["moves"]) if doc else []
            if not op:
                if stale or "kind" not in query:
                    return view(ui.plan(ctx, doc, stale))
                index = int(query.get("edit", len(moves)))
                if not 0 <= index <= len(moves) or query["kind"] not in ui.TYPES:
                    raise ValueError
                sim.replay(moves[:index])
                return view(
                    ui.editor(
                        ctx,
                        doc,
                        sim,
                        query,
                        index,
                        trade_shortlist.read(db, account)
                        if query["kind"] == "trade"
                        else [],
                    )
                )
            if op in ("offer", "shortlist", "import"):
                if op == "shortlist":
                    saved = trade_shortlist.read(db, account, fields["offer"])
                    if not saved:
                        raise PermissionError
                    entry = saved[0]["snapshot"]
                    evaluation = entry["context"]["evaluation"]
                    entry = dict(
                        evaluation={
                            "provenance": {"evaluation_id": evaluation["provenance"]["evaluation_id"]},
                            "decision_context": {"franchise_decision": (evaluation.get("decision_context") or {}).get("franchise_decision")},
                            "decision_depth": evaluation.get("decision_depth"),
                            "offer_comparison": evaluation.get("offer_comparison"),
                        },
                        proposal=entry["proposal"],
                        summary={
                            k: entry["summary"].get(k)
                            for k in [
                                "mode",
                                "strategy",
                                "verdict",
                                "neutral",
                                "personal",
                                "methodLabel",
                                "partnerReason",
                            ]
                        },
                        baseline=entry["baseline"],
                        when=saved[0]["evaluated_at"],
                    )
                else:
                    entry = json.loads(fields["packed"])
                imported = incoming(entry, m, season)
                if op != "import":
                    return view(
                        ui.import_review(
                            ctx,
                            plans,
                            sim,
                            imported,
                            json.dumps(entry),
                            doc,
                            fields.get("index"),
                        )
                    )
            if not doc and op not in ("import", "create"):
                raise PermissionError
            if op != "create" and fields.get("basis") != sim.signature:
                raise Conflict(
                    "Your league changed while editing. Review the latest team before saving."
                )
            name = doc["name"] if doc else fields["name"]
            goal = doc["goal"] if doc else fields["goal"]
            if op in ("preview", "refresh"):
                revised = sim.plan(("Updated " + name)[:64], goal, moves)
                if op == "preview":
                    review = (
                        ui.summary(revised)
                        + ui.moves(ctx, revised, True)
                        + ui.form(ctx, "refresh", "Save updated copy", doc)
                    )
                    return view(
                        ui.card("Review changes before saving", review)
                        + ui.link(ui.address(sid=sid), "Keep original")
                    )
                return save(revised, True)
            if stale:
                raise Conflict(
                    "This plan uses older data. Review an updated copy first."
                )
            index = int(fields.get("index", len(moves)))
            if not 0 <= index <= len(moves):
                raise ValueError
            if op == "evaluate":
                move = moves[index]
                if move["kind"] != "trade" or doc["steps"][index].get("error"):
                    raise Conflict("Repair this package first.")
                sim.replay(moves[:index])
                try:
                    assessment = sim.trade_check(move, goal, bool(index))
                except (ValueError, RuntimeError) as exc:
                    raise Conflict(
                        "Trade could not verify both rosters and projections. The modeled move is unchanged."
                    ) from exc
                return doc, assessment, index
            if op == "rename":
                name, goal = fields["name"], fields["goal"]
            elif op == "reset":
                moves = []
            elif op == "remove":
                moves.pop(index)
            elif op in ("move", "import"):
                if op == "move":

                    def side(key):
                        return [v for k, v in pairs if k == key and v]

                    imported = dict(
                        kind=fields["kind"],
                        other=fields.get("other", "")
                        if fields["kind"] == "trade"
                        else "",
                        give=side("give"),
                        get=side("get"),
                        position=fields.get("position"),
                    )
                moves[index : index + 1] = [imported]
            elif op != "create" or doc:
                raise ValueError
            updated = sim.plan(name, goal, moves)
            if op in ("move", "import") and updated["steps"][index].get("error"):
                raise Conflict(updated["steps"][index]["error"])
            if doc and goal == doc["goal"]:
                for prev, nextrow, old, new in zip(
                    doc["steps"], updated["steps"], doc["moves"], updated["moves"]
                ):
                    if old != new:
                        break
                    if "assessment" in prev:
                        nextrow["assessment"] = prev["assessment"]
            return save(updated)

        try:
            if op == "evaluate":
                doc, result, index = await run_trade_operation(run, request=request)
                doc["steps"][index]["assessment"] = result
                key = await run_manager_read(
                    lambda: store.write(
                        storage(),
                        account,
                        doc["season"],
                        doc,
                        sid=doc["sid"],
                        revision=doc["revision"],
                        stamp=now(),
                    )
                )
                return RedirectResponse(ui.address(sid=key), 303)
            return await run_manager_read(run)
        except PermissionError as exc:
            raise HTTPException(403, "Choose a plan for your current team.") from exc
        except (
            Conflict,
            TradeSearchTimedOut,
            TradeSearchDeferred,
            ValueError,
            IndexError,
            KeyError,
            TypeError,
            AttributeError,
        ) as exc:
            msg = (
                str(exc)
                if isinstance(exc, Conflict)
                else "Check the selected assets and league, then try again."
            )
            if isinstance(exc, (TradeSearchTimedOut, TradeSearchDeferred)):
                msg = "Trade is busy. Your plan is unchanged. Try again shortly."
            result = page(
                "Review your plan",
                ui.card(
                    "No changes saved",
                    "<p>" + ui.e(msg) + "</p>" + ui.link(ui.PATH, "Open saved plans"),
                ),
            )
            result.status_code = 409
            result.headers["Cache-Control"] = "private, no-store"
            return result

    @router.get(ui.PATH, response_class=HTMLResponse)
    async def open_planner(request: Request):
        return await respond(request)

    @router.post(ui.PATH, response_class=HTMLResponse)
    async def change_plan(request: Request):
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 24576:
                raise HTTPException(413, "Choose a smaller package.")
            body.extend(chunk)
        return await respond(
            request, parse_qsl(body.decode("utf8", "replace"), keep_blank_values=True)
        )

    return router
