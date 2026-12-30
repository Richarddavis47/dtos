from pathlib import Path
from unittest import TestCase

from playwright.sync_api import expect, sync_playwright

from tools.validation.browser_runtime import launch_chromium


class TradeRevisionComparisonBrowserTests(TestCase):
    def test_recorded_changes_require_matching_evidence(self):
        source = Path('static/js/trade_comparison.js')
        engine = self.enterContext(sync_playwright())
        browser = launch_chromium(engine, headless=True)
        self.addCleanup(browser.close)
        page = browser.new_page(viewport={'width': 390, 'height': 700})
        requests = []
        page.on('request', lambda request: requests.append(request.url))
        page.set_content('<button id="review">Review</button><div id="tray"></div><section id="panel" hidden></section>')
        page.add_script_tag(path=source.with_name('eastern-time.js'))
        page.add_script_tag(path=source)
        page.evaluate("""() => {
            const scope = {binding:'fixture', league:'league-1qb', roster:1};
            const baseline = {...scope, ownership:'roster-1', lineup:'lineups-1', season:2026, week:12,
                scoring:'1qb', projection:'sleeper-1', provider:'sleeper'};
            const period = (pre, delta) => ({state:'supported', weeks:[12], pre_total:pre, post_total:pre + delta, delta});
            const future = subtotal => ({selected_week:12, weeks:[13,14], compared:[13,14], calendar_complete:true, subtotal});
            const original = {schema:1, id:'original', scope, baseline,
                context:{identity:{market:'quotes'}, evaluation:{provenance:{inputs:{market_generation:'quotes'}}}},
                proposal:{active_roster_id:1, partner_roster_id:2},
                assets:{sent:[{id:'player-a', label:'Player A'}], received:[{id:'player-b', label:'Player B'}]},
                summary:{verdict:'COUNTERPARTY LIMITED', mode:'neutral', strategy:'WIN NOW', partnerLoss:true,
                    neutral:{availability:'full', sent:400, received:500}, lineup:period(80,0),
                    partnerWeek:period(100,-10), remaining:{active:future(0), partner:future(-20)}}};
            const revision = structuredClone(original);
            revision.id = 'revision';
            revision.assets.sent.push({id:'2028-R3-4', label:'2028 third · Original franchise 4'});
            revision.summary.neutral.sent = 450;
            revision.summary.partnerWeek = period(100,-5);
            revision.summary.remaining.partner = future(-12);
            const node = (tag, text, cls) => {
                const el = document.createElement(tag);
                if (text != null) el.textContent = text;
                if (cls) el.className = cls;
                return el;
            };
            const controller = window.DTOSOfferComparison.create({node, points:v=>v.toFixed(2), market:String,
                panel:document.querySelector('#panel'), tray:document.querySelector('#tray'),
                getEntries:()=>[], setEntries:()=>{throw Error('Comparison persists a draft');}, details:()=>{},
                environment:()=>({...baseline, scope, market:'quotes'})});
            window.compare = scenario => {
                const after = structuredClone(revision);
                if (scenario === 'improved') {
                    after.summary.verdict = 'WORTH PURSUING';
                    after.summary.partnerLoss = false;
                    after.summary.partnerWeek = period(100,2);
                }
                if (scenario === 'week') after.summary.lineup.weeks = [13];
                if (scenario === 'strategy') after.summary.strategy = 'REBUILD';
                if (scenario === 'mode') after.summary.mode = 'custom';
                if (scenario === 'source') after.baseline.projection = 'sleeper-2';
                if (scenario === 'retained') after.retained = true;
                if (scenario === 'scope') after.scope.binding = 'another-user';
                return controller.openRevision([original, after], document.querySelector('#review'));
            };
        }""")
        panel = page.locator('#panel')
        self.assertTrue(page.evaluate("compare('improved')"))
        expect(panel.get_by_role('row', name='Verdict')).to_contain_text('Changed')
        expect(panel.get_by_role('row', name='Their assessed week')).to_contain_text('+12.00 pts')
        self.assertTrue(page.evaluate("compare('same concern')"))
        changed = panel.get_by_role('list', name='Exact asset changes').locator('[data-asset-id="2028-R3-4"]')
        expect(changed).to_be_visible()
        expect(changed).not_to_contain_text('2028-R3-4')
        expect(panel.get_by_role('row', name='Package value')).to_contain_text('Closer to even')
        expect(panel.get_by_role('row', name='Verdict')).to_contain_text('Unchanged')
        expect(panel.get_by_role('row', name='Your assessed week')).to_contain_text('0.00 pts')
        expect(panel.get_by_role('row', name='Their rest of season')).to_contain_text('+8.00 pts')
        expect(panel.get_by_text('Keep your roster', exact=False)).to_contain_text('0.00')
        expect(panel.get_by_text('Both offers still carry', exact=False)).to_be_visible()
        for scenario, reason in [('week', 'different first assessed weeks'), ('strategy', 'different goals'),
                                 ('mode', 'different valuation modes'), ('source', 'projection generation'),
                                 ('retained', 'has not been revalidated')]:
            with self.subTest(scenario=scenario):
                self.assertTrue(page.evaluate('scenario => compare(scenario)', scenario))
                expect(panel.get_by_text(reason, exact=False)).to_be_visible()
                expect(panel.get_by_role('row', name='Your assessed week')).to_contain_text('0.00 · Week 12')
                expect(panel.get_by_role('row', name='Their rest of season')).to_contain_text('Withheld')
        panel.get_by_role('button', name='Back to Trade Review').press('Enter')
        expect(page.locator('#review')).to_be_focused()
        self.assertFalse(page.evaluate("compare('scope')"))
        expect(panel).to_be_hidden()
        self.assertEqual(requests, [])
