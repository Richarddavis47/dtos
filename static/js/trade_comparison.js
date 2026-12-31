/* Bounded presentation of two completed assessments. No HTTP or evaluation. */
(() => {
  'use strict';
  const verdictLabel = value => ({
    'SECURE QB COVER FIRST': 'Secure QB cover first',
    'COUNTERPARTY LIMITED': 'Difficult sell',
    'HARD INVALID': 'Offer needs changes',
    'NOT EXECUTABLE': 'This trade can’t go through',
    'MISSING REQUIRED EVIDENCE': 'More information needed',
    'ANALYSIS GOAL REQUIRED': 'Choose a goal',
    'STRATEGICALLY POOR': 'Poor fit for the goal',
    'UNRESOLVED': 'Still unclear',
  })[value] || value;
  function customerText(value) {
    return String(value || '').replaceAll('compatible prepared publication', 'league data for this week')
      .replaceAll('Canonical Market', 'Market value').replaceAll('canonical Market', 'Market value')
      .replaceAll('Optimal legal-lineup production falls', 'Projected points from the best lineup fall')
      .replaceAll('Optimal legal-lineup production improves', 'Projected points from the best lineup rise')
      .replaceAll('excluded from usable cover', 'excluded from backup options')
      .replaceAll('Excluded from usable cover', 'Excluded from backup options')
      .replaceAll('disjoint reserve cover', 'different eligible backups')
      .replaceAll('No legitimate bilateral construction clears the current constraints.', 'No offers met the requirements for both teams in this search.')
      .replaceAll('Useful replacement production declines without a material supported starter gain or Market compensation.', 'Projected points from eligible backups fall without a meaningful starting-lineup gain or Market value to offset the loss.')
      .replaceAll('Useful replacement production changes', 'Projected points from eligible backups change')
      .replaceAll('legal-replacement production falls', 'projected points from eligible backups fall')
      .replaceAll('legal-replacement production improves', 'projected points from eligible backups improve')
      .replaceAll('legal-replacement production declines', 'projected points from eligible backups decline')
      .replaceAll('legal-replacement production', 'projected points from eligible backups')
      .replace(/\bCOUNTERPARTY LIMITED\b/g, 'Difficult sell')
      .replace(/\bSUPER_FLEX\b/g, 'Superflex')
      .replace(/source-qualified optimal legal lineup/gi, 'Best projected lineup under league rules')
      .replace(/optimal legal lineup/gi, 'best projected lineup')
      .replace(/legal replacement production/gi, 'projected points from eligible backups')
      .replace(/insufficient[ _]fois[ _]history/gi, 'We need more past results to assess this')
      .replace(/cut cost is unresolved/gi, 'we don’t yet know who you might need to drop')
      .replace(/no cut cost is assumed/gi, 'this comparison assumes nobody is dropped')
      .replaceAll('bilateral recommendation', 'recommendation for both teams')
      .replace(/no supported target-preserving balancing option within this bounded search/gi, 'We couldn’t find a better offer that keeps your target')
      .replace(/negotiation option · partner benefit unconfirmed/gi, 'It’s unclear how this helps the other team')
      .replace(/evaluated package blocker/gi, 'Why this offer falls short')
      .replace(/long-term utility unavailable/gi, 'There’s too little information to compare future roster effects')
      .replace(/the evidence does not establish an additional drawback/gi, 'No other concern was confirmed')
      .replace(/\bcut cost\b/gi, 'who you might need to drop');
  }
  const number = value => typeof value === 'number' && Number.isFinite(value);
  function recordedPriceLines(asset, mode, format) {
    const prices = [];
    if (mode === 'custom' && Object.hasOwn(asset, 'personal_value'))
      prices.push(number(asset.personal_value) ? 'Custom ' + format(asset.personal_value) : 'Personal price missing');
    if (Object.hasOwn(asset, 'market_value'))
      prices.push(number(asset.market_value) ? 'Market ' + format(asset.market_value) : 'Market price missing');
    return prices;
  }
  const known = value => (typeof value === 'string' && value.length > 0) || number(value);
  const sameScope = (entry, scope) => entry?.schema === 1 && scope?.binding &&
    entry.scope?.binding === scope.binding && entry.scope.league === scope.league && entry.scope.roster === scope.roster;
  const wellFormed = entry => entry && typeof entry.id === 'string' && entry.id.length > 0 &&
    typeof entry.summary === 'object' && entry.summary !== null && !Array.isArray(entry.summary) &&
    typeof entry.summary.verdict === 'string' && ['neutral', 'custom'].includes(entry.summary.mode) &&
    ['sent', 'received'].every(side => Array.isArray(entry.assets?.[side]) && entry.assets[side].length <= 32 &&
      entry.assets[side].every(row => typeof row?.id === 'string' && row.id.length <= 256 && typeof row.label === 'string' && row.label.length <= 512)) &&
    (entry.target === undefined || (typeof entry.target?.id === 'string' &&
      entry.assets.received.some(row => row.id === entry.target.id && row.label === entry.target.label)));
  const keys = {
    league: 'league', roster: 'franchise', ownership: 'roster baseline', lineup: 'prepared roster baseline',
    season: 'season', week: 'projection week', scoring: 'scoring context', projection: 'projection generation', provider: 'projection source'
  };
  const windows = [['current_week', 'Selected week'], ['next_n', 'Next scheduled weeks'],
    ['rest_of_regular_season', 'Rest of regular season'], ['playoff_window', 'Fantasy playoffs']];
  const selectedPeriod = (entry, window) => window === 'current_week' ? entry.summary.lineup : entry.summary.windows?.[window];
  function compatibility(entries, current, window = 'current_week') {
    const stop = (state, reason) => ({supported: false, state, reason});
    if (!entries.length || entries.length > 2) return stop('missing', 'Choose one or two completed offers.');
    for (const entry of entries) {
      if (!sameScope(entry, current.scope)) return stop('incompatible', 'The account, league or franchise context differs.');
      const identity = entry.baseline || {};
      if (Object.keys(keys).some(key => !known(identity[key]))) return stop('unknown', 'The recorded league, roster, week, scoring or generation identity is incomplete.');
      if (identity.league !== entry.scope.league || identity.roster !== entry.scope.roster)
        return stop('incompatible', 'The assessment provenance names another league or franchise.');
      if (entry.context?.stale_reason || entry.summary?.stale) return stop('stale', entry.context?.stale_reason || entry.summary.stale);
      if (identity.ownership !== current.ownership) return stop('stale', 'Roster ownership changed since the recorded assessment.');
      if (!known(current.projection) || identity.projection !== current.projection) return stop('stale', 'The compatible current projection generation is missing or has changed.');
      for (const key of ['lineup', 'season', 'week', 'scoring', 'provider']) {
        if (!known(current[key])) return stop('unknown', 'The prepared ' + keys[key] + ' is not currently established.');
        if (identity[key] !== current[key]) return stop('stale', 'The prepared ' + keys[key] + ' changed since this offer was assessed.');
      }
      if (entry.context?.identity?.market !== current.market) return stop('stale', 'Market evidence changed since this assessment.');
      if (current.personalStale && entry.summary?.mode === 'custom') return stop('stale', 'The saved personal ranking revision is no longer verified.');
      if (entry.summary?.mode === 'custom' && ['revision', 'market', 'baseline', 'method'].some(key =>
          !known(entry.summary.personalContext?.[key]) || !known(current.personalContext?.[key]) ||
          entry.summary.personalContext[key] !== current.personalContext[key]))
        return stop('stale', 'The Custom ranking revision, valuation method or compatible personal publication changed or is unverified. Original personal values remain recorded evidence only.');
      const inputs = entry.context?.evaluation?.provenance?.inputs || {};
      if (Object.entries(current.observed || {}).some(([key, value]) => known(value) && known(inputs[key]) && value !== inputs[key]))
        return stop('stale', 'Prepared source evidence changed since an offer was evaluated.');
    }
    const first = entries[0];
    if (entries.some(entry => Object.keys(keys).some(key => entry.baseline[key] !== first.baseline[key]))) {
      const key = Object.keys(keys).find(key => entries.some(entry => entry.baseline[key] !== first.baseline[key]));
      return stop('incompatible', 'Offers use different ' + keys[key] + '; they cannot share a lineup comparison.');
    }
    if (window === null) return {supported: true, state: 'recorded'};
    const periods = entries.map(entry => selectedPeriod(entry, window) || {});
    const weeks = periods[0].weeks;
    if (periods.every(row => row.state === 'not_applicable' && row.weeks?.length === 0))
      return stop('not_applicable', 'No weeks remain in this period. Choose another projection window.');
    if (periods.some(row => JSON.stringify(row.weeks) !== JSON.stringify(weeks)))
      return stop('incompatible', 'The offers cover different weeks. Evaluate both for the same projection window.');
    if (periods.every(row => number(row.pre_total)) && periods.some(row => row.pre_total !== periods[0].pre_total))
      return stop('incompatible', 'The recorded before-trade lineup totals differ; keeping the roster is not the same baseline.');
    for (const [index, entry] of entries.entries()) {
      const row = periods[index];
      const timing = entry.context?.evaluation?.decision_context?.lineup_timing?.sides?.active;
      const assessedWeek = timing ? timing.week : entry.baseline.week;
      if (row.state !== 'supported' || ![row.pre_total, row.post_total, row.delta].every(number))
        return {...stop('incomplete', 'A complete, nonprovisional legal-lineup comparison is not supported for every offer. Supported individual effects remain separate; missing evidence is not zero.'), shared_identity: true};
      if (!Array.isArray(weeks) || !weeks.length || weeks.some(w => !Number.isInteger(w) || w < 1 || w > 22) ||
          new Set(weeks).size !== weeks.length ||
          (window === 'current_week' && (weeks.length !== 1 || String(weeks[0]) !== String(assessedWeek))) ||
          Math.abs(row.post_total - row.pre_total - row.delta) > 1e-8)
        return stop('unknown', 'The recorded lineup totals, week and change cannot be reconciled.');
    }
    const retained = entries.some(entry => entry.retained || entry.context?.restored);
    return {supported: true, state: retained ? 'retained' : 'recorded',
      reason: 'Same recorded roster baseline, scoring, week and projection generation. ' +
        (retained ? 'Retained evidence · NOT REVALIDATED. ' : '') +
        'These are projections at assessment time, not a new evaluation or a guarantee of current availability.',
      baseline: periods[0].pre_total, week: weeks[0], season: first.baseline.season, weeks};
  }

  function targetCompatibility(entries, current, basis, window) {
    if (entries.some(entry => entry.summary.mode !== basis.mode))
      return {state: 'incompatible', reason: 'Valuation modes differ. Evaluate both offers again in the selected Neutral or Custom mode to compare.'};
    if (entries.some(entry => (entry.summary.strategy || '') !== basis.goal))
      return {state: 'incompatible', reason: 'Analysis goals differ. Evaluate both offers again with the selected goal to compare.'};
    return compatibility(entries, current, window);
  }

  const isPick = id => /^(?:\d{4}-R\d+-\d+|pick:\d{4}:\d+:\d+)$/.test(id);
  function tradeIdeaKey(row, kind) {
    const p = row.proposal;
    const sides = [p.assets_sent, p.assets_received].map(ids => {
      const players = ids.filter(id => kind(id) !== 'pick' && !isPick(id)).sort();
      if (players.length) return players;
      // A pick-only return in a different class or round is a different idea.
      return ids.map(id => id.replace(/^(\d{4}-R\d+)-\d+$/, '$1').replace(/^(pick:\d{4}:\d+):\d+$/, '$1')).sort();
    });
    return JSON.stringify([p.partner_roster_id, ...sides]);
  }

  function addedPick(entries) {
    if (entries.length !== 2 || !entries[0].proposal || !entries[1].proposal ||
        String(entries[0].proposal.partner_roster_id) !== String(entries[1].proposal.partner_roster_id)) return null;
    for (const [base, revised] of [[0, 1], [1, 0]]) {
      const additions = [];
      let removed = false;
      for (const side of ['sent', 'received']) {
        const prior = new Set(entries[base].assets[side].map(a => a.id));
        const next = new Set(entries[revised].assets[side].map(a => a.id));
        removed ||= [...prior].some(id => !next.has(id));
        for (const item of entries[revised].assets[side]) if (!prior.has(item.id)) additions.push({side, item});
      }
      if (!removed && additions.length === 1 && (isPick(additions[0].item.id) || additions[0].item.kind === 'pick'))
        return {base, revised, ...additions[0]};
    }
    return null;
  }

  function readCapital(record, scope) {
    try {
      if (!record || !Array.isArray(record.parts) || record.parts.length > 8 ||
          !record.parts.every(p => typeof p === 'string' && p.length <= 1400)) return null;
      const text = record.parts.join('');
      if (text.length !== record.characters || text.length > 10000) return null;
      const r = JSON.parse(text);
      if (r.schema !== 1 || r.league !== scope.league || r.roster !== scope.roster) return null;
      const valid = rows => Array.isArray(rows) && rows.length <= 2048 && rows.every(k =>
        Array.isArray(k) && k.length === 3 && k.every(n => Number.isSafeInteger(n) && n > 0));
      if (!valid(r.sent || []) || !valid(r.received || []) || !valid(r.before || [])) return null;
      const keys = rows => rows.map(k => k.join(':'));
      if (new Set(keys((r.sent || []).concat(r.received || []))).size !== (r.sent || []).length + (r.received || []).length ||
          new Set(keys(r.before || [])).size !== (r.before || []).length) return null;
      if (r.complete && (!r.generation || !Array.isArray(r.seasons) || !Number.isSafeInteger(r.rounds) || r.rounds < 1 || r.rounds > 20 ||
          r.seasons.some(y => !Number.isSafeInteger(y)) || r.before.concat(r.sent, r.received).some(k => !r.seasons.includes(k[0]) || k[1] > r.rounds) ||
          r.sent.some(k => !keys(r.before).includes(k.join(':'))) || r.received.some(k => keys(r.before).includes(k.join(':'))))) return null;
      return r;
    } catch (_) { return null; }
  }
  function capitalView(record, node, scope, retained = true, keep = false) {
    const box = node('section', null, 'tw-draft-capital'); box.setAttribute('aria-label', 'Your draft capital after this trade');
    box.append(node('h5', keep ? 'Your draft capital · keep the roster' : 'Your draft capital after this trade'));
    const r = readCapital(record, scope);
    if (!r) { box.append(node('p', 'The saved offer lacks a matching list of picks. Remaining totals are unknown.')); return box; }
    box.append(node('small', retained ? 'Recorded ownership · NOT REVALIDATED. No current inventory is substituted.' : 'Ownership recorded with this assessment. Only retained seasons and configured rounds are covered.'));
    const pickRow = k => {
      const row = node('li', `${k[0]} round ${k[1]} · Original franchise: ${r.names?.[String(k[2])] || 'Name not recorded'}${k[2] === r.roster ? ' · Your own pick' : ' · Acquired franchise pick'}`);
      row.dataset.assetId = `${k[0]}-R${k[1]}-${k[2]}`;
      return row;
    };
    const sent = keep ? [] : r.sent || [], received = keep ? [] : r.received || [];
    if (r.complete) {
      const after = r.before.filter(k => !sent.some(s => s.join(':') === k.join(':'))).concat(received);
      if (!keep && Number.isSafeInteger(r.assessment_season)) {
        const later = node('section'); later.setAttribute('aria-label', 'Longer-term trade impact');
        later.append(node('h6', 'Longer-term trade impact'));
        for (const year of [r.assessment_season + 1, r.assessment_season + 2]) {
          if (!r.seasons.includes(year)) {
            later.append(node('p', year + ' · Complete first-round ownership was unconfirmed.'));
            continue;
          }
          const count = rows => rows.filter(k => k[0] === year && k[1] === 1).length;
          const start = count(r.before), end = count(after);
          const change = start > 0 && end === 0 ? ' · Gives up the last first-round option for this draft.' :
            end > start ? ' · Adds draft flexibility.' : end < start ? ' · Reduces draft flexibility.' : '';
          later.append(node('p', year + ' · First-round picks ' + start + ' → ' + end + change));
        }
        for (const year of new Set(received.map(pick => pick[0]))) {
          const count = after.filter(pick => pick[0] === year).length;
          later.append(node('p', year + ' now accounts for ' + count + ' of your ' + after.length + ' recorded picks. Draft compensation cannot fill a starting spot this week.'));
        }
        later.append(node('small', 'These are draft options. Use Scenario Planner to check how the roster could cover future departures. Future scoring is unknown.'));
        box.append(later);
      }
      for (const year of r.seasons) {
        const lines = [];
        for (let round = 1; round <= r.rounds; round++) {
          const before = r.before.filter(k => k[0] === year && k[1] === round), next = after.filter(k => k[0] === year && k[1] === round);
          lines.push(`R${round}: ${before.length} → ${next.length}` + (round === 1 ? ` (own firsts ${before.filter(k => k[2] === r.roster).length} → ${next.filter(k => k[2] === r.roster).length}; other firsts ${before.filter(k => k[2] !== r.roster).length} → ${next.filter(k => k[2] !== r.roster).length})` : ''));
        }
        box.append(node('p', year + ' · ' + lines.join(' · ')));
      }
      const details = node('details'); details.append(node('summary', 'Exact owned picks · before and after'));
      for (const [title, rows] of [['Before', r.before], ['After', after]]) {
        details.append(node('h6', title)); const list = node('ul'); for (const k of rows) list.append(pickRow(k)); details.append(list);
      }
      box.append(details);
    } else box.append(node('p', r.reason || 'Complete inventory unavailable; remaining totals are unknown.'));
    const moves = node('details'); moves.append(node('summary', 'Exact picks sent and acquired'));
    for (const [title, rows] of [['Sent', sent], ['Acquired', received]]) {
      moves.append(node('h6', title)); const list = node('ul'); for (const k of rows) list.append(pickRow(k));
      if (!rows.length) list.append(node('li', r.invalid ? 'Unverified movement' : 'None in this recorded exchange')); moves.append(list);
    }
    box.append(moves); return box;
  }

  function acquisitionView(out, record, node, market, retained = false, compact = false) {
    if (!record) return;
    const roles = record.roles || [], cost = record.cost || {};
    const labels = [];
    if (roles.includes('best_fit')) labels.push('Best-supported fit found');
    if (roles.includes('lowest_cost')) labels.push('Lowest-cost supported offer found');
    out.append(node('p', labels.join(' · ') || 'Different supported construction', 'tw-acquisition-role'));
    const detail = node('details'); detail.append(node('summary', 'Acquisition cost evidence · Neutral Market'));
    if (retained) out.append(node('small', 'Roles and costs belong to the recorded search, not a new assessment.'));
    if (cost.availability === 'full' && [cost.outgoing, cost.incoming, cost.net_received_minus_sent, cost.extra_received_value].every(number)) {
      out.append(node('p', 'Gross outgoing Neutral Market cost: ' + market(cost.outgoing)));
      detail.append(node('p', 'All assets received: ' + market(cost.incoming) + ' · Net Market received minus sent: ' + market(cost.net_received_minus_sent) + '.'));
      out.append(node('p', cost.extra_received_asset_ids?.length
        ? 'Includes additional incoming assets worth ' + market(cost.extra_received_value) + ' beyond the exact target. Packages with different extras are not equivalent purchases.'
        : 'No additional incoming assets beyond the exact target.'));
    } else out.append(node('p', cost.reason || 'Complete compatible Neutral Market cost is unknown; this offer cannot be selected as lowest-cost.', 'tw-drawback'));
    detail.append(node('small', 'Among ' + record.eligible_assessed + ' eligible assessed offers; ' + record.cost_comparable_assessed + ' have complete comparable Neutral Market costs. ' +
      (record.lowest_cost_ties > 1 ? 'Lowest cost tied; existing fit ordering breaks the tie. ' : '') +
      'Costs do not determine the original verdict.'));
    out.append(node('small', 'Bounded search, not a global minimum, asking price or guarantee of acceptance. Lower cost does not establish a better trade.'));
    if (!compact) out.append(detail);
  }
  // One reader for fresh objects, legacy JSON strings and bounded saved chunks.
  function recordedPeriod(value) {
    if (value?.encoding === 'json-chunks-v1') {
      if (!Array.isArray(value.chunks) || value.chunks.length > 32 || value.chunks.some(chunk => typeof chunk !== 'string' || chunk.length > 1600)) return null;
      value = value.chunks.join('');
    }
    if (typeof value === 'string') { try { value = JSON.parse(value); } catch (_) { return null; } }
    return value && typeof value === 'object' ? value : null;
  }
  function create(options) {
    const {node, points, market, panel, tray, getEntries, setEntries, environment, details} = options;
    let returnFocus = null, returnScroll = 0, comparisonWindow = 'current_week', revisionRows = null;
    const targetLabel = row => row.target?.label;
    const targetComparison = rows => rows.some(targetLabel);
    const entries = () => getEntries().filter(row => wellFormed(row) && sameScope(row, environment().scope)).slice(0, 2);
    const button = (text, action) => { const b = node('button', text); b.type = 'button'; b.onclick = action; return b; };
    const signed = value => number(value) ? (value > 0 ? '+' : '') + points(value) : 'Unavailable';
    function save(rows) { setEntries(rows); refresh(); }
    function price(side, label) {
      return label + ': ' + (side?.availability === 'full' && number(side.sent) && number(side.received)
        ? market(side.sent) + ' sent / ' + market(side.received) + ' received'
        : 'Incomplete. A price or package total couldn’t be verified.');
    }
    function partnerCase(entry) {
      const row = recordedPeriod(entry.context?.evaluation?.decision_context?.partner_lineup_comparisons?.current_week);
      const supported = row && ['supported', 'provisional'].includes(row.state) && number(row.delta) && Array.isArray(row.weeks) && row.weeks.length;
      return 'Their case: Fit is an inference, not confirmed willingness. ' + (supported
        ? 'Recorded week ' + row.weeks.join(', ') + ' lineup change: ' + signed(row.delta) + ' projected points' + (row.state === 'provisional' ? ' · provisional' : '') + '.'
        : 'Their projected lineup change is unverified; no production benefit is assumed.');
    }
    function participationCautions(entry) {
      const e = entry.context?.evaluation || {}, cautions = new Set();
      const material = /\b(?:OUT|IR|PUP|SUSPENDED|INACTIVE|RETIRED)\b|Bye \/ no scheduled game/i;
      const diagnostics = e.dimensions?.roster_diagnostics || {};
      const period = known(diagnostics.week) ? 'Week ' + diagnostics.week : 'week not recorded';
      for (const [side, title] of [['active', 'Your team'], ['partner', 'Their team']]) {
        const rows = diagnostics.sides?.[side]?.post_eligibility;
        for (const row of (Array.isArray(rows) ? rows : []).slice(0, 64)) {
          if (row.name && material.test(String(row.status || '') + ' ' + String(row.reason || '')))
            cautions.add(title + ' after trade · ' + period + ': ' + row.name + ' · ' + (row.reason || String(row.status).toUpperCase()));
        }
      }
      // Older records may retain a named warning only in the original prose.
      // Keep that warning visible; never infer a player's participation state.
      const source = [entry.summary.limitation, entry.summary.conditions, ...(e.major_risks || [])];
      for (const text of source) for (const sentence of String(text || '').split(/\n|(?<=[.!?])\s+/))
        if (material.test(sentence) && !entry.summary.cost?.includes(sentence)) cautions.add('Recorded warning: ' + sentence);
      return [...cautions];
    }
    function recordedAdvice(entry) {
      const e = entry.context?.evaluation;
      const plan = e?.decision_context?.franchise_decision;
      const terms = e?.offer_comparison;
      if (plan?.headline) return [verdictLabel(plan.headline), plan.reason, plan.next_step];
      if (terms?.version === 'offer_terms_v1' && terms.source_id === e?.provenance?.evaluation_id)
        return [terms.title, terms.reason, terms.stop];
      return null;
    }
    function offer(entry, index, comparison, condensed = false) {
      const out = node('article', null, 'tw-comparison-offer'); out.dataset.comparisonSlot = String(index + 1);
      const capital = node('details'); capital.append(node('summary', 'Draft capital · picks before and after'), capitalView(entry.context?.draft_capital_record, node, environment().scope, true));
      acquisitionView(out, entry.summary.acquisition, node, market, entry.retained || entry.context?.restored);
      const s = entry.summary, depth = s.depth || {}, capacity = s.capacity || {};
      const advice = recordedAdvice(entry);
      out.append(node('h4', 'Offer ' + (index + 1) + ' · ' + (advice?.[0] || verdictLabel(s.verdict))),
        node('p', 'With ' + s.partner), node('p', 'Goal: ' + (s.strategy || 'No selected goal')));
      if (entry.retained || entry.context?.restored) out.append(node('p', 'Retained assessment · NOT REVALIDATED', 'tw-drawback'));
      if (entry.context?.exploration) out.append(node('p', 'Exploratory only · not a qualified recommendation', 'tw-drawback'));
      if (advice) {
        out.append(node('p', advice[1], 'tw-offer-comparison'), node('p', advice[2]));
        out.append(node('small', 'From the original review. Check current terms before acting.'));
      }
      depthView(out, entry.context?.evaluation?.decision_depth, node, true);
      const decision = entry.context?.evaluation?.decision_context || {};
      if (decision.package_fairness?.summary) out.append(node('p', customerText(decision.package_fairness.summary),
        decision.package_fairness.status === 'limited' ? 'tw-drawback' : 'tw-comparison-partner'));
      const individual = comparison.supported ? comparison : comparison.shared_identity ? compatibility([entry], environment()) : null;
      if (individual?.supported) out.append(node('p', (comparison.supported ? '' : 'Supported individual effect · not a complete two-offer comparison. ') +
        'Week ' + individual.week + ' lineup change vs keeping the roster: ' + signed(s.lineup.delta) + ' projected points.', 'tw-comparison-gain'),
        node('p', points(individual.baseline) + ' → ' + points(s.lineup.post_total) + ' optimal-lineup points.'));
      else out.append(node('p', 'Shared lineup comparison withheld. Original results below remain separate recorded evidence.', 'tw-drawback'));
      const timing = entry.context?.evaluation?.decision_context?.lineup_timing?.sides?.active;
      if (timing?.reason) out.append(node('p', timing.reason, 'tw-timing-note'));
      const prices = node('details', null, 'tw-asset-prices');
      prices.append(node('summary', 'Individual asset prices'));
      const sides = node('div', null, 'tw-saved-sides');
      for (const [side, title, factSide] of [['sent', 'You send', 'send'], ['received', 'You receive', 'receive']]) {
        const column = node('section'); column.append(node('h5', title)); const list = node('ol'); list.setAttribute('aria-label', title + ' in original asset order');
        const facts = entry.context?.proposal_presentation?.[factSide];
        const details = node('ul');
        for (const item of entry.assets[side]) {
          const row = node('li', item.label); row.dataset.assetId = item.id; list.append(row);
          const fact = Array.isArray(facts) ? facts.find(asset => asset?.asset_id === item.id) : null;
          if (fact) {
            const amounts = recordedPriceLines(fact, s.mode, market);
            if (amounts.length) details.append(node('li', item.label + ' · ' + amounts.join(' · ')));
          }
        }
        column.append(list); sides.append(column);
        if (details.childElementCount) prices.append(node('h5', title), details);
      }
      out.append(sides, node('p', price(s.neutral, 'Neutral Market at evaluation')));
      if (s.mode === 'custom') out.append(node('p', price(s.personal, 'Your Custom values · ' + (s.method === 'personal-current-market-slot-curve-v1' ? 'Absolute slot' : s.method === 'personal-relative-priced-order-v1' ? 'Relative priced order' : 'method not retained'))),
        node('small', 'Personal value does not establish the counterparty’s willingness or change Neutral Market.'));
      if (prices.childElementCount > 1) out.append(prices);
      out.append(node('h5', 'Depth and roster consequences'));
      for (const side of ['active', 'partner']) {
        out.append(node('p', (side === 'active' ? 'Your team: ' : 'Their team: ') + customerText(depth[side] || 'Backup coverage couldn’t be confirmed.')));
        const spots = capacity[side];
        out.append(node('p', (side === 'active' ? 'Your' : 'Their') + ' additional configured roster spots to resolve: ' +
          (number(spots) ? spots + '. No cut is assumed.' : 'Unknown; roster feasibility is not inferred.')));
      }
      out.append(node('p', 'Main cost or risk: ' + customerText(s.cost), 'tw-drawback'), node('p', partnerCase(entry), 'tw-comparison-partner'));
      const cautions = participationCautions(entry);
      if (cautions.length) out.append(node('p', 'Availability to review: ' + cautions.join(' '), 'tw-comparison-risk-summary tw-drawback'));
      const provisional = s.lineup?.state === 'provisional' || recordedPeriod(decision.lineup_comparisons?.current_week)?.state === 'provisional' || /\bprovisional\b/i.test(String(decision.qualification || ''));
      if (s.limitation || provisional) out.append(node('p', (provisional ? 'Provisional assessment. ' : '') + 'Player availability or projection coverage is still unverified. Check the original assessment before deciding.', 'tw-comparison-qualification tw-drawback'));
      const disclosure = node('details'); disclosure.append(node('summary', 'Original assessment · both teams and evidence limits'));
      disclosure.append(node('small', 'Captured ' + window.dtosEasternTime(entry.context?.identity?.captured_at) + '. Values and conclusions belong to this offer’s original assessment.'));
      disclosure.append(node('p', 'Recorded cost: ' + s.cost), node('p', 'Their original case: ' + s.partnerReason));
      if (s.conditions !== entry.context?.evaluation?.decision_context?.decision_conditions)
        disclosure.append(node('p', 'Conditions: ' + s.conditions, 'tw-drawback'));
      if (s.limitation) disclosure.append(node('p', 'Evidence limit: ' + s.limitation, 'tw-drawback'));
      details(entry, disclosure);
      disclosure.append(button('Close assessment details', () => {
        disclosure.open = false;
        const summary = disclosure.querySelector('summary');
        summary.focus({preventScroll: true});
        summary.scrollIntoView({block: 'start'});
      }));
      out.append(disclosure);
      out.append(capital);
      if (!condensed) out.append(button('Remove offer ' + (index + 1), () => save(entries().filter((_, i) => i !== index))));
      return out;
    }
    function close() {
      revisionRows = null;
      panel.hidden = true;
      window.scrollTo({top: returnScroll, behavior: 'instant'});
      const focus = returnFocus?.isConnected ? returnFocus : tray.querySelector('button');
      focus?.focus({preventScroll: true});
    }
    function appendPickChange(rows, comparison, window = 'current_week') {
      const change = addedPick(rows);
      if (!change) return;
      const before = rows[change.base], after = rows[change.revised];
      const section = node('section', null, 'tw-pick-change');
      const asset = node('p', 'Offer ' + (change.revised + 1) + (change.side === 'sent' ? ' sends ' : ' receives ') + change.item.label);
      asset.dataset.assetId = change.item.id;
      section.append(node('h4', 'What the added pick changed'), asset);
      const a = before.summary, b = after.summary;
      if (rows.some(row => row.retained || row.context?.restored))
        return {state: 'stale', reason: 'At least one offer uses a saved evaluation that has not been revalidated.'};
      if (a.strategy === b.strategy && comparison.supported) {
        const delta = selectedPeriod(after, window).delta - selectedPeriod(before, window).delta;
        section.append(node('p', 'Your lineup impact · ' + (delta === 0 ? 'unchanged' : signed(delta) + ' projected points') +
          ' · Week' + (comparison.weeks.length === 1 ? ' ' : 's ') + comparison.weeks.join(', ')));
        section.append(node('p', 'Recorded verdict · ' + (a.verdict === b.verdict ? 'unchanged · ' + verdictLabel(b.verdict) : verdictLabel(a.verdict) + ' → ' + verdictLabel(b.verdict))));
      } else {
        section.append(node('p', 'Direct lineup or verdict comparison needs matching, supported evaluations using the same goal.'));
        section.append(node('p', 'Recorded verdicts · ' + verdictLabel(a.verdict) + ' / ' + verdictLabel(b.verdict)));
      }
      const sameBasis = a.mode === b.mode && a.method === b.method &&
        before.context?.identity?.market && before.context.identity.market === after.context?.identity?.market &&
        (a.mode !== 'custom' || ['revision', 'market', 'baseline', 'method'].every(key =>
          known(a.personalContext?.[key]) && a.personalContext[key] === b.personalContext?.[key]));
      const x = a.mode === 'custom' ? a.personal : a.neutral, y = b.mode === 'custom' ? b.personal : b.neutral;
      if (sameBasis && x?.availability === 'full' && y?.availability === 'full' &&
          [x.sent, x.received, y.sent, y.received].every(number)) {
        const changeInNet = (y.received - y.sent) - (x.received - x.sent);
        section.append(node('p', (a.mode === 'custom' ? 'Custom DTOS' : 'Neutral Market') + ' · ' +
          (changeInNet > 0 ? '+' : changeInNet < 0 ? '−' : '') + market(Math.abs(changeInNet)) + ' points in recorded net value'));
      } else section.append(node('p', 'Net change could not be verified on the same valuation basis.'));
      panel.append(section);
    }

    function renderTargets(rows, heading) {
      const basis = options.selectedBasis();
      const result = targetCompatibility(rows, environment(), basis, comparisonWindow);
      panel.dataset.comparisonState = result.state;
      const controls = node('div', null, 'tw-comparison-controls');
      const select = node('select'); select.id = 'trade-comparison-window';
      for (const [id, title] of windows) {
        const option = node('option', title); option.value = id; select.append(option);
      }
      select.value = comparisonWindow;
      select.onchange = () => { comparisonWindow = select.value; render(); panel.querySelector('#trade-comparison-window').focus({preventScroll: true}); };
      const windowLabel = node('label', 'Projection window'); windowLabel.htmlFor = select.id;
      controls.append(node('p', 'Goal: ' + (basis.goal === 'WIN NOW' ? 'Win Now' : basis.goal || 'No selected goal')), windowLabel, select);
      panel.append(heading, button('Return to my offer or draft', close), controls,
        node('p', result.supported ? 'Season ' + result.season + ' · Weeks ' + result.weeks.join(', ') + ' · Same prepared roster and projection basis.' :
          result.reason + (result.state === 'stale' ? ' Evaluate both exact offers again after the league evidence is ready.' : ''), result.supported ? '' : 'tw-drawback'));
      if (result.state === 'retained') panel.append(node('p', 'Retained assessment · NOT REVALIDATED', 'tw-drawback'));
      if (rows.length === 2 && result.supported && rows.every(row => selectedPeriod(row, comparisonWindow).delta < 0))
        panel.append(node('p', 'Keeping your roster projects more starting-lineup points than either offer for these weeks.', 'tw-comparison-gain'));
      if (result.supported) {
        const gains = node('ul', null, 'tw-target-gains');
        const noTrade = node('li');
        noTrade.append(node('span', 'Keep your roster'), node('strong', '0.00'));
        gains.append(noTrade);
        for (const [index, row] of rows.entries()) {
          const line = node('li');
          line.append(node('span', targetLabel(row) || 'Offer ' + (index + 1)),
            node('strong', signed(selectedPeriod(row, comparisonWindow).delta)));
          gains.append(line);
        }
        panel.append(node('h4', 'Projected starting-lineup points vs keeping your roster'), gains);
      }
      appendPickChange(rows, result, comparisonWindow);
      const cards = node('div', null, 'tw-comparison-grid');
      const keep = node('section', null, 'tw-comparison-keep');
      keep.append(node('h4', 'Keep your roster'), node('p', result.supported ?
        points(result.baseline) + ' projected starting-lineup points' :
        'Shared starting-lineup baseline unavailable.'), node('p', 'Keep your depth and all draft picks.'));
      cards.append(keep);
      rows.forEach((row, index) => {
        const summary = row.summary, period = selectedPeriod(row, comparisonWindow);
        const card = node('section', null, 'tw-comparison-offer tw-target-comparison-offer');
        card.append(node('h4', targetLabel(row) || 'Offer ' + (index + 1)));
        // Partial or conditional figures describe only their original window.
        // They never drive the shared comparison or a claim about holding.
        const impact = period?.state === 'not_applicable' ? 'No weeks remaining in this period.'
          : period?.state === 'provisional' && number(period.delta)
            ? signed(period.delta) + ' projected points · provisional, recorded weeks ' + (period.weeks || []).join(', ')
            : number(period?.subtotal) && period.comparable_weeks?.length && !number(period?.delta)
              ? signed(period.subtotal) + ' projected points across recorded weeks ' + period.comparable_weeks.join(', ') + ' only'
              : 'A direct starting-lineup comparison is unavailable for this offer.';
        if (!result.supported) card.append(node('p', impact, 'tw-comparison-gain'));
        card.append(node('p', 'Depth in the recorded assessment: ' + customerText(summary.depth?.active || 'Backup impact unavailable.')),
          node('p', 'Draft picks spent: ' + (row.assets.sent.filter(a => a.kind === 'pick' || /^(?:\d{4}-R\d+-\d+|pick:\d{4}:\d+:\d+)$/.test(a.id))
            .map(a => a.label).join(', ') || 'None in this offer.')));
        const custom = summary.mode === 'custom';
        card.append(node('p', price(custom ? summary.personal : summary.neutral, custom ? 'Custom DTOS' : 'Neutral Market')),
          node('p', 'Offer verdict: ' + (recordedAdvice(row)?.[0] || verdictLabel(summary.verdict))),
          node('p', summary.partner + ' · ' + customerText(summary.partnerVerdict || 'Counterparty benefit unverified.')));
        const original = node('details'); original.append(node('summary', 'Exact offer and original assessment'), offer(row, index, compatibility([row], environment()), true));
        card.append(original, button('Remove offer ' + (index + 1), () => save(entries().filter((_, i) => i !== index))));
        cards.append(card);
      });
      panel.append(cards);
      if (rows.length === 1) panel.append(node('p', 'Choose another target, then pin a completed offer to compare both.'));
    }
    function packageChanges(before, after) {
      const list = node('ul');
      list.setAttribute('aria-label', 'Exact asset changes');
      for (const [side, title] of [['sent', 'You send'], ['received', 'You receive']]) {
        for (const [verb, current, other] of [['Add', after, before], ['Remove', before, after]]) {
          for (const item of current.assets[side].filter(item => !other.assets[side].some(previous => previous.id === item.id))) {
            const line = node('li', title + ' · ' + verb + ' ' + item.label);
            line.dataset.assetId = item.id; list.append(line);
          }
        }
      }
      return list.childElementCount ? list : node('p', 'The recorded packages contain the same assets.');
    }

    function revisionCompatibility(rows) {
      const [before, after] = rows;
      const a = before.summary, b = after.summary;
      if (rows.some(row => row.retained || row.context?.restored))
        return {state: 'stale', reason: 'At least one offer uses a saved evaluation that has not been revalidated.'};
      if (a.mode !== b.mode || a.method !== b.method)
        return {state: 'incompatible', reason: 'The offers use different valuation modes or methods.'};
      if ((a.strategy || '') !== (b.strategy || ''))
        return {state: 'incompatible', reason: 'The offers were evaluated for different goals.'};
      const assessedWeeks = row => ['active', 'partner'].map(side =>
        row.context?.evaluation?.decision_context?.lineup_timing?.sides?.[side]?.week ??
        row.summary[side === 'active' ? 'lineup' : 'partnerWeek']?.weeks?.[0] ?? row.baseline?.week);
      if (JSON.stringify(assessedWeeks(before)) !== JSON.stringify(assessedWeeks(after)))
        return {state: 'incompatible', reason: 'The offers use different first assessed weeks.'};
      const evidence = rows.map(row => row.context?.evaluation?.provenance?.inputs || {});
      if (['market_generation', 'historical_generation'].some(key => evidence[0][key] !== evidence[1][key]))
        return {state: 'incompatible', reason: 'The offers use different prepared Market or manager-history evidence.'};
      return compatibility(rows, environment(), null);
    }

    function revisionPeriod(entry, side, future) {
      if (future) {
        const row = entry.summary.remaining?.[side];
        const weeks = row?.compared;
        if (!weeks?.length || !number(row.subtotal)) return {text: 'No comparable later weeks recorded'};
        const complete = row.calendar_complete && row.weeks.length === weeks.length;
        return {value: row.subtotal, weeks, start: row.selected_week, comparable: complete && !row.provisional,
          text: signed(row.subtotal) + ' · Weeks ' + weeks.join(', ') +
            (complete ? '' : ' · partial total') + (row.provisional ? ' · provisional' : '')};
      }
      const row = side === 'active' ? entry.summary.lineup : entry.summary.partnerWeek;
      const weeks = row?.weeks;
      if (!weeks?.length || !number(row.delta) || !['supported', 'provisional'].includes(row.state))
        return {text: weeks?.length ? 'Week ' + weeks.join(', ') + ' · no verified projection change' : 'No verified week or projection change'};
      const timing = entry.context?.evaluation?.decision_context?.lineup_timing?.sides?.[side];
      const selected = timing ? timing.week : entry.baseline.week;
      return {value: row.delta, weeks, before: row.pre_total,
        comparable: row.state === 'supported' && weeks.length === 1 && String(weeks[0]) === String(selected) &&
          [row.pre_total, row.post_total].every(number) && Math.abs(row.post_total - row.pre_total - row.delta) <= 1e-8,
        text: signed(row.delta) + ' · Week ' + weeks.join(', ') + (row.state === 'provisional' ? ' · provisional' : '')};
    }

    function renderRevision() {
      const rows = revisionRows;
      const [before, after] = rows;
      const state = revisionCompatibility(rows);
      const heading = node('h3', 'Compare original and revision');
      heading.id = 'trade-comparison-heading'; heading.tabIndex = -1;
      panel.dataset.comparisonState = state.state;
      panel.append(heading, button('Back to Trade Review', close), node('h4', 'Package changes'), packageChanges(before, after));
      if (!state.supported) panel.append(node('p', state.reason + ' Each offer’s recorded figures are shown separately.', 'tw-drawback'));
      const table = node('table', null, 'tw-projected-table tw-revision-table');
      table.setAttribute('role', 'table');
      table.append(node('caption', 'Recorded verdict, value and projected points'));
      const thead = node('thead'), labels = node('tr'), tbody = node('tbody');
      thead.setAttribute('role', 'rowgroup'); tbody.setAttribute('role', 'rowgroup');
      labels.setAttribute('role', 'row');
      const columns = ['Original', 'Revision', 'Change'];
      for (const label of ['Measure', ...columns]) {
        const th = node('th', label); th.scope = 'col'; th.setAttribute('role', 'columnheader'); labels.append(th);
      }
      thead.append(labels); table.append(thead, tbody);
      const add = (label, ...values) => {
        const row = node('tr'), th = node('th', label); th.scope = 'row';
        row.setAttribute('role', 'row'); th.setAttribute('role', 'rowheader');
        row.append(th);
        values.forEach((value, index) => {
          const cell = node('td'); cell.setAttribute('role', 'cell');
          const mobileLabel = node('span', columns[index], 'tw-revision-column');
          mobileLabel.setAttribute('aria-hidden', 'true');
          cell.append(mobileLabel, document.createTextNode(value)); row.append(cell);
        });
        tbody.append(row);
      };
      for (const [index, row] of rows.entries()) {
        const method = row.summary.mode === 'custom' ? 'Custom DTOS · ' + row.summary.methodLabel : 'Neutral Market';
        panel.append(node('small', (index ? 'Revision' : 'Original') + ' · ' + (row.summary.strategy || 'Goal not recorded') +
          ' · ' + method + (row.summary.stale || row.context?.restored || row.retained ? ' · NOT REVALIDATED' : '')));
      }
      const [a, b] = rows.map(row => row.summary);
      add('Verdict', verdictLabel(a.verdict), verdictLabel(b.verdict), state.supported ? (a.verdict === b.verdict ? 'Unchanged' : 'Changed') : 'Withheld');
      const comparisons = rows.map(row => row.summary.mode === 'custom' ? row.summary.personal : row.summary.neutral);
      const net = comparisons.map(value => value?.availability === 'full' && [value.sent, value.received].every(number) ?
        value.received - value.sent : null);
      add('Package value', ...comparisons.map(value => value?.availability === 'full' && [value.sent, value.received].every(number) ?
        market(value.sent) + ' sent / ' + market(value.received) + ' received' : 'Incomplete value'),
        state.supported && net.every(number) ? signed(net[1] - net[0]) + ' net · ' +
          (Math.abs(net[1]) < Math.abs(net[0]) ? 'Closer to even' :
            Math.abs(net[1]) > Math.abs(net[0]) ? 'Farther from even' : 'Same gap') : 'Withheld');
      let shared = false, incomplete = false;
      for (const future of [false, true]) {
        for (const [side, title] of [['active', 'Your'], ['partner', 'Their']]) {
          const [first, second] = rows.map(row => revisionPeriod(row, side, future));
          const compatible = state.supported && first.comparable && second.comparable && first.before === second.before &&
            first.start === second.start && JSON.stringify(first.weeks) === JSON.stringify(second.weeks);
          shared ||= compatible && side === 'active';
          incomplete ||= !compatible;
          add(title + (future ? ' rest of season' : ' assessed week'), first.text, second.text,
            compatible ? signed(second.value - first.value) + ' pts' : 'Withheld');
        }
      }
      panel.append(table, node('p', shared ? 'Keep your roster · 0.00 trade-related change in comparable periods.' :
        'Keep your roster · a shared projected comparison is unavailable.'));
      if (state.supported && incomplete)
        panel.append(node('p', 'A projected change requires complete, nonprovisional figures for matching weeks and the same roster.'));
      if (state.supported && a.partnerLoss && b.partnerLoss)
        panel.append(node('p', 'Both offers still carry a material projected lineup loss for the other team.'));
      else if (b.partnerLoss) panel.append(node('p', 'The revision still carries a material projected lineup loss for the other team.'));
      const detailsPanel = node('details'); detailsPanel.append(node('summary', 'Original packages and assessment details'));
      const grid = node('div', null, 'tw-comparison-grid tw-revision-comparison-grid');
      rows.forEach((row, index) => grid.append(offer(row, index, {supported: false}, true)));
      detailsPanel.append(grid); panel.append(detailsPanel);
    }

    function jumpTo(target) {
      target.tabIndex = -1;
      target.focus({preventScroll: true});
      target.scrollIntoView({block: 'start'});
    }
    function render() {
      panel.replaceChildren();
      if (revisionRows) { renderRevision(); return; }
      const rows = entries(), result = compatibility(rows, environment());
      const heading = node('h3', 'Compare with keeping your roster'); heading.tabIndex = -1; heading.id = 'trade-comparison-heading';
      if (targetComparison(rows)) { renderTargets(rows, heading); return; }
      panel.append(heading, button('Return to my offer or draft', close), node('p', result.reason, result.supported ? '' : 'tw-drawback'));
      panel.dataset.comparisonState = result.state;
      panel.append(node('p', 'Each offer shows the original evaluation for both teams. Comparing offers won’t update them.'));
      panel.append(node('small', 'Projected lineups leave your submitted Sleeper lineup unchanged.'));
      if (rows.length === 2 && (rows[0].summary.mode !== rows[1].summary.mode || rows[0].summary.method !== rows[1].summary.method))
        panel.append(node('p', 'Valuation modes or methods differ. Personal and Neutral values are separate; this view does not choose a preferred deal.'));
      appendPickChange(rows, result);
      const grid = node('div', null, 'tw-comparison-grid'), keep = node('section', null, 'tw-comparison-keep');
      keep.append(node('h4', 'Keep the roster · no trade'), node('p', 'No players or picks exchanged. Existing depth and roster spots are unchanged by a trade.'));
      keep.append(node('p', result.supported ? 'Season ' + result.season + ' · week ' + result.week + ': ' + points(result.baseline) + ' recorded optimal-lineup points; 0.00 trade-related change.' : 'There’s no complete starting projection shared by these offers.'));
      const capitals = rows.map(row => readCapital(row.context?.draft_capital_record, environment().scope));
      if (capitals.length && capitals.every(c => c?.complete && c.generation === capitals[0].generation))
        { const capital = node('details'); capital.append(node('summary', 'Draft capital · keep the roster'), capitalView(rows[0].context.draft_capital_record, node, environment().scope, true, true)); keep.append(capital); }
      else keep.append(node('p', 'The original pick lists don’t match or are incomplete. Check picks in each offer.'));
      grid.append(keep); rows.forEach((row, i) => grid.append(offer(row, i, result))); panel.append(grid);
      if (rows.length) {
        const shortcuts = node('div', null, 'tw-offer-links');
        shortcuts.setAttribute('role', 'group');
        shortcuts.setAttribute('aria-label', 'Jump to an offer');
        [...grid.querySelectorAll('.tw-comparison-offer')].forEach((card, i) => {
          const title = card.querySelector('h4');
          if (!title) return;
          shortcuts.append(button('Offer ' + (i + 1), () => jumpTo(title)));
          card.append(button('Back to comparison', () => jumpTo(heading)));
        });
        heading.after(shortcuts);
      }
      if (!rows.length) panel.append(node('p', 'Add a completed assessment from this Trade workspace. Your draft has not changed.'));
    }
    function open(source = document.activeElement) {
      returnFocus = source; returnScroll = window.scrollY;
      render(); panel.hidden = false;
      panel.querySelector('h3').focus({preventScroll: true}); panel.scrollIntoView({block: 'start'});
    }
    function openRevision(rows, source) {
      const scope = environment().scope;
      if (rows.length !== 2 || rows.some(row => !wellFormed(row) || !sameScope(row, scope) ||
          row.proposal?.active_roster_id !== scope.roster || !known(row.proposal?.partner_roster_id) ||
          JSON.stringify(row).length > 100000) || rows[0].proposal.partner_roster_id !== rows[1].proposal.partner_roster_id ||
          rows[0].id === rows[1].id) return false;
      revisionRows = rows; open(source); return true;
    }
    function openSelected() { revisionRows = null; open(); }
    function refresh() {
      if (revisionRows && !returnFocus?.isConnected) close();
      const rows = entries(); tray.hidden = !rows.length; tray.replaceChildren();
      tray.append(node('span', rows.length + ' of 2 offers selected. '), button('Compare selected offers', openSelected));
      if (targetComparison(rows)) {
        tray.append(node('p', 'Pinned: ' + rows.map(row => targetLabel(row) || row.summary.partner).join(' · ')),
          options.targetChooser());
      }
      if (!panel.hidden) {
        const focused = panel.contains(document.activeElement);
        render(); if (focused) panel.querySelector('h3').focus({preventScroll: true});
      }
    }
    function add(entry, source) {
      if (!wellFormed(entry) || !sameScope(entry, environment().scope) || JSON.stringify(entry).length > 100000) return false;
      const nearby = () => {
        source.parentElement.querySelector('.tw-compare-open')?.remove();
        const action = button('Open comparison', openSelected); action.className = 'tw-compare-open'; source.after(action);
      };
      const rows = entries();
      const selected = rows.findIndex(row => row.id === entry.id);
      if (selected !== -1) {
        if (entry.context?.stale_reason || (entry.target && !rows[selected].target)) { save(rows.map((row, i) => i === selected ? entry : row)); nearby(); }
        else openSelected();
        return true;
      }
      if (rows.length < 2) { save([...rows, entry]); nearby(); return true; }
      source.parentElement.querySelector('.tw-comparison-replace')?.remove();
      const choices = node('div', null, 'tw-comparison-replace'); choices.setAttribute('role', 'group'); choices.setAttribute('aria-label', 'Replace selected comparison offer');
      choices.append(node('p', 'Two offers are selected. Choose which to replace; your draft stays unchanged.'));
      for (let i = 0; i < 2; i++) choices.append(button('Replace offer ' + (i + 1), () => { save(rows.map((row, n) => n === i ? entry : row)); choices.remove(); nearby(); }));
      choices.append(button('Keep both selected offers', () => choices.remove())); source.after(choices); return true;
    }
    refresh();
    return {add, refresh, open: openSelected, openRevision};
  }
  // Interpret only the recorded admission. Never infer intent from prices or history.
  function negotiation(e, d, closed = false) {
    const final = d.final_decision;
    if (!final?.classification) return null;
    const state = final.classification, checks = e.package_adjustment || {};
    const own = checks.active || {}, other = checks.partner || {};
    const price = e.market_evidence;
    const complete = price?.availability === 'full' && [price.sent?.total, price.received?.total].every(Number.isFinite);
    const periods = [d.lineup_comparisons?.current_week, d.partner_lineup_comparisons?.current_week];
    const usable = row => ['supported', 'provisional'].includes(row?.state) && Number.isFinite(row.delta);
    const matched = periods.every(usable) && periods[0].weeks?.length === 1 &&
      periods[1].weeks?.length === 1 && periods[0].weeks[0] === periods[1].weeks[0] &&
      // Partner periods use the common evaluation season and omit the redundant field.
      (periods[1].season == null || periods[0].season === periods[1].season);
    const limited = other.blocks_recommendation || state === 'COUNTERPARTY LIMITED';
    const result = (position, stop) => ({position, stop, complete,
      coverage: !matched ? 'Both starting lineups could not be compared for the same week.'
        : periods.some(row => row.state === 'provisional') ? 'Confirm the projections before relying on these gains or losses.'
        : 'Both teams have projections for Week ' + periods[0].weeks[0] + '.'});
    if (closed || Object.values(d.lineup_timing?.sides || {}).some(side => side.state === 'closed'))
      return result('Future planning only', 'Wait for an open trade window and check the lineups again.');
    if (own.spots_to_resolve > 0 || other.spots_to_resolve > 0)
      return result('Resolve roster space first', 'Remove an extra player or identify a legal move before counting the return.');
    if ((e.neutral_assessment || e).reason_codes?.includes('SEVERE_MARKET_LOSS'))
      return result('Walk away at this price', 'You would receive less than half the Market value you give up. Ask for more before discussing an addition.');
    if (state === 'HARD INVALID') return result('This package needs changes', 'Resolve the roster or ownership issue before offering more.');
    if (final.side_assessment === 'REJECT' || final.side_assessment === 'NOT WORTH IT' || own.blocks_recommendation)
      return result('Walk away at this price', 'Reduce what you send or ask for a stronger return. Do not add another asset.');
    if (!complete || state === 'MISSING REQUIRED EVIDENCE')
      return result('Hold off on concessions', complete ? 'Check the missing roster or projection evidence before adding value.' : 'Confirm the missing Market prices before you offer more.');
    if (state === 'ANALYSIS GOAL REQUIRED') return result('Choose a goal first', 'Decide how much current production matters before spending picks.');
    const plan = d.franchise_decision;
    if (plan?.withhold) return result(plan.headline, plan.next_step);
    if (limited) {
      if (usable(periods[1]) && periods[1].delta < 0)
        return result('Their lineup is the obstacle', 'Try replacing the production they lose. Stop if that costs you the benefit of the trade.');
      return result('Their incentive is unclear', 'Change what they get before increasing your offer. A closer price alone may not help them.');
    }
    if (plan && final.qualified) return result(verdictLabel(plan.headline), plan.next_step);
    if (final.qualified && e.offer_comparison?.version === 'offer_terms_v1' && e.offer_comparison.stop)
      return result('How to negotiate', e.offer_comparison.stop);
    if (final.qualified === true && state === 'CREDIBLE RECOMMENDATION') {
      const gains = matched && periods.every(row => row.delta > 0);
      return result(gains ? 'Both lineups project to improve' : 'Reasonable opening offer',
        'Start with these terms. Stop if an addition loses your goal or leaves either roster short.');
    }
    return result('No clear case to offer more', 'Keep your assets unless a revised offer meets your goal and helps the other team.');
  }
  function depthView(out, evidence, node, retained) {
    const strategy = evidence?.strategy;
    if (typeof strategy?.lead === 'string' && strategy.lead)
      out.append(node('p', strategy.lead, 'tw-drawback tw-strategic-caution'));
    const lines = Array.isArray(strategy?.lines) ? strategy.lines.filter(x => typeof x === 'string' && x) : [];
    if (lines.length) {
      const plan = node('details', null, 'tw-strategy-review'), list = node('ul');
      plan.append(node('summary', (retained ? 'Recorded strategy' : 'Strategy') + ' and trade-offs'), list);
      for (const line of lines) list.append(node('li', line));
      if (!retained && strategy.inventory === true) {
        const space = node('a', 'Plan roster space');
        space.href = '/front-offices/roster-space';
        plan.append(space);
      }
      out.append(plan);
    }
    const notes = node('details', null, 'tw-decision-depth');
    notes.append(node('summary', (retained ? 'Recorded' : 'Projected') + ' backup options for both teams'));
    let shown = false;
    for (const [side, name] of [['active', 'Your team'], ['partner', 'Their team']]) {
      const facts = evidence?.[side];
      if (!facts) continue;
      if (typeof facts.alert === 'string' && facts.alert)
        out.append(node('p', name + ' · ' + facts.alert, 'tw-drawback'));
      if (!Array.isArray(facts.lines) || !facts.lines.length) continue;
      const list = node('ul');
      for (const line of facts.lines) if (typeof line === 'string') list.append(node('li', line));
      notes.append(node('h4', name), list);
      shown = true;
    }
    if (shown) {
      notes.append(node('p', 'Each example removes one projected starter after the trade. Other starters can switch slots. These are separate scenarios using recorded projections. Missing projections can hide options. A projected QB may have a limited role or miss the game.'));
      out.append(notes);
    }
  }
  const api = {depthView, negotiation, recordedPeriod, tradeIdeaKey, addedPick, customerText, verdictLabel, recordedPriceLines, acquisitionView, compatibility, targetCompatibility, windows, sameScope, wellFormed, create, readCapital, capitalView};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else globalThis.DTOSOfferComparison = api;
})();
