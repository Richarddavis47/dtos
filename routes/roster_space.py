"""Private roster planning over the active publication. Requests perform no writes."""

import re

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from components.roster_space_planner import address, render
from services import roster_space_planner as planner
from services.offseason_plan import asset_choices
from services.personal_rankings import build_universe, personal_values, PersonalRankingError
from services.scenario_planner import market_key
from services.strategy_session import COOKIE, selected_strategy
from services.trade_workspace_context import workspace_binding
from src.core.accounts import offseason
from src.core.accounts.personal_store import load_personal
from src.core.accounts.scenarios import Conflict
from src.core.intelligence.trade_window import planning_window
from src.core.player_ownership import PlayerOwnershipIndex
from src.core.request_execution import run_manager_read
from src.core.intelligence import prepared_capacity
from src.platform.account_context import current_account
from src.platform.league_context import current_league_context


def create_roster_space_router(*, store, page, require_data, market_reader):
    router = APIRouter()

    @router.get(planner.PATH, response_class=HTMLResponse)
    async def roster_space(request: Request):
        from routes.front_offices import active_plan

        account = current_account()
        params = request.query_params
        if len(request.scope['query_string']) > 4096:
            raise HTTPException(400, 'Choose fewer moves for this preview.')
        if not account or not account.membership:
            raise HTTPException(403, 'Connect a Sleeper league to open your roster space planner.')

        def view():
            data = require_data()
            rid, season = active_plan(data, account)
            team = next(t for t in data['teams'] if t['roster_id'] == rid)
            league = data['league']
            db = store()
            revision, choices = offseason.read(db, account, season)
            personal = load_personal(db, account.account_id, account.membership.league_id, rid)
            assets = {'player:' + str(p.get('id')) for t in data['teams'] for p in t.get('players') or []}
            offered_picks = {}
            for t in data['teams']:
                owned = {}
                for year in range(season, season + 5):
                    owned.update(planner.own_picks(t, year))
                offered_picks[t['roster_id']] = owned
                assets.update(map(market_key, owned))
            protected = asset_choices(choices, personal, assets)
            binding = workspace_binding(account.membership.league_id, rid)
            model = planner.current(data, team, protected, binding)
            # Bind moves to the prepared franchise and both saved preference sources.
            # A Back link simply opens this same read-only URL.
            model['basis'] = planner.signature([model['basis'], revision, personal,
                                               offered_picks, [(t['roster_id'], t.get('sleeper_membership_verified'),
                                                 [(p.get('id'), p.get('roster_slot')) for p in t.get('players') or []])
                                                for t in data['teams']]])
            reader = current_league_context()
            reader = reader.projection if reader and reader.league_id == account.membership.league_id else None
            window = planning_window(league, data.get('week'))
            strategy = selected_strategy(request.cookies.get(COOKIE), account.membership.league_id, rid)
            mode = 'custom' if params.get('mode') == 'custom' and personal else 'neutral'
            moves = [part.split(':') for part in params.getlist('move')]
            if append := params.get('append'):
                moves.append(append.split(':'))
            give = list(filter(None, params.getlist('give')))
            get = list(filter(None, params.getlist('get')))
            if give or get:
                moves.append(['trade', ','.join(give), ','.join(get)])
            result, warning, custom = None, '', None
            if params.get('mode') == 'custom' and not personal:
                warning = 'Save your rankings in My DTOS before comparing Custom prices.'
            if mode == 'custom' and market_reader:
                try:
                    custom = personal_values(personal, build_universe(
                        data, market_reader(), requested_ids=personal.get('order') or []
                    ))['values']
                except PersonalRankingError:
                    warning = 'Check your saved prices in My DTOS. This preview has no Custom comparison.'
            if moves and (params.get('basis') != model['basis']
                          or len(moves) > planner.MAX_MOVES
                          or len(give) > 2 or len(get) > 1
                          or any(len(part) > 3 or any(not re.fullmatch(r'[a-zA-Z0-9_,\-]{1,160}', s)
                                                     for s in part) for part in moves)):
                warning = 'Your team, league data or session changed. Review the current roster and start a new preview.'
                moves = []
            if moves and (append or give or get):
                return RedirectResponse(address(model, moves, mode), 303,
                                        headers={'Cache-Control': 'private, no-store'})
            if moves:
                try:
                    result = planner.preview(data, rid, model, protected, moves, reader, custom)
                except Conflict as exc:
                    warning = str(exc)
                    moves = moves[:-1]
                    if moves:
                        try:
                            result = planner.preview(data, rid, model, protected, moves, reader, custom)
                        except Conflict:
                            moves = []
            reserve, shop = [], []
            if not moves:
                try:
                    reserve, shop = planner.advice(data, model, protected, reader, rid, custom)
                except Conflict:
                    pass  # Missing roster evidence has its own visible explanation.
            peers = []
            if model['can_move']:
                for t in data['teams']:
                    if t['roster_id'] != rid and prepared_capacity(league, t)['room'] is not None:
                        peers.extend((str(p['id']), f'{p.get("name") or "Player"} · {t.get("team_name") or "Other franchise"}')
                                     for p in t['players'])
                        peers.extend((key, label + ' · ' + (t.get('team_name') or 'Other franchise'))
                                     for key, label in offered_picks[t['roster_id']].items())
            add_target = None
            if pid := params.get('add_player'):
                if re.fullmatch(r'[a-zA-Z0-9_\-]{1,64}', pid):
                    row = PlayerOwnershipIndex(data).resolve(pid, rid)
                    catalog = (data.get('players') or {}).get(pid) or {}
                    if row['state'] == 'FREE_AGENT' and catalog.get('full_name'):
                        add_target = pid, catalog['full_name']
            model['roster'] = {pid: dict(row, space_protected='player:' + pid in protected)
                               for pid, row in model['roster'].items()}
            response = page('Roster Space Planner', render(
                model, team, season, strategy, window, model['future'], moves, mode,
                bool(personal), result, warning, reserve, shop, peers, add_target,
                trade_picks={k: v for k, v in offered_picks[rid].items() if market_key(k) not in protected},
                binding=binding,
            ))
            response.headers['Cache-Control'] = 'private, no-store'
            response.headers['Referrer-Policy'] = 'same-origin'
            return response

        try:
            return await run_manager_read(view)
        except PermissionError as exc:
            raise HTTPException(403, 'Reopen the planner from your active team.') from exc

    return router
