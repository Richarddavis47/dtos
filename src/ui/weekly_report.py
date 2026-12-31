"""Escaped, semantic weekly report presentation; no intelligence computations."""
from html import escape
from src.ui.customer_experience import counted


def render_report(report, league_name, season, week):
    state = (report or {}).get('state', 'unavailable')
    label = {'completed': 'Completed', 'preview': 'Preview',
             'in_progress': 'In progress', 'unavailable': 'No report for this week'}[state]
    header = f'''<section class="weekly-report" aria-label="Weekly league report">
<header><h2>{escape(str(league_name))} · {season} · Week {week}</h2><p>{label}</p></header>
<form action="/reports/weekly" method="get" aria-label="Choose report period">
<label>Season <input name="season" data-report-period autocomplete="off" type="number" min="2000" max="2100" value="{season}" required></label>
<label>Week <input name="week" data-report-period autocomplete="off" type="number" min="1" max="18" value="{week}" required></label>
<button type="submit">Open report</button></form>'''
    style = '''<style>.weekly-report{max-width:72rem;margin:auto;overflow-wrap:anywhere}
.weekly-report form{display:flex;flex-wrap:wrap;gap:1rem;margin:1rem 0}
.weekly-report input{max-width:8rem}.weekly-report input,.weekly-report button,.weekly-report summary{min-height:44px}
.weekly-report article{padding:1rem;border:1px solid var(--border,#334);border-radius:12px;margin:.75rem 0}
.weekly-report p{max-width:72ch;line-height:1.6}.weekly-report a{display:inline-block;padding:.65rem 0}
.weekly-report :focus-visible{outline:2px solid #8cdc49;outline-offset:3px}
@media(min-width:900px){.weekly-report .report-around{display:grid;grid-template-columns:1fr 1fr;gap:1rem}}
</style>'''
    if not report or state == 'unavailable':
        return style + header + '<p>No report is ready for this league and week. Choose a week with recorded results; missing results are not treated as zero.</p></section>'
    from src.ui.league_board import reports_nav
    body = ""
    if report['stories']:
        body += '<section aria-labelledby="report-leads"><h3 id="report-leads">Top stories</h3>'
        for story in report['stories']:
            body += f'<article><p>{escape(story["text"])}</p><a href="{escape(story["destination"], quote=True)}">View matchup or season</a></article>'
        body += '</section>'
    if report['around_the_league']:
        rows = report['around_the_league']
        upcoming = [row for row in rows if row.get('status') == 'pregame']
        body += '<section aria-labelledby="report-around"><h3 id="report-around">Around the league</h3>'
        if upcoming:
            count = len(upcoming)
            heading = f'{counted(count, "team")} {"has" if count == 1 else "have"} yet to play'
            body += '<details><summary>' + heading + '</summary><ul>'
            body += ''.join(f'<li>{escape(row["text"])}</li>' for row in upcoming) + '</ul></details>'
        finished = [row for row in rows if row.get('status') != 'pregame']
        if finished:
            body += '<div class="report-around">' + ''.join(f'<article><p>{escape(row["text"])}</p></article>' for row in finished) + '</div>'
        body += '</section>'
    moves = report.get('transaction_facts') or {}
    if moves.get('facts'):
        counts = {kind: sum(row['type'] == kind for row in moves['facts']) for kind in ('trade', 'waiver', 'free_agent')}
        body += '<section aria-labelledby="report-moves"><h3 id="report-moves">Completed moves</h3>'
        body += '<p>' + ' · '.join(counted(n, name) for key, name in (('trade', 'trade'), ('waiver', 'waiver action'), ('free_agent', 'free-agent action')) if (n := counts[key])) + '</p>'
        body += '<p>Recorded moves for this week. Counts describe activity, not decision quality.</p></section>'
    body += '<details><summary>Report evidence and limitations</summary><p>Results use recorded scores and submitted lineups. No current projections or later player outcomes are used to judge historical decisions. Historical franchise labels do not attribute decisions to today’s manager. Missing historical comparisons do not imply no change.</p></details>'
    return style + header + body + reports_nav() + '</section>'
