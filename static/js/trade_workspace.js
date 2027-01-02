/* One temporary, account/session/league-bound proposal. No external execution. */
(() => {
  'use strict';
  function tradeTabOwner() {
    // sessionStorage can be cloned by window.open. A non-secret per-window
    // marker separates editable drafts without sharing assets between tabs.
    const match = window.name.match(/\|dtos-trade-tab=([a-zA-Z0-9-]+)$/);
    if (match) return match[1];
    const value = crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + '-' + Math.random().toString(36).slice(2);
    window.name += '|dtos-trade-tab=' + value;
    return value;
  }
  // Home ends only this tab's authorized league workflow, including temporary
  // Trade strategy. Explicit franchise goals and other tabs/leagues stay intact.
  const homeBoundary = document.getElementById('trade-home-boundary');
  if (homeBoundary) {
    const endWorkflow = () => {
      try {
        const context = JSON.parse(homeBoundary.dataset.workspaceContext);
        if (!context.binding) return;
        const key = 'dtos-trade-workspace:' + context.binding;
        const saved = JSON.parse(sessionStorage.getItem(key) || 'null');
        if (saved && !saved.endedAtHome) sessionStorage.setItem(key, JSON.stringify({...saved,
          endedAtHome: true, resetGeneration: String(Date.now()) + ':' + Math.random().toString(36).slice(2)}));
      } catch (_) { /* Storage-disabled browsing does not affect server authority. */ }
    };
    endWorkflow(); addEventListener('pageshow', endWorkflow);
  }
  // Presentation only: retain canonical precision and unavailable evidence.
  function displayPoints(value) {
    if (typeof value !== 'number' || !Number.isFinite(value)) return 'Unavailable';
    const displayed = value.toFixed(2);
    return displayed === '-0.00' ? '0.00' : displayed;
  }
  // Derived Market totals only. Individual projections use the canonical
  // player/week display supplied by the server, never this formatter.
  function marketParts(value) {
    const [digits, exponent = '0'] = String(value).toLowerCase().split('e');
    return {integer: BigInt(digits.replace('.', '')), scale: (digits.split('.')[1] || '').length - Number(exponent)};
  }
  function displayMarketUnits(integer, scale) {
    // Match canonical manager_points (decimal half-even) when a prepared display
    // is absent. Keep exact arithmetic; never round individual projections.
    const negative = integer < 0n, magnitude = negative ? -integer : integer;
    let cents;
    if (scale > 2) {
      const divisor = 10n ** BigInt(scale - 2), quotient = magnitude / divisor, remainder = magnitude % divisor;
      cents = quotient + (remainder * 2n > divisor || remainder * 2n === divisor && quotient % 2n === 1n ? 1n : 0n);
    } else cents = magnitude * 10n ** BigInt(2 - scale);
    const fraction = String(cents % 100n).padStart(2, '0').replace(/0+$/, '');
    return (negative && cents ? '-' : '') + String(cents / 100n) + (fraction ? '.' + fraction : '');
  }
  function displayMarket(value) {
    if (typeof value !== 'number' || !Number.isFinite(value)) return 'Unavailable';
    const parts = marketParts(value);
    return displayMarketUnits(parts.integer, parts.scale);
  }
  document.querySelectorAll('[data-trade-proposal]').forEach(button => button.onclick = async () => {
    button.disabled = true;
    try {
      const proposal = JSON.parse(button.dataset.tradeProposal);
      const destination = button.dataset.tradeDestination === 'calculator' ? 'calculator' : 'create';
      const response = await fetch('/api/trades/workspace?front_office=' + proposal.active_roster_id + (destination === 'calculator' ? '&mode=calculator' : ''), {credentials: 'same-origin'});
      if (!response.ok) throw new Error('Workspace unavailable');
      const w = await response.json();
      if (w.active_front_office !== proposal.active_roster_id
          || (proposal.roster_plan_binding && proposal.roster_plan_binding !== w.workspace_context.binding)) {
        throw new Error('Franchise changed');
      }
      for (const [owner, ids] of [[proposal.active_roster_id, proposal.assets_sent], [proposal.partner_roster_id, proposal.assets_received]]) {
        const assets = w.teams.find(t => t.roster_id === owner)?.assets || [];
        if (!Array.isArray(ids) || ids.some(id => !assets.some(a => a.asset_id === id))) throw new Error('Ownership changed');
      }
      const key = 'dtos-trade-workspace:' + w.workspace_context.binding;
      const retained = JSON.parse(sessionStorage.getItem(key) || 'null');
      const owner = tradeTabOwner();
      // A new explicit offer supersedes an ended or other-tab draft; its old
      // objective and proposal-specific constraints must not follow the import.
      const saved = retained && !retained.endedAtHome && (!retained.tabOwner || retained.tabOwner === owner) ? retained : {};
      const fromRosterPlan = proposal.roster_plan_binding === w.workspace_context.binding;
      const planningPrices = proposal.valuation_mode === 'custom' && w.personalization?.available === true
        ? 'custom' : 'neutral';
      const planningGoal = ['WIN NOW', 'RETOOL', 'REBUILD'].includes(proposal.goal) ? proposal.goal : '';
      sessionStorage.setItem(key, JSON.stringify({...saved, schema: 2, tabOwner: owner, endedAtHome: false,
        ...(fromRosterPlan ? {valuationMode: planningPrices, draftGoal: planningGoal} : {}),
        resetGeneration: String(Date.now()) + ':' + Math.random().toString(36).slice(2),
        currentProposal: {partner: proposal.partner_roster_id, sent: proposal.assets_sent, received: proposal.assets_received},
        originalProposal: null, previewProposal: null, adoptedProposal: null, currentAssessment: null,
        originWorkflow: destination === 'calculator' && (proposal.assets_sent.includes(saved.requiredOutgoingAsset) || proposal.assets_received.includes(saved.requiredIncomingAsset)) ? saved.originWorkflow : 'create',
        requiredOutgoingAsset: destination === 'calculator' && proposal.assets_sent.includes(saved.requiredOutgoingAsset) ? saved.requiredOutgoingAsset : null,
        requiredIncomingAsset: destination === 'calculator' && proposal.assets_received.includes(saved.requiredIncomingAsset) ? saved.requiredIncomingAsset : null,
        ownership: w.workspace_context.ownership_generation}));
      location.assign('/trades/' + destination + '?front_office=' + proposal.active_roster_id);
    } catch (_) { button.textContent = 'Unable to open this proposal. Refresh the page and try again.'; button.disabled = false; }
  });
  const root = document.getElementById('trade-builder');
  if (!root) return;
  const tabOwner = tradeTabOwner();
  const replacePage = url => window.dtosNavigation ? window.dtosNavigation.replace(url) : location.replace(url);
  const el = id => document.getElementById(id), active = Number(root.dataset.frontOffice);
  const savedOfferId = new URL(location.href).searchParams.get('shortlist');
  const calculator = root.dataset.tradeWorkflow === 'calculator';
  const marketEditor = calculator || root.dataset.tradeWorkflow === 'create';
  const flow = calculator ? 'create' : root.dataset.tradeWorkflow.replace('-', '_');
  let workspace, revision = 0, runSequence = 0, side = root.dataset.tradeWorkflow === 'trade-for' ? 'received' : 'sent', busy = false, entryBlocked = false, departed = false;
  let balanceRequest = null, activeRequest = null, navigationHandoff = false;
  let openPriceEvaluation = null;
  const targeted = flow === 'shop' || flow === 'trade_for';
  const discoveryFlow = targeted || flow === 'recommended';
  const goalLabels = {'WIN NOW': 'Win Now', RETOOL: 'Retool', REBUILD: 'Rebuild', '': 'No explicit goal'};
  let savedGoal = '', savedGoalOrigin = '', draftGoal = '', workflowGoals = {}, displayedSearch = null;
  const recommendationPartner = Number(root.dataset.recommendationPartner || 0);
  let partnerGoalOverride = null;
  const goalOverridden = () => recommendationPartner ? partnerGoalOverride !== null : Object.hasOwn(workflowGoals, flow);
  const goalOrigin = () => goalOverridden() ? 'Temporary override for this workflow' : savedGoalOrigin;
  const targetId = () => flow === 'shop' ? session.requiredOutgoingAsset : session.requiredIncomingAsset;
  const targetOwner = id => workspace.teams.find(t => t.assets.some(a => a.asset_id === id));
  function searchContext(run) {
    const goal = run ? (goalLabels[run.goal] || 'Goal not recorded') : 'Goal not recorded';
    const caption = node('p', 'Search goal: ' + goal + (run?.origin ? ' · ' + run.origin : '')
      + (run?.target ? ' · Target: ' + run.label : '')
      + (run?.partner ? ' · Partner: ' + run.partnerLabel : ''), 'tw-search-context');
    if (run?.target) caption.dataset.targetAssetId = run.target;
    return caption;
  }
  let balanceFeedback = null;
  let searchFeedback = null;
  function searchStatus(text, state, offerRevision = revision, requestGeneration = runSequence) {
    if (!el('recommendation-status') || offerRevision !== revision || requestGeneration !== runSequence) return;
    searchFeedback = {text, state, offerRevision, requestGeneration};
    el('recommendation-status').dataset.searchState = state;
    el('recommendation-status').textContent = text; el('recommendation-status').dataset.state = state;
    el('trade-operation-announcement').textContent = text;
  }
  function operationStatus(text, state) {
    searchFeedback = null;
    el('recommendation-status').textContent = text;
    el('recommendation-status').dataset.state = state;
    el('trade-operation-announcement').textContent = text;
  }
  const balanceStatus = (text, offerRevision = revision, requestGeneration = runSequence) => {
    if (offerRevision !== revision || requestGeneration !== runSequence) return;
    balanceFeedback = {text, offerRevision, requestGeneration};
    el('calculator-balance-status').textContent = balanceFeedback.text;
  };
  function clearStaleBalanceFeedback() {
    if (!balanceFeedback || (balanceFeedback.offerRevision === revision && balanceFeedback.requestGeneration === runSequence)) return;
    balanceFeedback = null; el('calculator-balance-status').textContent = '';
    if (lastOffersIsBalance) { lastOffers = null; lastOffersIsBalance = false; }
  }
  const clearBalancePreview = () => { if (session.previewProposal?.preview_balance_adjustment) session.previewProposal = null; };
  function cancelBalance() {
    if (!activeRequest) return;
    activeRequest.abort(); activeRequest = null; balanceRequest = null; revision++; runSequence++; busy = false;
    betterSearch?.cancelled(); betterSearch = null;
    balanceStatus('Search cancelled. Your current offer is retained.');
  }
  // One account/session/league-bound state. Controls are views of these exact IDs.
  const session = {schema: 2, resetGeneration: null, currentProposal: {sent: [], received: [], partner: 0}, originalProposal: null,
    previewProposal: null, adoptedProposal: null, requiredOutgoingAsset: null, requiredIncomingAsset: null,
    protectedAssets: [], excludedAssets: [], overrideSavedProtections: [], adjustmentConstraints: {}, originWorkflow: flow, shopSearchPartner: 0,
    shopScopeAsset: null, shopPreference: 'best_overall', shopPosition: 'QB', currentAssessment: null, comparisonOffers: [], recommendationProtectedAssets: []};
  let comparison = null;
  const excludedFamilies = new Set(); let displayedFamilies = []; let lastOffers = null; let lastOffersIsBalance = false; let searchExhausted = false; let hasDiscovered = false;
  let valuationMode = 'neutral', personalRevisionStale = false, checkingPersonal = false;
  let paintValuationHelp = () => {};
  let interruptedNavigation = false;
  let betterSearch = null;
  const latestEvidence = {};
  const sourceKeys = ['market_generation', 'projection_generation', 'historical_generation'];
  const selected = session.currentProposal, filters = {sent: {q: '', pos: 'ALL'}, received: {q: '', pos: 'ALL'}};
  const team = id => workspace?.teams.find(t => t.roster_id === Number(id));
  const asset = id => workspace?.teams.flatMap(t => t.assets).find(a => a.asset_id === id);
  const label = a => a.raw_label || a.label;
  const assetName = id => label(asset(id) || {}) || 'Asset name not recorded';
  const franchiseName = id => team(id)?.team_name || 'Name not recorded';
  const partner = () => selected.partner;
  const setPartner = id => { selected.partner = Number(id); el('trade-partner').value = flow === 'shop' ? (session.shopSearchPartner ? String(session.shopSearchPartner) : '') : Number(id) ? String(id) : ''; };
  // Investigation shortcuts get one disposable search per binding. Seed it
  // with existing protections, leaving the Calculator and saved results intact.
  const investigation = targeted && new URL(location.href).searchParams.get('investigate') === '1';
  const primaryKey = () => 'dtos-trade-workspace:' + workspace.workspace_context.binding;
  const storageKey = () => primaryKey() + (investigation ? ':investigate' : '');
  const node = (tag, text, cls) => { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; };
  function appendPartnerHistory(target, context, beforeVisit = null) {
    // Presentation only. History reauthorizes the active league; a saved
    // package or opaque workspace binding is never authorization.
    try {
      const current = workspace?.workspace_context, manager = workspace?.manager_context;
      const league = manager?.league_id, proposal = JSON.parse(context?.identity?.package || 'null');
      if (!current?.binding || context?.identity?.binding !== current.binding ||
          typeof league !== 'string' || !/^[a-zA-Z0-9_-]{1,100}$/.test(league) || league !== current.league_id ||
          workspace.active_front_office !== active || current.roster_id !== active || manager.roster_id !== active ||
          !Array.isArray(proposal) || proposal.length !== 3 || !Array.isArray(proposal[1]) || !Array.isArray(proposal[2])) return;
      const id = proposal[0], sourceLeague = context.evaluation?.provenance?.inputs?.league_id;
      if (!Number.isSafeInteger(id) || id <= 0 || id === active || sourceLeague && sourceLeague !== league ||
          !Array.isArray(workspace.teams) || workspace.teams.filter(t => t?.roster_id === active).length !== 1) return;
      const matches = workspace.teams.filter(t => t?.roster_id === id);
      if (matches.length !== 1) return;
      const link = node('a', 'See franchise trade history', 'ds-action tw-partner-history');
      link.href = '/history/team/' + encodeURIComponent(league + ':franchise:' + id);
      link.setAttribute('aria-label', 'See franchise trade history for ' + matches[0].team_name);
      link.addEventListener('click', event => {
        if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        if (beforeVisit) beforeVisit();
        else persist();
      });
      target.append(link);
    } catch (_) { /* Unknown or malformed retained identity cannot create a link. */ }
  }
  el('trade-result').dataset.assessmentState = 'not_evaluated';
  function message(text, error = false) { const box = el('trade-result'); delete box.dataset.assessment; delete box.dataset.assessmentFreshness; box.dataset.assessmentState = 'not_evaluated'; box.hidden = false; box.className = error ? 'tw-error' : ''; box.replaceChildren(node('p', text)); }
  function personalChangedNotice() {
    message('Saved personal rankings, permissions or source evidence changed. Your exact draft is retained; reload current facts before evaluating or searching.', true);
    const reload = node('button', 'Reload current facts'); reload.type = 'button'; reload.onclick = () => location.reload();
    el('trade-result').append(reload);
  }
  const pricingConflicts = new Set(['personal_market_changed', 'personal_revision_changed', 'personal_context_changed', 'personal_market_incompatible']);
  const workspaceURL = () => '/api/trades/workspace?front_office=' + active + (marketEditor ? '&mode=calculator' : '');

  function requirePriceReview() {
    personalRevisionStale = true;
    session.previewProposal = null;
    lastOffers = null;
    displayedSearch = null;
    if (session.currentAssessment) staleAssessment('Prices or personal preferences changed. This assessment shows the original prices.');
    persist();
    paintValuationHelp();
    renderPriceRecovery();
  }

  function renderPriceRecovery() {
    const panel = el('trade-price-recovery');
    if (!panel) return;
    panel.hidden = false;
    panel.replaceChildren(node('strong', 'Prices changed while you were building this trade.'),
      node('p', 'Your offer is still here.'));
    const review = node('button', 'Review updated prices');
    review.type = 'button';
    review.onclick = () => refreshPrices(panel, review);
    panel.append(review);
  }

  async function refreshPrices(panel, button) {
    if (button.disabled || busy || departed) return;
    const requestRevision = revision;
    const binding = workspace.workspace_context.binding;
    const basis = valuationMode;
    const compared = [...new Set([...selected.sent, ...selected.received,
      session.requiredOutgoingAsset, session.requiredIncomingAsset].filter(Boolean))];
    const prices = (source, id) => {
      const available = source.teams.flatMap(t => t.assets).find(a => a.asset_id === id);
      return {name: available && label(available), neutral: available?.trade_value,
        custom: source.personalization?.values?.[id]};
    };
    const before = new Map(compared.map(id => [id, prices(workspace, id)]));
    const currentView = () => !departed && revision === requestRevision && valuationMode === basis
      && workspace.workspace_context.binding === binding && panel.contains(button);
    button.disabled = true;
    panel.querySelector('p').textContent = 'Checking prices and ownership…';
    try {
      const reply = await fetch(workspaceURL(), {credentials: 'same-origin', cache: 'no-store'});
      if (!reply.ok) throw Error('Price review could not load. Try again from this workspace.');
      const next = await reply.json();
      if (!currentView()) return;
      if (next.workspace_context?.binding !== binding || next.active_front_office !== active) {
        throw Error('This workspace belongs to a different session, league or franchise. Open Trade Center to check your current context.');
      }
      if (!next.personalization || !Array.isArray(next.teams)) throw Error('Price evidence is still being prepared.');
      if (basis === 'custom' && next.personalization.available !== true) {
        throw Error('Custom prices need more Market evidence. Your offer is still here. Try again when those prices are ready.');
      }
      const rows = node('ul', null, 'tw-refreshed-prices');
      for (const id of compared) {
        const old = before.get(id), latest = prices(next, id);
        const expected = selected.sent.includes(id) || id === session.requiredOutgoingAsset ? active
          : selected.received.includes(id) ? partner() : null;
        const holder = next.teams.find(t => t.assets.some(a => a.asset_id === id));
        const oldHolder = targetOwner(id)?.roster_id;
        const reasons = [];
        if (!holder || (expected !== null && holder.roster_id !== expected) ||
            (id === session.requiredIncomingAsset && holder.roster_id !== oldHolder))
          reasons.push('Ownership changed. Check this asset before running another analysis.');
        for (const key of basis === 'custom' ? ['custom', 'neutral'] : ['neutral']) {
          const amount = value => Number.isFinite(value) ? displayMarket(value) : 'Unavailable';
          if (old[key] !== latest[key] || !Number.isFinite(latest[key]))
            reasons.push((key === 'custom' ? 'Custom' : 'Market') + ' ' + amount(old[key]) + ' → ' + amount(latest[key]));
        }
        if (reasons.length) rows.append(node('li', (latest.name || old.name || 'Selected asset') + ' · ' + reasons.join(' · ')));
      }
      const accept = node('button', 'Use updated prices');
      accept.type = 'button';
      accept.onclick = () => {
        if (!panel.contains(accept) || departed || revision !== requestRevision || valuationMode !== basis) return;
        workspace = {...workspace, ...next, personalization: Object.assign(workspace.personalization, next.personalization)};
        personalRevisionStale = false;
        revision++;
        paintValuationHelp();
        persist();
        paint();
        panel.replaceChildren(node('p', 'Prices reviewed. Choose Evaluate, Even out the price or Find offers to run another analysis.'));
        el(marketEditor ? 'trade-run' : 'trade-find')?.focus();
      };
      panel.querySelector('p').textContent = rows.childElementCount
        ? 'Review the changes before running another analysis.' : 'Selected prices are unchanged. Review the current evidence before continuing.';
      button.after(rows, accept);
      accept.focus();
    } catch (error) {
      if (currentView()) panel.querySelector('p').textContent = error.message;
    } finally {
      button.disabled = false;
    }
  }

  async function checkPersonalRevision() {
    if (!workspace?.personalization || checkingPersonal || departed || document.hidden || window.dtosNavigation?.checking) return;
    checkingPersonal = true;
    const binding = workspace.workspace_context.binding;
    try {
      const response = await fetch('/api/my-dtos', {credentials: 'same-origin', cache: 'no-store'});
      const state = response.ok ? await response.json() : null;
      if (departed || workspace.workspace_context.binding !== binding) return;
      // Optional ranking preparation must not block the established Neutral
      // workflow. Explicit requests still enforce authorization and revision
      // admission on the server. Auth, scope conflicts and Custom stay closed.
      if (!response.ok && valuationMode === 'neutral' && ![401, 403, 409].includes(response.status)) return;
      const p = workspace.personalization;
      if (!response.ok || state.revision !== p.revision || (state.generation && p.market_generation && state.generation !== p.market_generation) ||
          (state.context && (state.context.league_id !== workspace.workspace_context.league_id || Number(state.context.roster_id) !== active))) {
        personalRevisionStale = true; activeRequest?.abort(); activeRequest = null; balanceRequest = null; revision++; runSequence++; busy = false;
        if (response.ok && (!state.context || (state.context.league_id === workspace.workspace_context.league_id
            && Number(state.context.roster_id) === active))) {
          requirePriceReview();
          paint();
        } else {
          session.previewProposal = null; lastOffers = null;
          if (session.currentAssessment) staleAssessment('Personal ranking revision or source changed');
          paintValuationHelp(); persist(); paint(); personalChangedNotice();
        }
      }
    } catch (_) { /* A later explicit request still performs server-side admission and final revision checks. */ }
    finally { checkingPersonal = false; }
  }
  addEventListener('focus', checkPersonalRevision);
  function personalPayload() { const p = workspace?.personalization; return p ? {override_saved_protections: [...session.overrideSavedProtections], valuation_mode: valuationMode, personal_revision: p.revision, personal_market_generation: p.market_generation, personal_baseline_generation: p.baseline_generation} : {}; }
  function payload() { return {...personalPayload(), workflow: flow, strategy: el('trade-strategy').value || null, active_roster_id: active, partner_roster_id: partner(), assets_sent: [...selected.sent], assets_received: [...selected.received], protected_assets: [...session.protectedAssets], excluded_assets: [...session.excludedAssets], asset_id: flow === 'shop' ? session.requiredOutgoingAsset || selected.sent[0] : session.requiredIncomingAsset || selected.received[0], workspace_context: workspace.workspace_context}; }
  function persist(updateHistory = true, draftSession = session) {
    if (departed) return;
    if (!updateHistory && draftSession !== session) navigationHandoff = true;
    const navigationView = {workflow: flow, filters: Object.fromEntries(['sent','received'].map(key => [key, {q: String(filters[key]?.q || '').slice(0,200), pos: String(filters[key]?.pos || '').slice(0,16),
        offset: filters[key]?.offset || 0}])), side, interrupted: interruptedNavigation,
      includePicks: el('trade-include-picks')?.checked !== false,
      typeFilter: el('recommendation-filter')?.value || 'all',
      positionFilter: el('recommendation-position')?.value || '',
      teamNeedChoice: session.teamNeedChoice || null,
      assistOpen: !el('trade-assist').hidden, reviewOpen: !el('trade-review').hidden,
      openPriceEvaluation,
      details: Object.fromEntries(['trade-asset-options','trade-search-options','shop-refinements'].map(id => [id, !!el(id)?.open]))};
    const strategy = el('trade-strategy').value;
    const draft = {...draftSession, valuationMode, tabOwner, navigationView, workflowGoals, strategy,
      draftGoal: discoveryFlow ? draftGoal : strategy, ownership: workspace.workspace_context.ownership_generation};
    try {
      draft.savedAt = Date.now();
      sessionStorage.setItem(storageKey(), JSON.stringify(draft));
      const keys = Object.keys(sessionStorage).filter(key => key.startsWith('dtos-trade-workspace:'));
      const savedAt = key => { try { return JSON.parse(sessionStorage.getItem(key) || '{}')?.savedAt || 0; } catch (_) { return 0; } };
      keys.sort((a,b) => savedAt(b) - savedAt(a));
      for (const key of keys.slice(12)) sessionStorage.removeItem(key);
    } catch (_) { /* Storage-disabled browsing still works in this page. */ }
    if (!updateHistory) return;
    // Each browser entry retains its own small draft, not search results. Only
    // reload/history may restore it, and only under fresh server authorization.
    try { history.replaceState({...history.state, dtosTrade: {
      binding: workspace.workspace_context.binding, workflow: flow,
      preload: root.dataset.preloadAsset, draft: {...draft, recommendedSearch: null, targetedSearch: null, comparisonOffers: null}
    }}, ''); } catch (_) { /* History-disabled browsing still works. */ }
  }
  function retainedDraft() {
    try {
      const saved = JSON.parse(sessionStorage.getItem(storageKey()) || 'null');
      if (!investigation) return saved;
      const primary = JSON.parse(sessionStorage.getItem(primaryKey()) || 'null');
      if (!primary || saved?.savedAt > primary.savedAt) return saved;
      if (primary.endedAtHome || primary.tabOwner !== tabOwner) return null;
      const {protectedAssets, excludedAssets, recommendationProtectedAssets, workflowGoals, draftGoal, valuationMode, ownership} = primary;
      return {schema:2, tabOwner, protectedAssets, excludedAssets, recommendationProtectedAssets, workflowGoals, draftGoal, valuationMode, ownership,
        currentProposal: {sent:[], received:[], partner:0}};
    }
    catch (_) { return null; }
  }
  function restoredDraft() {
    if (departed) return null;
    const navigation = performance.getEntriesByType('navigation')[0]?.type;
    const entry = history.state?.dtosTrade;
    const retained = retainedDraft();
    if (retained?.tabOwner && retained.tabOwner !== tabOwner) return {...retained, endedAtHome:true};
    if (retained?.endedAtHome) return retained;
    if (entry?.draft && entry.draft.resetGeneration !== retained?.resetGeneration && retained?.resetGeneration) {
      departed = true; replacePage('/trades/create?front_office=' + active); return retained;
    }
    if (['reload', 'back_forward'].includes(navigation) && entry?.binding === workspace.workspace_context.binding &&
        entry.workflow === flow && entry.preload === root.dataset.preloadAsset) return entry.draft;
    return retainedDraft();
  }
  function syncLocks() { if (el('shop-protected')) for (const option of el('shop-protected').options) option.selected = session.protectedAssets.includes(option.value); }
  const offseasonProtections = new Set();
  function loadOffseasonControl() {
    const control = el('trade-offseason-protect');
    if (!control) return;
    const status = el('trade-offseason-status'), list = el('trade-offseason-list');
    control.disabled = false;
    control.onclick = async () => {
      if (busy) return;
      control.disabled = true;
      const binding = workspace.workspace_context.binding;
      try {
        const response = await fetch('/api/offseason-plan/protections?' + new URLSearchParams({binding}),
          {credentials: 'same-origin', cache: 'no-store'});
        if (!response.ok) throw Error('Plan unavailable');
        const loaded = await response.json();
        if (loaded.binding !== binding || workspace.workspace_context.binding !== binding) throw Error('League changed');
        const owned = new Set((team(active)?.assets || []).map(a => a.asset_id));
        offseasonProtections.clear();
        for (const id of loaded.assets) if (owned.has(id)) offseasonProtections.add(id);
        const paintChoices = () => {
          list.replaceChildren();
          list.hidden = !offseasonProtections.size;
          status.textContent = offseasonProtections.size
            ? 'These assets stay out of generated packages. You can edit the list before searching.'
            : 'No offseason protections are applied.';
          for (const row of protectionFacts([...offseasonProtections])) {
            const item = node('li', row.label + ' '), remove = node('button', 'Remove');
            remove.type = 'button';
            remove.setAttribute('aria-label', 'Remove offseason protection for ' + row.label);
            remove.onclick = () => {
              if (busy) return;
              offseasonProtections.delete(row.id); paintChoices(); control.focus();
            };
            item.append(remove); list.append(item);
          }
        };
        paintChoices();
      } catch {
        status.textContent = 'Could not load protections. Reopen your plan to check your league and saved choices.';
      } finally { control.disabled = false; }
    };
  }
  function addLock(kind, id) { if (!session[kind].includes(id)) session[kind].push(id); syncLocks(); persist(); }
  function protectionFacts(ids) {
    return ids.map(id => {
      const a = asset(id);
      const original = a?.kind === 'pick' ? ` · ${a.season} round ${a.round} · Original franchise: ${franchiseName(a.original_roster_id)}` : '';
      return {id, label: assetName(id) + original};
    });
  }
  function appliedProtections(out, facts) {
    const section = node('section', null, 'tw-applied-protections');
    section.setAttribute('aria-label', 'Protections applied to this search');
    section.append(node('h4', 'Outgoing protections applied'));
    if (!Array.isArray(facts)) section.append(node('p', 'This earlier search did not retain its exact protection settings. No new restrictions are inferred.'));
    else if (!facts.length) section.append(node('p', 'No outgoing asset protections were applied to this search.'));
    else for (const row of facts) {
      const item = node('p', row.label); item.dataset.assetId = row.id; section.append(item);
    }
    section.append(node('small', 'Protections limit outgoing assets; they do not explain a trade’s verdict.'));
    out.append(section);
  }
  function paintSearchProtections() {
    const picker = el('recommendation-protection-asset'); if (!picker) return;
    const selectedId = picker.value, protectedIds = session.recommendationProtectedAssets;
    picker.replaceChildren(new Option('Choose an owned asset', ''));
    for (const row of protectionFacts((team(active)?.assets || []).map(a => a.asset_id).filter(id => !protectedIds.includes(id)))) {
      picker.append(new Option(row.label, row.id));
    }
    if (Array.from(picker.options).some(o => o.value === selectedId)) picker.value = selectedId;
    picker.disabled = busy;
    el('recommendation-protection-add').disabled = busy || !picker.value;
    el('recommendation-protection-count').textContent = 'Protect assets & options · ' + (protectedIds.length ? protectedIds.length + ' selected' : 'none');
    el('recommendation-protection-selection').hidden = !protectedIds.length;
    const list = el('recommendation-protection-list'); list.replaceChildren();
    for (const row of protectionFacts(protectedIds)) {
      const item = node('li'), remove = node('button', 'Remove protection'); item.dataset.assetId = row.id; remove.type = 'button'; remove.disabled = busy;
      remove.setAttribute('aria-label', 'Remove protection for ' + row.label); remove.dataset.protectedAsset = row.id;
      remove.onclick = () => { if (busy) return; session.recommendationProtectedAssets = protectedIds.filter(id => id !== row.id); positionChanged(false); picker.focus({preventScroll: true}); };
      item.append(node('span', row.label), remove); list.append(item);
    }
    el('recommendation-protection-clear').hidden = !protectedIds.length;
    el('recommendation-protection-clear').disabled = busy;
  }
  function changed() { el('trade-evaluation-retained')?.remove(); session.currentAssessment = null; cancelBalance(); const focusId = document.activeElement?.dataset.assetId; revision++; session.previewProposal = null; lastOffers = null; lastOffersIsBalance = false; el('trade-result').hidden = true; el('trade-result').dataset.assessmentState = 'not_evaluated'; persist(); paint(); if (focusId) root.querySelector('button[data-asset-id="' + CSS.escape(focusId) + '"]')?.focus(); }
  function previousSearch() {
    const panel = el('recommendation-previous'), out = el('recommendation-previous-offers');
    if (!panel || !out) return;
    const prior = flow === 'recommended' ? session.recommendedSearch : session.targetedSearch?.workflow === flow ? session.targetedSearch : null;
    out.replaceChildren(); panel.hidden = !prior;
    if (!prior) return;
    out.append(searchContext(prior.context));
    if (flow === 'recommended') out.append(node('p', `Earlier search: ${prior.position || 'all positions'} · ${prior.type || 'all'} opportunities. ${prior.count} offers in the saved result; up to eight offer contexts retained for review.`));
    if (targeted) out.append(node('p', `${prior.count} offers from the previous search.`));
    appliedProtections(out, prior.protections);
    for (const context of prior.offers || []) {
      if (context.identity?.binding !== workspace.workspace_context.binding) continue;
      const detail = node('details'); detail.append(node('summary', 'Earlier offer · not current'));
      showEvaluation(context.evaluation || {}, context.opportunity, restoreContext(context), detail);
      out.append(detail);
    }
  }
  function positionChanged(updateOrigin = true) {
    // The existing opportunity control remains editable during generation.
    // Retire its exact request before changing context so a late response cannot
    // replace the draft or be presented under the newly selected filter.
    cancelBalance(); revision++;
    // A search control does not edit or invalidate the independent Evaluate draft.
    excludedFamilies.clear(); searchExhausted = false; hasDiscovered = false; displayedFamilies = [];
    lastOffers = null; el('trade-result').hidden = true;
    if (updateOrigin) {
      el('recommendation-position-origin').textContent = 'Position filter selected here. Choose Generate to search; saved goals, valuation mode and your draft are unchanged.';
      session.teamNeedChoice = {fingerprint: JSON.parse(root.dataset.teamNeed || 'null')?.fingerprint || null, position: el('recommendation-position').value, manual: true};
    }
    previousSearch(); persist(); paint();
    searchStatus('Search filter changed. Earlier offers are separate; no new search has run.', 'ready');
  }
  function searchControlsChanged(text) {
    cancelBalance(); revision++; lastOffers = null; lastOffersIsBalance = false;
    hasDiscovered = false; displayedFamilies = []; excludedFamilies.clear(); searchExhausted = false;
    // Keep the recorded draft assessment, but retire its current-result slot.
    el('trade-evaluation-retained')?.remove();
    delete el('trade-result').dataset.assessment;
    el('trade-result').hidden = true;
    previousSearch(); paint(); persist();
    searchStatus(text || 'Search inputs changed. Choose Find offers to search again.', 'ready');
  }
  function chooseTarget(id) {
    if (flow === 'shop') session.requiredOutgoingAsset = id || null;
    else session.requiredIncomingAsset = id || null;
    if (flow === 'shop') session.requiredIncomingAsset = null;
    else session.requiredOutgoingAsset = null;
    session.originWorkflow = flow;
    session.shopScopeAsset = flow === 'shop' ? id : null;
    entryBlocked = false;
    searchControlsChanged('Target changed. Review the goal and choose Find offers.');
  }
  function toggle(which, id) {
    if (busy) return;
    const required = which === 'sent' ? session.requiredOutgoingAsset : session.requiredIncomingAsset;
    if (id === required && selected[which].includes(id))
      return message(targeted ? 'Use Search target to change the required asset.' : 'The required target stays fixed. Choose Build My Own to change the trade objective.', true);
    if (selected[which].includes(id)) selected[which] = selected[which].filter(x => x !== id);
    else if (!selected.sent.includes(id) && !selected.received.includes(id)) selected[which].push(id);
    if (targeted && !targetId() && which === (flow === 'shop' ? 'sent' : 'received') && selected[which].includes(id)) chooseTarget(id);
    changed();
  }
  function lockDetail(id) {
    const meanings = [];
    const kind = asset(id)?.kind || id.split(':')[0];
    if (session.protectedAssets.includes(id)) meanings.push(kind === 'pick' ? 'This exact pick cannot be added to your outgoing offer; other picks in the same round may still be used.' : kind === 'player' ? 'This player cannot be added to your outgoing offer.' : 'This exact asset cannot be added to your outgoing offer.');
    if (session.excludedAssets.includes(id)) meanings.push('Exclude this exact asset from alternatives.');
    if (id === session.requiredIncomingAsset) meanings.push('Keep this incoming Trade For target.');
    if (id === session.requiredOutgoingAsset) meanings.push('Keep this outgoing Shop anchor.');
    if (!meanings.length) return null;
    const detail = node('details', null, 'ds-badge-detail'); detail.dataset.badge = 'protection';
    detail.dataset.assetId = id;
    const title = session.protectedAssets.includes(id) ? 'Exact protected asset' : session.excludedAssets.includes(id) ? 'Excluded exact asset' : id === session.requiredOutgoingAsset ? 'Required outgoing Shop asset' : 'Required incoming Trade For target';
    detail.append(node('summary', '🔒 ' + title), node('p', assetName(id) + '. ' + meanings.join(' ')));
    return detail;
  }
  // Use only an admitted workspace portrait. Stored reviews supply identity
  // and prices, never arbitrary image URLs or a current replacement quote.
  function teamPortrait(franchise) {
    const badge = node('span', franchise?.team_name?.trim().substring(0, 1) || '–', 'tw-franchise-mark');
    badge.setAttribute('aria-hidden', 'true');
    if (/^https:\/\/sleepercdn\.com\/(uploads|avatars)\/(?:thumbs\/)?[A-Za-z0-9_.-]+$/.test(franchise?.avatar_url || '')) {
      const image = node('img');
      image.alt = ''; image.width = 32; image.height = 32;
      image.loading = 'lazy'; image.decoding = 'async';
      image.onerror = () => { image.hidden = true; };
      image.src = franchise.avatar_url;
      badge.append(image);
    }
    return badge;
  }
  function pickMeta(a) {
    const estimate = /^(early|mid|late)$/i.test(a.projected_range || '') ? a.projected_range.toLowerCase() + ' estimate' : null;
    const roundPrice = a.pick_market_evidence?.quote?.pick_type === 'generic_round' ? 'round price' : null;
    return ['Via ' + (team(a.original_roster_id)?.team_name || 'origin unverified'),
      a.exact_slot ? 'Slot ' + a.exact_slot : estimate || 'Slot unconfirmed', roundPrice].filter(Boolean).join(' · ');
  }
  function portrait(a) {
    const pick = a?.kind === 'pick';
    const box = node('span', null, pick ? 'tw-ticket' : 'club-photo player-portrait tw-face');
    box.setAttribute('aria-hidden', 'true');
    if (pick) {
      const origin = team(a.original_roster_id);
      return origin?.avatar_url ? teamPortrait(origin) : box;
    }
    box.append(node('span', null, 'player-headshot-fallback'));
    const id = String(a?.asset_id || '').replace(/^player:/, '');
    if (a?.kind === 'player' && /^[1-9]\d*$/.test(id) &&
        a.headshot_url === 'https://sleepercdn.com/content/nfl/players/' + id + '.jpg') {
      const image = node('img');
      image.alt = ''; image.width = 40; image.height = 40;
      image.loading = 'lazy'; image.decoding = 'async';
      image.onerror = () => { image.hidden = true; };
      image.src = a.headshot_url;
      box.append(image);
    }
    return box;
  }
  function searchKey(value) {
    return String(value || '').normalize('NFKD').toLowerCase().replace(/[^a-z0-9]/g, '');
  }
  function matchesAsset(a, query) {
    if (!query.trim()) return true;
    const key = searchKey(query);
    if (!key) return label(a).toLowerCase().includes(query.trim().toLowerCase());
    const parts = a.kind === 'pick'
      ? [label(a), a.asset_id, franchiseName(a.original_roster_id), (a.year || a.season) + ' round ' + a.round,
         (a.year || a.season) + ' ' + a.round + (['','st','nd','rd'][a.round] || 'th'), a.exact_slot]
      : [label(a), a.nfl_team, a.position, a.asset_id, a.rookie ? 'rookie' : ''];
    return parts.some(value => searchKey(value).includes(key)) ||
      query.trim().split(/\s+/).every(word => parts.some(value => searchKey(value).includes(searchKey(word))));
  }
  function roleBadge(a) {
    const status = a?.status || a?.player_facts?.status;
    return [a?.rookie ? 'Rookie' : '', status && !/^active$/i.test(status) ? status : ''].filter(Boolean).join(' · ');
  }
  function dossierLink(a, name) {
    const link = node('a', name, 'tw-player-link');
    link.href = '/players/' + encodeURIComponent(a.asset_id.replace(/^player:/, ''));
    return link;
  }
  function identity(a, insideAction = false) {
    const box = node(insideAction ? 'span' : 'div', null, 'tw-identity');
    box.append(portrait(a));
    const position = node('span', a.position, 'ds-position'); position.dataset.position = a.position;
    const round = Number(a.round), year = a.year || a.season;
    const title = a.kind === 'pick' && year && round
      ? year + ' ' + round + (['', 'st', 'nd', 'rd'][round] || 'th') : label(a);
    box.append(node('b', title));
    if (a.kind === 'player' && ['QB','RB','WR','TE'].includes(a.position)) box.append(position);
    const role = a.kind === 'pick' ? pickMeta(a) : [
      ['QB','RB','WR','TE'].includes(a.position) ? null : a.position, a.nfl_team,
      a.positional_rank ? 'Market rank ' + a.positional_rank : null].filter(Boolean).join(' · ');
    if (role) box.append(node('small', role));
    if (roleBadge(a)) box.append(node('small', roleBadge(a), 'tw-status'));
    const protection = lockDetail(a.asset_id);
    if (protection) {
      // Asset buttons keep the interactive disclosure beside, not inside, the action.
      if (insideAction) { const lock = node('span', '🔒', 'ds-lock'); lock.setAttribute('aria-hidden', 'true'); box.append(lock); }
      else box.append(protection);
    }
    return box;
  }
  // Display-only copies: workspace ownership and selected package order stay intact.
  function pickerGroup(a) { return a.kind === 'pick' ? 'Draft picks' : (a.position || 'Other positions'); }
  function pickerAssets(assets) {
    const primary = ['QB', 'RB', 'WR', 'TE'];
    const text = (a,b) => a < b ? -1 : a > b ? 1 : 0;
    const priced = a => typeof a.trade_value === 'number' && Number.isFinite(a.trade_value);
    return [...assets].sort((a,b) => {
      if ((a.kind === 'pick') !== (b.kind === 'pick')) return a.kind === 'pick' ? 1 : -1;
      if (a.kind === 'pick') return (Number(a.season) - Number(b.season)) || (Number(a.round) - Number(b.round)) || text(String(a.original_roster_id), String(b.original_roster_id)) || text(a.asset_id,b.asset_id);
      const ap = primary.indexOf(a.position), bp = primary.indexOf(b.position);
      const group = (ap < 0 ? primary.length : ap) - (bp < 0 ? primary.length : bp);
      return group || text(pickerGroup(a),pickerGroup(b)) || Number(priced(b)) - Number(priced(a)) || (priced(a) && priced(b) ? b.trade_value - a.trade_value : 0) || text(a.asset_id,b.asset_id);
    });
  }
  function pickerOptions(select, assets) {
    let group = null, previous = null;
    for (const a of pickerAssets(assets)) {
      const name = pickerGroup(a);
      if (name !== previous) { group = node('optgroup'); group.label = name; select.append(group); previous = name; }
      const option = node('option', label(a) + (a.kind === 'pick' ? ' · ' + a.season + ' Round ' + a.round + ' · Originally ' + franchiseName(a.original_roster_id) : '') + ' · Market ' + displayMarket(a.trade_value));
      option.value = a.asset_id; group.append(option);
    }
  }
  function assetRow(a, which, review = false) {
    const row = node('div', null, 'tw-asset'), button = node('button'); button.type = 'button'; button.append(identity(a, true));
    button.append(node('strong', playerPrice(a.asset_id, a)));
    button.dataset.assetId = a.asset_id; button.setAttribute('aria-label', (selected[which].includes(a.asset_id) ? 'Remove ' : 'Add ') + label(a) + (which === 'sent' ? ' — you send' : ' — you receive'));
    button.disabled = busy; button.setAttribute('aria-pressed', String(selected[which].includes(a.asset_id))); button.onclick = () => toggle(which, a.asset_id); row.append(button);
    let dossier = null;
    if (a.kind === 'player') { const link = node('a', 'Dossier'); link.href = '/players/' + encodeURIComponent(a.asset_id.replace(/^player:/, '')); link.setAttribute('aria-label', 'Open ' + label(a) + ' player dossier'); dossier = link; }
    const protection = lockDetail(a.asset_id); if (protection) row.append(protection);
    const hasEvidence = a.market_fact || a.kind === 'pick';
    if (hasEvidence) {
      const evidence = review ? marketEvidence(a) : node('details');
      if (!review) evidence.append(node('summary', 'Price'));
      evidence.querySelector('summary').textContent = review ? 'Selected asset Market evidence' : 'Price';
      evidence.style.minWidth = '0'; evidence.style.overflowWrap = 'anywhere';
      function detailsLinks() {
        if (!dossier) return;
        evidence.append(dossier);
        const league = workspace.workspace_context?.league_id;
        if (!league) return;
        const compare = node('a', 'Compare players');
        compare.href = dossier.pathname + '?' + new URLSearchParams({compare:'choose', comparison_league:league});
        evidence.append(compare);
      }
      if (review) detailsLinks();
      if (!review) evidence.addEventListener('toggle', () => {
        if (!evidence.open || evidence.dataset.prepared) return;
        const source = marketEvidence(a);
        for (const child of Array.from(source.children).slice(1)) evidence.append(child);
        detailsLinks();
        evidence.dataset.prepared = 'true';
      });
      row.append(evidence);
    } else if (dossier) row.append(dossier);
    if (a.trade_value == null) row.append(node('small', 'Market price unavailable', 'tw-price-warning'));
    else if (a.market_fact?.fallback) row.append(node('small', 'Retained price · check source details', 'tw-price-warning'));
    if (review) row.classList.add('tw-selected');
    return row;
  }
  function marketEvidence(a) {
    if (!a?.market_fact && a?.kind !== 'pick') return null;
    const details = node('details'); details.append(node('summary', 'Market evidence'));
    if (a.market_fact) {
      const f = a.market_fact;
      details.append(node('p', f.unavailability_reason || `${f.freshness} · ${f.evidence_coverage.join(', ')} · Evidence confidence ${f.confidence}/100`),
        node('small', `${f.fallback ? 'Last valid provider evidence · ' : ''}${f.source_updated_at ? 'Provider updated ' + window.dtosEasternTime(f.source_updated_at) : 'Provider update time unknown'}${f.retrieved_at ? ' · DTOS retrieved ' + window.dtosEasternTime(f.retrieved_at) : ''}`));
      details.dataset.marketGeneration = f.generation;
    } else {
      const original = team(a.original_roster_id)?.team_name;
      const owner = team(a.current_owner_id)?.team_name;
      const quote = a.pick_market_evidence?.quote;
      details.append(node('p', [label(a), original && 'Originally ' + original, owner && 'Held by ' + owner].filter(Boolean).join(' · ')),
        node('p', a.pick_tier_label || 'Draft position could not be verified.'),
        node('p', a.pick_price_label || (quote?.provider ? 'Price from ' + quote.provider : 'No compatible Market price for this pick.')));
      if (quote?.source_updated_at || quote?.retrieved_at) details.append(node('small',
        [quote.source_updated_at ? 'Provider updated ' + window.dtosEasternTime(quote.source_updated_at) : 'Provider update time unknown',
          quote.retrieved_at && 'DTOS retrieved ' + window.dtosEasternTime(quote.retrieved_at)].filter(Boolean).join(' · ')));
    }
    details.style.overflowWrap = 'anywhere'; details.style.minWidth = '0';
    return details;
  }
  function board(which) {
    const container = el('trade-' + which + '-board'), owner = team(which === 'sent' ? active : partner()), f = filters[which];
    container.replaceChildren(); container.setAttribute('aria-hidden', String(matchMedia('(max-width:760px)').matches && side !== which));
    const ownerHeader = node('div', null, 'tw-owner-header');
    ownerHeader.append(node('h3', owner?.team_name || 'Choose a trade partner'));
    container.append(ownerHeader);
    if (!owner) return;
    const teamLink = node('a', 'View team'); teamLink.href = '/teams/' + owner.roster_id; ownerHeader.append(teamLink);
    const search = node('input'); search.type = 'search'; search.enterKeyHint = 'search'; search.autocomplete = 'off'; search.value = f.q; search.placeholder = 'Search players or picks'; search.setAttribute('aria-label', which === 'sent' ? 'Search my assets' : 'Search their assets');
    const results = node('div', null, 'tw-asset-results'), chips = node('div', null, 'tw-filters');
    const positions = ['ALL', 'QB', 'RB', 'WR', 'TE', ...[...new Set(owner.assets.filter(a => a.kind !== 'pick' && !['QB','RB','WR','TE'].includes(a.position)).map(a => a.position || 'Other positions'))].sort(), 'PICKS'].filter(p => p === 'ALL' || owner.assets.some(a => (a.kind === 'pick' ? 'PICKS' : (a.position || 'Other positions')) === p));
    const ordered = pickerAssets(owner.assets);
    function renderRows() { results.replaceChildren(); const rows = ordered.filter(a => (f.pos === 'ALL' || (a.kind === 'pick' ? 'PICKS' : (a.position || 'Other positions')) === f.pos) && matchesAsset(a, f.q)); let previous = null; for (const a of rows) { const group = pickerGroup(a); if (group !== previous) { const heading = node('h4', group); heading.dataset.pickerGroup = group; results.append(heading); previous = group; } results.append(assetRow(a, which)); } if (!rows.length) results.append(node('p', owner.assets.length ? 'No matching assets. Clear search or choose All.' : 'No currently owned assets available.')); }
    search.oninput = () => { f.q = search.value; renderRows(); f.offset = results.scrollTop = 0; persist(); };
    search.onkeydown = event => {
      if (event.key === 'Enter') { event.preventDefault(); results.querySelector('button:not(:disabled)')?.focus(); }
    };
    for (const pos of positions) { const b = node('button', pos); b.type = 'button'; b.dataset.position = pos; b.setAttribute('aria-pressed', String(f.pos === pos)); b.onclick = () => { f.pos = pos; f.offset = 0; persist(); board(which); container.querySelector('[data-position="' + pos + '"]').focus(); }; chips.append(b); }
    results.setAttribute('role', 'region'); results.setAttribute('aria-label', owner.team_name + ' owned assets'); results.tabIndex = 0;
    let marketLink = null;
    if (marketEditor) { marketLink = node('a', 'Review Market totals & Evaluate', 'ds-action'); marketLink.href = '#trade-balance'; }
    container.append(search, chips, results); if (marketLink) container.append(marketLink); renderRows();
    if (f.offset) results.scrollTop = f.offset;
    // Persist on navigation, never serialize a draft for every scroll event.
    results.onscroll = () => { if (results.isConnected && results.clientHeight) f.offset = results.scrollTop; };
    results.addEventListener('click', event => { if (event.target.closest('a')) persist(); }, true);
  }
  function paint() {
    if (!workspace) return;
    clearStaleBalanceFeedback();
    if (searchFeedback && (searchFeedback.offerRevision !== revision || searchFeedback.requestGeneration !== runSequence)) {
      searchFeedback = null; el('recommendation-status').textContent = ''; el('trade-operation-announcement').textContent = ''; delete el('recommendation-status').dataset.state;
    }
    board('sent'); board('received');
    if (el('trade-clear-all')) el('trade-clear-all').disabled = !(
      selected.sent.length || selected.received.length || session.currentAssessment || session.previewProposal
      || session.protectedAssets.length || session.excludedAssets.length);
    for (const [id, rid] of [['tw-send-team', active], ['tw-receive-team', partner()]]) {
      const target = el(id), franchise = team(rid);
      if (target) target.replaceChildren(...(franchise ? [teamPortrait(franchise)] : []),
        node('span', franchise?.team_name || 'Choose partner'));
    }
    el('trade-clear-package').hidden = !session.requiredOutgoingAsset && !session.requiredIncomingAsset;
    root.querySelectorAll('[data-side]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.side === side)));
    const targetBox = el('trade-target'), cardTarget = targeted ? targetId() : session.requiredIncomingAsset || session.requiredOutgoingAsset, target = asset(cardTarget);
    targetBox.replaceChildren(); targetBox.hidden = !target || entryBlocked;
    if (target && !entryBlocked) {
      targetBox.append(node('h3', session.requiredOutgoingAsset ? 'Asset you are shopping' : 'Player or pick you want'), identity(target));
      const owner = targetOwner(cardTarget);
      const targetActions = node('div', null, 'tw-target-actions');
      const ownerLink = node('a', 'Current owner: ' + owner.team_name); ownerLink.href = '/teams/' + owner.roster_id; targetActions.append(ownerLink);
      if (target.kind === 'player') { const dossier = node('a', 'Open player dossier'); dossier.href = '/players/' + encodeURIComponent(target.asset_id.replace(/^player:/, '')); targetActions.append(dossier); }
      targetBox.append(targetActions);
    }
    for (const which of ['sent', 'received']) { const box = el('trade-' + which + '-chips'); box.replaceChildren(); for (const id of selected[which]) { const a = asset(id); if (a) box.append(assetRow(a, which, true)); else box.append(node('p', 'An asset is no longer available. Refresh this workspace.')); } }
    const count = selected.sent.length + selected.received.length;
    el('trade-tray').hidden = !count; el('trade-tray-text').textContent = `Trade proposal · ${count} ${count === 1 ? 'asset' : 'assets'} · Send ${selected.sent.length} / Receive ${selected.received.length}`;
    paintCalculator();
    const leagueLabel = workspace.league_name || 'Selected league';
    const contextPartner = flow === 'trade_for' ? targetOwner(cardTarget) : team(partner());
    el('trade-context').textContent = flow === 'shop' ? `Active league · ${leagueLabel} · Shop: ${team(session.shopSearchPartner)?.team_name || 'All eligible teams'}` : flow === 'recommended' ? `${team(active)?.team_name || 'Your franchise'} · Active league · ${leagueLabel}` : `${team(active)?.team_name || 'Your franchise'} → ${contextPartner?.team_name || 'Choose partner'} · Active league · ${leagueLabel}`;
    if (el('trade-include-picks')) el('trade-include-picks').disabled = false;
    el('trade-strategy').disabled = false;
    if (discoveryFlow) {
      el('trade-strategy-help').textContent = goalOrigin();
      el('trade-goal-reset').hidden = !goalOverridden();
    }
    const targetPicker = el('trade-search-target');
    if (targetPicker) {
      targetPicker.disabled = false;
      targetPicker.value = targetId() || '';
    }
    if (el('recommendation-filter')) el('recommendation-filter').disabled = false;
    if (el('recommendation-position')) el('recommendation-position').disabled = busy;
    if (el('recommendation-position-clear')) el('recommendation-position-clear').disabled = busy;
    paintSearchProtections();
    const sourceIdentity = el('trade-source-context-identity');
    if (sourceIdentity) sourceIdentity.textContent = `Active league: ${leagueLabel}`;
    for (const id of ['shop-preference','shop-protected']) if (el(id)) el(id).disabled = busy;
    if (el('shop-position')) el('shop-position').disabled = busy || el('shop-preference').value !== 'position_need';
    el('trade-run').disabled = busy || !selected.sent.length || !selected.received.length;
    root.querySelectorAll('[data-reevaluate]').forEach(button => { button.disabled = el('trade-run').disabled; });
    root.querySelectorAll('[data-better-offer-action]').forEach(button => { button.disabled = busy; });
    el('trade-find').disabled = busy || entryBlocked || Boolean(workspace?.discovery_restriction || el('trade-window-closed'));
    el('trade-find').setAttribute('aria-busy', String(busy && activeRequest !== null));
    el('trade-cancel').hidden = !busy;
    el('trade-apply-adjust').disabled = busy;
    for (const id of ['trade-alternatives', 'calculator-lock', 'trade-release-lock']) if (el(id)) el(id).disabled = busy;
    {
      el('trade-balance-offer').textContent = balanceRequest ? 'Finding balancing options…' : 'Even out the price · preview options';
      el('trade-balance-offer').setAttribute('aria-busy', String(Boolean(balanceRequest)));
    }
    el('trade-build-own').disabled = busy && !balanceRequest;
    el('trade-start-new').disabled = !workspace;
    el('trade-build-own').hidden = flow === 'create' && !session.requiredOutgoingAsset && !session.requiredIncomingAsset;
    if (el('recommendation-refresh')) { el('recommendation-refresh').disabled = busy || searchExhausted; el('recommendation-refresh').hidden = !hasDiscovered; }
    // Keep the calculator live status outside a busy ancestor so assistive
    // technology announces processing immediately. Balance owns aria-busy.
    // Preserve the workspace busy contract. The separate live announcement
    // mirrors visible progress outside this busy region for immediate feedback.
    root.setAttribute('aria-busy', String(busy && !marketEditor));
    el('trade-board').setAttribute('aria-busy', String(busy));
  }
  function gaugePosition(difference, totals) {
    const larger = totals.map(n => n < 0n ? -n : n).reduce((a, b) => a > b ? a : b);
    const magnitude = difference < 0n ? -difference : difference;
    // Display only: inclusive ±5% of the larger package, in unrounded units.
    const even = magnitude * 20n <= larger;
    const ratio = larger ? Number(magnitude * 10000n / larger) / 10000 : 0;
    // The track's blue edges are 38% and 62%. Keep the marker center
    // inside the corresponding color even at an exact boundary.
    const offset = even ? 220 * ratio : 13 + Math.min(32, (ratio - 0.05) * 32);
    return {
      state: even ? 'even' : difference < 0n ? 'give' : 'receive',
      offset: (difference < 0n ? -1 : 1) * offset,
    };
  }
  function exactGaugeDifference(difference, scale) {
    const sign = difference < 0n ? '−' : difference > 0n ? '+' : '';
    let digits = String(difference < 0n ? -difference : difference);
    if (!difference) return '0';
    if (scale <= 0) return sign + digits + '0'.repeat(-scale);
    digits = digits.padStart(scale + 1, '0');
    const fraction = digits.slice(-scale).replace(/0+$/, '');
    return sign + digits.slice(0, -scale) + (fraction ? '.' + fraction : '');
  }
  function valuationGauge({mode, sent, received, comparison, missing, retained = false}) {
    const panel = node('section', null, 'tw-valuation-gauge');
    const unit = mode.startsWith('Custom') ? 'Custom points' : 'Market points';
    panel.append(node('h3', (mode === 'Neutral Market' ? 'Market comparison · ' : 'Value comparison · ') + mode));
    if (retained) panel.append(node('p', 'Recorded values · NOT REVALIDATED', 'tw-drawback'));
    const cards = node('dl', null, 'tw-gauge-totals');
    for (const [name, value] of [['You send', sent], ['You receive', received]]) {
      const item = node('div'); item.append(node('dt', name + ':'), node('dd', value)); cards.append(item);
    }
    panel.append(cards);
    if (!comparison) {
      panel.dataset.balance = 'incomplete';
      panel.append(node('p', missing || 'A complete value comparison needs a compatible value for every asset.'));
      return panel;
    }
    const {difference, totals, scale} = comparison;
    const {state, offset} = gaugePosition(difference, totals);
    panel.dataset.balance = state;
    const verdict = state === 'even' ? (difference === 0n ? 'Even · equal individual-price totals' : 'Even · individual-price totals within 5%')
      : state === 'give' ? 'You give more value than you receive' : 'You receive more value than you give';
    panel.append(node('p', exactGaugeDifference(difference, scale) + ' ' + unit, 'tw-gauge-difference'),
      node('p', verdict, 'tw-market-verdict'));
    const track = node('div', null, 'tw-market-bar tw-gauge-track');
    track.setAttribute('role', 'img');
    track.setAttribute('aria-label', verdict + '. Not an acceptance probability.');
    const pointer = node('span', null, 'tw-gauge-pointer');
    pointer.style.left = (50 + offset) + '%';
    track.append(pointer);
    const labels = node('div', null, 'tw-gauge-labels');
    for (const label of ['You give more', 'Even range', 'You receive more']) labels.append(node('span', label));
    panel.append(track, labels);
    panel.append(node('small', 'Raw prices only · fit and roster costs are assessed separately.', 'tw-scale-note'));
    return panel;
  }
  function missingPricesLink() {
    const link = node('a', 'See missing prices', 'btn');
    link.href = '/account/my-dtos#personal-compatibility';
    link.style.display = 'inline-flex';
    link.style.alignItems = 'center';
    link.style.marginBlockStart = '0.75rem';
    link.style.minHeight = '44px';
    return link;
  }
  function assessedGauge(e, retained) {
    const personal = e.personalization?.mode === 'custom';
    const value = personal ? e.personal_value_evidence : e.market_evidence;
    const mode = personal ? 'Custom DTOS · ' + valuationSummary(e).split(':', 1)[0].split(' · ').at(-1) : 'Neutral Market';
    const amount = key => {
      const row = value?.[key];
      return typeof row?.total === 'number' && Number.isFinite(row.total) ? displayMarket(row.total)
        : typeof row?.known_subtotal === 'number' && Number.isFinite(row.known_subtotal) ? 'Priced subtotal ' + displayMarket(row.known_subtotal) : 'No price total';
    };
    const sent = value?.sent?.total, received = value?.received?.total;
    const valid = value?.availability === 'full' && [sent, received].every(v => typeof v === 'number' && Number.isFinite(v));
    const parts = valid ? [sent, received].map(marketParts) : [];
    const scale = valid ? Math.max(...parts.map(p => p.scale)) : 0;
    const totals = parts.map(p => p.integer * 10n ** BigInt(scale - p.scale));
    const gauge = valuationGauge({mode, sent: amount('sent'), received: amount('received'),
      comparison: valid ? {difference: totals[1] - totals[0], totals, scale} : null, retained});
    if (personal && !valid && !retained && workspace.personalization?.compatibility_issues?.length) {
      gauge.append(missingPricesLink());
    }
    return gauge;
  }
  function appendNegotiation(target, e, d, recorded = false, compact = false) {
    const guide = window.DTOSOfferComparison.negotiation(e, d, !recorded && Boolean(workspace?.closed_trade_window));
    if (!guide) return;
    const body = node('div', null, 'tw-terms');
    const line = (label, text) => {
      const p = node('p');
      p.append(node('strong', label + ' '), document.createTextNode(customerText(text)));
      body.append(p);
    };
    if (recorded) line('Saved terms', 'Based on that evaluation only. Check current ownership and prices before negotiating.');
    line('When to stop', guide.stop);
    if (!recorded && !compact && e.generated_trade_eligible === false
        && e.legality?.execution_status === 'NO IDENTIFIED OWNERSHIP OR CAPACITY BLOCKER'
        && e.dimensions?.counterparty_plausibility?.assessment === 'LOW')
      line('Before offering', 'Do not send these terms. Test a different return for the other team and check both lineups again.');
    const price = e.market_evidence;
    if (guide.complete) {
      const gap = price.received.total - price.sent.total;
      line('Neutral Market', 'You receive ' + displayMarket(price.received.total) + ' and give up ' + displayMarket(price.sent.total)
        + ' (' + (gap > 0 ? '+' : '') + displayMarket(gap) + '). Their team gets the reverse.'
        + (e.personalization?.mode === 'custom' ? ' Your Custom prices apply only to your side.' : ''));
    }
    const fit = e.dimensions?.strategic_fit;
    const partner = e.package_adjustment?.partner;
    const benefit = d.package_fairness?.partner_incentive;
    if (benefit) line('Their incentive', benefit);
    else if (fit?.partner?.future_capital?.assessment?.meaningful_gain)
      line('Their incentive', 'They gain draft value. Picks cannot replace points in this week’s lineup.');
    if (partner?.blocks_recommendation && partner.explanation) line('Their risk', partner.explanation);
    else if (d.partner_cost) line('Their cost', d.partner_cost);
    if (d.main_cost) line('Your cost', d.main_cost);
    for (const [side, title] of [['active', 'Your roster'], ['partner', 'Their roster']]) {
      const row = fit?.[side], check = e.package_adjustment?.[side];
      const facts = [], cap = row?.roster_capacity, picks = row?.future_capital?.assessment;
      if ([cap?.post_active_players, cap?.configured_active_slots].every(Number.isFinite))
        facts.push(cap.post_active_players + ' players for ' + cap.configured_active_slots + ' active spots after the trade');
      if ([cap?.pre_active_players, cap?.post_active_players].every(Number.isFinite)) {
        const change = cap.pre_active_players - cap.post_active_players;
        if (change) facts.push(Math.abs(change) + (Math.abs(change) === 1 ? ' active spot ' : ' active spots ')
          + (change > 0 ? 'freed' : 'used'));
      }
      if (check?.spots_to_resolve > 0) facts.push('extra spots needed: ' + check.spots_to_resolve);
      if (picks?.availability === 'supported' && Number.isFinite(picks.net_market_value) && (picks.received_market_value || picks.sent_market_value))
        facts.push('draft value ' + (picks.net_market_value > 0 ? '+' : '') + displayMarket(picks.net_market_value));
      const survey = e.dimensions?.roster_diagnostics?.sides?.[side];
      const period = (side === 'active' ? d.lineup_comparisons : d.partner_lineup_comparisons)?.current_week;
      const week = e.provenance?.inputs?.projection_evidence?.week;
      if (survey?.coverage === 'supported current week' && survey.availability_matches_canonical === true
          && Number.isInteger(week) && period?.weeks?.length === 1 && period.weeks[0] === week
          && ['supported', 'provisional'].includes(period.state) && !survey.unknown_incoming_ids?.length
          && !check?.spots_to_resolve) {
        // Use only names from this assessment, including when a saved offer is reopened.
        const names = new Map([...(survey.pre_eligibility || []), ...(survey.post_eligibility || [])]
          .filter(player => player?.name && player.player_id).map(player => [player.player_id, player.name]));
        for (const [position, group] of Object.entries(survey.positions || {})) {
          const prior = group.pre?.starting_ids, next = group.post_starters;
          if (Array.isArray(prior) && Array.isArray(next)) {
            const out = prior.filter(id => !next.includes(id)), into = next.filter(id => !prior.includes(id));
            if (out.length === 1 && into.length === 1 && names.has(out[0]) && names.has(into[0]))
              facts.push('projected ' + position + ' starter: ' + names.get(out[0]) + ' → ' + names.get(into[0]));
          }
          const before = group.pre?.disjoint_reserve_ids, after = group.post_disjoint_reserves;
          if (Array.isArray(before) && Array.isArray(after) && before.length !== after.length)
            facts.push(position + ' backups ' + before.length + ' → ' + after.length);
        }
      }
      if (facts.length) line(title, facts.join(' · '));
    }
    if (partner?.best_ball) line('Best Ball', 'Keep enough scoring options for automatic substitutions during byes and injuries.');
    if (partner?.extra_qb_slot) line('Quarterback depth', 'A second quarterback can start here. Check who fills that spot after the trade.');
    body.append(node('small', guide.coverage + (partner?.counterparty_direction_unconfirmed && !partner.blocks_recommendation ? ' Their team’s goal is unconfirmed.' : '')));
    target.append(disclosure((compact ? '' : 'Negotiation · ') + guide.position, body, 'tw-negotiation'));
  }
  function appendTradeDecision(summary, e, decision, {retained = false, compact = false} = {}) {
    summary.classList.add('tw-decision-first');
    summary.setAttribute('aria-label', 'Trade decision at a glance');
    const custom = e.personalization?.mode === 'custom';
    const value = custom ? e.personal_value_evidence : e.market_evidence;
    const sent = value?.sent?.total, received = value?.received?.total;
    const complete = value?.availability === 'full' && [sent, received].every(Number.isFinite);
    const direction = !complete ? 'Some individual prices are missing.'
      : received > sent ? 'The assets you receive add up to more.'
      : received < sent ? 'The assets you send add up to more.' : 'Individual prices add up to the same total.';
    const caption = compact ? valuationSummary(e) : (custom ? 'Custom DTOS' : 'Neutral Market');
    const result = compact && complete
      ? received > sent ? 'Higher total for you.' : received < sent ? 'Higher total for their team.' : 'Equal price totals.'
      : direction;
    const goal = decision.strategy?.resolved;
    const verdict = node('p');
    const terms = e.offer_comparison?.version === 'offer_terms_v1' && decision.final_decision?.qualified
      && !decision.franchise_decision ? e.offer_comparison : null;
    const grade = verdictLabel(finalVerdict(e));
    const headline = terms?.title ? (compact ? terms.title : terms.title + ' · ' + grade) : grade;
    verdict.append(node('strong', headline, 'tw-offer-verdict'));
    verdict.append(document.createTextNode(goal ? ' · ' + (goalLabels[goal] || customerText(goal)) : ' · Goal fit not established'));
    if (retained) verdict.append(document.createTextNode(' · Saved decision'));
    summary.append(verdict);
    if (terms?.reason) summary.append(node('p', terms.reason, 'tw-offer-comparison'));
    if (decision.package_fairness?.summary && (!compact || decision.package_fairness.status === 'limited')) {
      const fairness = node('p', customerText(decision.package_fairness.summary), 'tw-package-fairness');
      fairness.dataset.state = decision.package_fairness.status;
      summary.append(fairness);
    }
    summary.append(node('p', caption + ' · ' + result, compact ? 'tw-offer-market' : ''));
    // Keep the deadline, pending opponent and earlier-scenario disclosure
    // attached to the deltas when the review moves them above the package.
    const projection = compact ? summary : node('div', null, 'tw-projection-context');
    appendCurrentLineupSummary(projection, decision, e.provenance?.inputs?.projection_evidence?.week);
    if (!compact) summary.append(projection);
    appendNegotiation(summary, e, decision, retained, compact);
  }
  function priceRow(id, recorded, label, mode, retained) {
    const line = node('li', null, 'tw-price-line');
    const item = asset(id);
    const name = node('span', null, 'tw-asset-label');
    // Labels and pick details always come from the reviewed package.
    const canVisit = item?.kind === 'player' && (!retained || recorded?.kind === 'player');
    name.append(canVisit ? dossierLink(item, label) : document.createTextNode(label));
    const portraitAsset = recorded?.kind === 'pick' ? recorded : canVisit ? item : null;
    const prices = recorded ? window.DTOSOfferComparison.recordedPriceLines(recorded, mode, displayMarket) : [];
    const price = mode === 'custom' && !Object.hasOwn(recorded || {}, 'personal_value')
      ? 'Personal price missing' : prices[0] || 'Price unavailable';
    line.append(portrait(portraitAsset), name, node('strong', price));
    return line;
  }
  function lineupMoves(e, decision, presentation, retained) {
    const body = node('div', null, 'tw-transitions');
    const facts = [...(presentation?.send || []), ...(presentation?.receive || [])];
    for (const [side, title] of [['active','Your lineup'],['partner','Their lineup']]) {
      const effect = e.lineup_impact?.[side];
      const week = (side === 'active' ? decision.lineup_comparisons : decision.partner_lineup_comparisons)?.current_week;
      if (!['supported','provisional'].includes(week?.state) || week.weeks?.length !== 1 ||
          decision.lineup_rationale_verified?.[side] === false || !effect?.pre?.available || !effect.post?.available ||
          !Number.isFinite(week.delta) || displayPoints(week.delta) !== displayPoints(effect.delta) ||
          decision.lineup_timing?.sides?.[side]?.earlier_context_delta != null) continue;
      const before = effect.pre.entries, after = effect.post.entries;
      if (![before, after].every(rows => Array.isArray(rows) && rows.length && rows.every(r => r?.asset_id && r.slot))) continue;
      const section = node('section');
      section.append(node('h4', title + ' · Week ' + week.weeks[0] + (week.state === 'provisional' ? ' · provisional' : '')));
      const show = (row, action) => {
        const record = facts.find(item => item.asset_id === row.asset_id);
        const current = retained ? null : asset(row.asset_id);
        const name = record?.label || (current ? label(current) : row.label || 'Name not recorded');
        const line = node('div', null, 'tw-move');
        line.append(portrait(current), node('b', name), node('span', action.replaceAll('SUPER_FLEX', 'Superflex')));
        section.append(line);
      };
      for (const row of before) {
        const next = after.find(item => item.asset_id === row.asset_id);
        if (!next) show(row, 'Leaves · ' + row.slot);
        else if (row.slot !== next.slot) show(row, row.slot + ' → ' + next.slot);
      }
      for (const row of after) if (!before.some(item => item.asset_id === row.asset_id)) show(row, 'Enters · ' + row.slot);
      if (section.childElementCount === 1) section.append(node('p', 'Same projected starters and slots.'));
      body.append(section);
    }
    return body.childElementCount ? disclosure('Who changes starters?', body, 'tw-move-detail') : null;
  }
  function evaluationOverview(e, proposal, presentation, retained, betterOffer = null, walkAway = null) {
    const header = node('section', null, 'tw-evaluation-overview');
    const decision = decisionPresentation(e);
    const summary = node('section');
    appendTradeDecision(summary, e, decision, {retained});
    header.append(summary);
    const change = decision.verdict_change;
    const incentive = decision.package_fairness?.partner_incentive;
    const partnerPackage = e.package_adjustment?.partner;
    if (change) {
      const group = node('div', null, 'tw-verdict-change');
      header.append(group);
      group.append(summary);
      const panel = node('section', null, 'tw-trade-essentials');
      if (partnerPackage?.blocks_recommendation && partnerPackage.explanation) {
        panel.append(node('p', 'Why they may say no: ' + customerText(partnerPackage.explanation), 'tw-drawback'));
      }
      panel.append(node('h4', 'What would change this?'));
      if (change.issue) panel.append(node('p', customerText(change.issue)));
      panel.append(node('p', customerText(change.change)));
      if (incentive) panel.append(node('p', 'Why they might consider it: ' + customerText(incentive)));
      if (change.detail) panel.append(disclosure('Why this matters', node('p', customerText(change.detail))));
      if (betterOffer) panel.append(betterOffer);
      group.append(panel);
    }
    const packages = node('div', null, 'tw-review-packages');
    const individualPrices = node('div');
    for (const [title, ids, facts] of [['You send', proposal.assets_sent, presentation?.send],
                                      ['You receive', proposal.assets_received, presentation?.receive]]) {
      const box = node('section', null, 'tw-offer-package'); box.append(node('h4', title));
      const list = node('ul'), pricesByAsset = node('ul');
      for (const id of ids || []) {
        const label = packageText([id], facts, retained);
        const recorded = facts?.find(row => row.asset_id === id);
        list.append(priceRow(id, recorded, label, e.personalization?.mode, retained));
        if (recorded) {
          const prices = window.DTOSOfferComparison.recordedPriceLines(recorded, e.personalization?.mode, displayMarket);
          if (prices.length) pricesByAsset.append(node('li', label + ' · ' + prices.join(' · ')));
        }
      }
      box.append(list); packages.append(box);
      if (pricesByAsset.childElementCount) individualPrices.append(node('h4', title), pricesByAsset);
    }
    const gauge = assessedGauge(e, retained);
    const effects = summary.querySelector('.tw-projection-context');
    // Keep the two deltas and decision-changing cost together, ahead of
    // long packages. Price checks follow the raw totals in reading order.
    const obstacle = header.querySelector('.tw-verdict-change > .tw-trade-essentials > .tw-drawback');
    summary.firstElementChild.after(effects);
    if (obstacle) effects.after(obstacle);
    const moves = lineupMoves(e, decision, presentation, retained);
    const fairness = summary.querySelector('.tw-package-fairness');
    if (fairness) (obstacle || effects).after(fairness);
    (fairness || obstacle || effects).after(packages);
    // Routine explanations and negotiation stay accessible beneath price.
    const followUp = node('div', null, 'tw-review-next');
    while (packages.nextSibling) followUp.append(packages.nextSibling);
    header.append(followUp);
    if (moves) packages.after(moves);
    const comparison = node('div', null, 'tw-assessed-price');
    comparison.append(gauge);
    summary.append(comparison);
    const adjustment = e.package_adjustment;
    if (adjustment?.active?.explanation || adjustment?.partner?.explanation) {
      const panel = node('section', null, 'tw-trade-essentials');
      panel.append(node('h4', 'Package adjustment'));
      if (!retained && e.market_evidence?.package_adjustments === false) {
        panel.append(node('p', 'These checks affect the recommendation. Market totals stay the same.'));
      }
      const details = node('div');
      for (const [side, label] of [['active', 'Your team'], ['partner', 'Their team']])
        if (adjustment[side]?.explanation) details.append(node('p', label + ': ' + customerText(adjustment[side].explanation)));
      if (!change && adjustment.partner?.counterparty_direction_unconfirmed)
        panel.append(node('p', 'It’s unclear how this helps the other team.', 'tw-drawback'));
      details.append(node('p', 'DTOS checks the best players exchanged, both teams’ starters and backups, picks and open roster spots. Those checks affect recommendations. The gauge adds up individual prices.'));
      panel.append(disclosure('See the package checks for both teams', details));
      comparison.append(panel);
    }
    if (individualPrices.childElementCount) {
      const prices = disclosure('Individual asset prices', individualPrices, 'tw-asset-prices');
      const id = e.provenance?.evaluation_id;
      if (typeof id === 'string' && id.length <= 256) {
        prices.open = openPriceEvaluation === id;
        prices.addEventListener('toggle', () => {
          if (!prices.isConnected || (!prices.open && openPriceEvaluation !== id)) return;
          openPriceEvaluation = prices.open ? id : null;
          persist();
        });
      }
      header.append(prices);
    } else if (retained && (proposal.assets_sent?.length || proposal.assets_received?.length)) {
      header.append(node('p', 'This saved evaluation did not keep individual prices. The recorded totals are shown above.'));
    }
    const benefit = decision.decisive_reason || e.why_you_would_do_it;
    const cost = decision.main_cost || e.major_drawback;
    const concern = decision.partner_cost;
    const summaryIncentive = change ? null : incentive;
    if (benefit || cost || concern || summaryIncentive) {
      const summary = node('section', null, 'tw-trade-essentials');
      for (const [label, copy] of [['Main reason', benefit], ['Main cost', cost], ['Why they might consider it', summaryIncentive], ['Partner concern', concern]]) {
        if (copy) summary.append(node('p', label + ': ' + customerText(copy)));
      }
      header.append(change ? disclosure('Full trade reasoning', summary) : summary);
    }
    window.DTOSOfferComparison.depthView(header, e.decision_depth, node, retained);
    if (betterOffer && !change) header.append(betterOffer);
    if (walkAway) header.append(walkAway);
    const table = node('table', null, 'tw-projected-table');
    const caption = node('caption', retained ? 'Projected points at the recorded assessment' : 'Compared with keeping each current roster');
    const heads = node('thead'), heading = node('tr');
    for (const title of ['Period', 'Your team', 'Their team']) { const th = node('th', title); th.scope = 'col'; heading.append(th); }
    heads.append(heading);
    const body = node('tbody'), remaining = decision.remaining_lineup_points;
    const week = remaining ? remaining.selected_week : decision.lineup_comparisons?.current_week?.weeks?.[0];
    if ([decision.lineup_comparisons, decision.partner_lineup_comparisons].some(side => side?.current_week?.state === 'provisional')) {
      header.append(node('p', 'Some game or player availability details still need confirmation for this week’s estimate.', 'tw-risk-summary'));
    }
    const numeric = value => typeof value === 'number' && Number.isFinite(value);
    const signed = value => (value > 0 ? '+' : '') + displayPoints(value);
    for (const [name, future] of [[week ? 'Week ' + week : 'First week assessed', false], ['Rest of season', true]]) {
      const row = node('tr'), title = node('th', name); title.scope = 'row'; row.append(title);
      for (const side of ['active', 'partner']) {
        const cell = node('td');
        const summary = remaining?.sides?.[side];
        if (!future) {
          const record = (side === 'active' ? decision.lineup_comparisons : decision.partner_lineup_comparisons)?.current_week;
          const teamWeek = summary?.selected_week ?? week;
          const verified = record?.weeks?.length === 1 && record.weeks[0] === teamWeek &&
            ['supported', 'provisional'].includes(record.state) && numeric(record.delta);
          const reason = summary?.selected_reason || (record?.state === 'incompatible' ? 'incompatible' : null);
          if (teamWeek && teamWeek !== week) cell.append(node('small', 'Week ' + teamWeek));
          cell.append(verified ? node('b', signed(record.delta)) : node('span', teamWeek
            ? lineupReason(reason) || 'No verified before-and-after comparison for this week.'
            : 'This assessment doesn’t identify the selected week.'));
          if (verified && record.state === 'provisional') cell.append(node('small', 'Provisional'));
        } else {
          const record = summary;
          const complete = record?.calendar_complete && record.weeks.length === record.compared.length;
          const known = record?.compared?.length && numeric(record.subtotal);
          const reason = complete && !record.weeks.length ? 'No later weeks'
            : !record?.calendar_complete && !record?.weeks?.length ? 'Later league weeks couldn’t be verified.'
            : lineupReason(record?.future_reason) || 'No verified before-and-after comparison for the later weeks.';
          cell.append(known ? node('b', signed(record.subtotal) + (complete ? '' : ' · partial total')) : node('span', reason));
          if (known) cell.append(node('small', (complete ? 'Weeks ' : 'Partial · weeks ') + record.compared.join(', ') + (record.provisional ? ' · provisional' : '')));
          if (record && !complete) {
            const missing = record.weeks.filter(w => !record.compared.includes(w));
            if (missing.length) cell.append(node('small', 'Missing weeks ' + missing.join(', ')));
            if (known && missing.length && lineupReason(record.future_reason)) {
              cell.append(node('small', lineupReason(record.future_reason)));
            }
            if (!record.calendar_complete) cell.append(node('small', 'Calendar coverage incomplete'));
          }
        }
        row.append(cell);
      }
      body.append(row);
    }
    table.append(caption, heads, body);
    const detail = node('div'); detail.append(table, node('small', 'Sleeper projections for separately optimized legal lineups before and after. Rest of season includes only applicable weeks after the selected week. Partial totals use the listed weeks.'));
    header.append(disclosure('Projected lineup points', detail, 'tw-projected-points'));
    return header;
  }
  function playerPrice(id, a) {
    const neutral = a?.trade_value == null ? 'Market price missing · excluded from priced totals' : 'Market ' + displayMarket(a.trade_value);
    if (valuationMode !== 'custom') return neutral;
    if (personalRevisionStale) return 'Reload Custom prices · ' + neutral;
    const personal = workspace.personalization?.values?.[id];
    return (Number.isFinite(personal) ? 'Custom ' + displayMarket(personal) : 'No matching Custom price') + ' · ' + neutral;
  }
  // Explain the live Neutral sums only. Saved offers keep their own evidence.
  function marketBreakdown(rows, totals, units, scale) {
    const leaders = rows.map(row => row.reduce((best, a) => units(a) > units(best) ? a : best));
    const prices = leaders.map(units);
    const side = prices[1] > prices[0] ? 1 : 0;
    const gap = prices[side] - prices[1 - side];
    const amount = n => exactGaugeDifference(n, scale).replace(/^\+/, '');
    const body = node('div');
    for (const [i, top] of leaders.entries()) {
      const others = totals[i] - prices[i];
      const extra = rows[i].length > 1 ? ' + ' + amount(others) + ' from the rest' : '';
      body.append(node('p', (i ? 'You receive ' : 'You send ') + label(top) + ' (' + amount(prices[i]) + ')' + extra + '.'));
    }
    if (gap) body.append(node('p', 'The top prices differ by ' + amount(gap) + ' Market points. The gauge counts every piece at its full price.'));
    body.append(node('p', 'Evaluate to check what each team can replace. Even totals alone can still leave a team short of a starter.'));
    const title = !gap ? 'Both sides have the same top price' :
      side ? 'You get the highest-priced asset' : 'They get the highest-priced asset';
    return disclosure(title, body, 'tw-market-context');
  }
  function paintCalculator() {
    // Exact decimal arithmetic over the prepared canonical numbers, never
    // provider normalization, a fairness probability or strategic repricing.
    const rows = ['sent', 'received'].map(which => selected[which].map(asset));
    const empty = rows.every(side => !side.length);
    root.classList.toggle('tw-empty-proposal', empty);
    const actions = el('trade-draft-actions');
    if (actions) {
      const board = el('trade-board'), calculator = root.querySelector('.tw-calculator');
      if (empty && board.nextElementSibling !== actions) board.after(actions);
      if (!empty && actions.parentElement !== calculator) el('trade-draft-decision').after(actions);
    }
    const parts = a => marketParts(a.trade_value);
    const known = rows.flat().filter(a => a && typeof a.trade_value === 'number' && Number.isFinite(a.trade_value));
    const scale = Math.max(0, ...known.map(a => parts(a).scale));
    const units = a => { const p = parts(a); return p.integer * 10n ** BigInt(scale - p.scale); };
    const totals = rows.map(r => r.reduce((sum, a) => sum + (known.includes(a) ? units(a) : 0n), 0n));
    const shown = n => displayMarketUnits(n, scale);
    const complete = rows.every(r => r.length && r.every(a => known.includes(a)));
    const ownershipInvalid = ['sent', 'received'].some(which => selected[which].some(id => !team(which === 'sent' ? active : partner())?.assets.some(a => a.asset_id === id)));
    const box = el('trade-balance'); box.replaceChildren();
    const both = rows.every(r => r.length);
    const amounts = rows.map((r, i) => r.length && r.every(a => known.includes(a)) ? shown(totals[i])
      : r.some(a => known.includes(a)) ? 'Partial · known subtotal ' + shown(totals[i]) : 'Unavailable');
    const difference = totals[1] - totals[0];
    const even = complete && gaugePosition(difference, totals).state === 'even';
    const verdict = node('h4', !complete ? rows.every(r => r.length) ? 'Cannot determine reliably · pricing evidence missing' : 'Choose assets on both sides' : even ? (difference === 0n ? 'Approximately balanced · equal Market totals' : 'Approximately balanced · within the display range') : `Side ${difference > 0n ? 'A' : 'B'} favored · ${difference > 0n ? 'you receive more' : 'your counterparty receives more'} Market value`);
    if (complete && !even) verdict.append(node('span', ' · ' + (team(difference > 0n ? active : partner())?.team_name || 'Manager unavailable')));
    verdict.id = 'calculator-verdict'; box.append(verdict);
    const marketGap = complete ? node('p', 'Value gap: ' + shown(difference < 0n ? -difference : difference) + ' Market points.') : null;
    if (marketGap) box.append(marketGap);
    const abs = value => value < 0n ? -value : value;
    const gauge = (mode, values, totals, scale, known) => valuationGauge({mode, sent: values[0], received: values[1],
      comparison: known && !ownershipInvalid ? {difference: totals[1] - totals[0], totals, scale} : null,
      missing: ownershipInvalid ? 'Confirm current ownership for both packages.' : undefined});
    const neutralGauge = gauge('Neutral Market', amounts, totals, scale, complete);
    if (complete && !ownershipInvalid && rows.some(row => row.length > 1)) {
      neutralGauge.append(marketBreakdown(rows, totals, units, scale));
    }
    if (both) box.prepend(neutralGauge);
    if (ownershipInvalid) box.append(node('p', 'Ownership invalid or unavailable: this retained hypothetical offer is not executable. Remove moved assets or select their current owner before balancing.', 'tw-error'));
    const pending = el('trade-draft-decision');
    if (pending) {
      pending.hidden = !both || busy || Boolean(session.currentAssessment) || el('trade-result').dataset.assessmentState === 'failed';
      const goal = el('trade-strategy').value;
      pending.textContent = 'Evaluate to see the first week this offer could affect and ' + (goal ? (goalLabels[goal] || goal) + ' fit.' : 'goal fit.');
    }
    const oneSide = !both && rows.some(r => r.length);
    const side = rows[0].length ? 0 : 1;
    const subtotal = amounts[side] === 'Unavailable' ? 'Market price missing' : 'Market ' + amounts[side];
    let oneSidePrice = subtotal;
    let selectedValueComplete = complete, selectedValueDifference = difference;
    let draftAmounts = amounts;
    if (valuationMode === 'custom') {
      const values = workspace.personalization?.values || {};
      const personalRows = ['sent', 'received'].map(which => selected[which].map(id => values[id]));
      const knownPersonal = value => typeof value === 'number' && Number.isFinite(value) && value >= 0;
      const personalScale = Math.max(0, ...personalRows.flat().filter(knownPersonal).map(value => marketParts(value).scale));
      const personalUnits = value => { const p = marketParts(value); return p.integer * 10n ** BigInt(personalScale - p.scale); };
      const personalTotals = personalRows.map(row => row.length && row.every(knownPersonal)
        ? row.reduce((sum, value) => sum + personalUnits(value), 0n) : null);
      selectedValueComplete = complete && personalTotals.every(total => total != null);
      selectedValueDifference = selectedValueComplete ? personalTotals[1] - personalTotals[0] : 0n;
      const personalShown = n => displayMarketUnits(n, personalScale);
      const personalDisplay = personalTotals.map(n => n == null ? 'Unavailable' : personalShown(n));
      draftAmounts = personalRevisionStale ? ['Reload', 'Reload'] : personalDisplay;
      const neutral = node('div');
      if (both) neutral.append(neutralGauge, verdict);
      if (marketGap) neutral.append(marketGap);
      const priorNeutral = disclosure('Neutral Market values', neutral, 'tw-neutral-values');
      const customGauge = gauge('Custom DTOS · ' + (workspace.personalization?.method_label || 'saved rankings'),
        personalDisplay, personalTotals, personalScale, personalTotals.every(n => n !== null));
      customGauge.classList.add('tw-personal-comparison');
      const missingPersonal = [...selected.sent, ...selected.received].filter(id => !knownPersonal(values[id]));
      if (missingPersonal.length) {
        const gap = both ? customGauge : box;
        if (both) gap.append(node('p', 'This package includes an asset without a verified personal value.'));
        if (personalRevisionStale) gap.append(node('p', 'Reload current facts to verify Custom prices.'));
        for (const id of personalRevisionStale ? [] : missingPersonal) {
          const row = asset(id);
          const reason = workspace.personalization?.price_gaps?.[id] || (row?.trade_value == null
            ? 'A compatible current Market price for this asset is missing.' : 'This asset has no saved Custom rank.');
          gap.append(node('p', `${assetName(id)}: ${reason}`));
        }
        if (!personalRevisionStale) {
          if (workspace.personalization?.compatibility_issues?.length) gap.append(missingPricesLink());
          else gap.append(node('p', 'Review your saved order in My DTOS or use Neutral DTOS.'));
        }
      }
      if (both) box.prepend(customGauge, priorNeutral);
      if (oneSide) {
        const personal = personalTotals[side] == null ? 'Custom price missing' : 'Custom ' + personalDisplay[side];
        oneSidePrice = personal + ' · ' + subtotal;
      }
    }
    if (!both) {
      if (oneSide) box.prepend(node('p', (side === 0 ? 'You send: ' : 'You receive: ') + oneSidePrice));
      verdict.textContent = !rows[0].length && !rows[1].length ? 'Add players or picks to both sides to compare.'
        : rows[0].length ? 'Choose assets to receive.' : 'Choose assets to send.';
    }
    const locks = [...new Set([...session.protectedAssets, ...session.excludedAssets, session.requiredOutgoingAsset, session.requiredIncomingAsset].filter(Boolean))];
    if (locks.length) {
      const details = node('details', null, 'ds-badge-detail'); details.dataset.badge = 'protection-summary';
      details.append(node('summary', '🔒 Exact protections: ' + locks.length));
      for (const id of locks) {
        const item = lockDetail(id).querySelector('p'); item.dataset.assetId = id; details.append(item);
      }
      box.append(details);
    }
    if (selected.sent.some(id => session.protectedAssets.includes(id)) || [...selected.sent, ...selected.received].some(id => session.excludedAssets.includes(id))) box.append(node('p', 'Protected-asset conflict: remove the protected asset from this offer or explicitly release its lock.', 'tw-error'));
    for (const which of ['sent', 'received']) {
      const list = el('calculator-' + which); if (!list) continue; list.replaceChildren();
      const total = el('tw-total-' + which);
      if (total) total.textContent = selected[which].length ? draftAmounts[which === 'sent' ? 0 : 1] : '';
      if (!selected[which].length) list.append(node('p', 'No assets selected.'));
      for (const id of selected[which]) {
        const a = asset(id), row = node('div', null, 'tw-calculator-asset');
        const owner = workspace.teams.find(t => t.assets.some(item => item.asset_id === id));
        const identity = node('span', null, 'tw-calculator-identity');
        identity.append(a?.kind === 'player' ? dossierLink(a, assetName(id)) : node('b', assetName(id)));
        const role = a?.kind === 'pick' ? pickMeta(a)
          : [a?.position || 'Position unavailable', a?.nfl_team, roleBadge(a)].filter(Boolean).join(' · ');
        identity.append(node('small', role), node('strong', playerPrice(id, a)));
        if (!owner || owner.roster_id !== (which === 'sent' ? active : partner())) {
          identity.append(node('small', owner?.team_name || 'Owner unavailable', 'tw-status'));
        }
        row.append(portrait(a), identity);
        const remove = node('button', '×', 'tw-remove'); remove.type = 'button'; remove.disabled = busy; remove.setAttribute('aria-label', 'Remove ' + assetName(id) + ' from calculator'); remove.onclick = () => toggle(which, id); row.append(remove); const protection = lockDetail(id); if (protection) row.append(protection); list.append(row);
        const evidence = marketEvidence(a);
        if (evidence) {
          evidence.querySelector('summary').textContent = 'Price details';
          evidence.querySelector('summary').setAttribute('aria-label', 'Market evidence for ' + assetName(id));
          list.append(evidence);
        }
        if (which === 'received' && a) {
          const keep = node('button', session.requiredIncomingAsset === id ? 'Release incoming target' : 'Keep incoming target'); keep.setAttribute('aria-label', keep.textContent);
          keep.textContent = session.requiredIncomingAsset === id ? 'Release target' : 'Keep target';
          keep.type = 'button'; keep.disabled = busy; keep.onclick = () => { if (busy) return; session.requiredIncomingAsset = session.requiredIncomingAsset === id ? null : id; changed(); }; list.append(keep);
        }
      }
    }
    el('trade-balance-offer').disabled = busy || !selectedValueComplete || ownershipInvalid || selectedValueDifference === 0n;
  }
  function review() {
    el('trade-review').hidden = false;
    el('trade-board').hidden = true;
    // Focus must not schedule a second scroll after the board collapses.
    el('trade-review').focus({preventScroll: true});
    el('trade-review').scrollIntoView({block: 'start', behavior: 'instant'});
  }
  function edit() { if (flow === 'trade_for' && selected.received.length) { side = 'sent'; paint(); } const inventory = el('trade-asset-options'); if (inventory) inventory.open = true; el('trade-board').hidden = false; el('trade-review').hidden = true; el('trade-assist').hidden = true; el('trade-partner').focus(); }
  async function post(path, requestPayload, signal) {
    const response = await fetch('/api/trades/' + path, {signal, method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': workspace.csrf_token}, body: JSON.stringify(requestPayload)});
    let body; try { body = await response.json(); } catch (_) { throw new Error("DTOS couldn't complete this evaluation. Your proposal is still intact."); }
    if (!response.ok) {
      const d = body.detail; const code = typeof d === 'string' ? d : d?.code || body.status;
      if (code === 'csrf_rejected' || code === 'authentication_required') throw new Error('Your secure session needs refreshing. Your proposal is still intact. Reload and sign in if needed.');
      if (code === 'workspace_context_changed' || code === 'unauthorized_league' || code === 'unauthorized_franchise') {
        const error = new Error('DTOS could not verify this workspace for your current session, league or franchise. Open Trade Center to load your authorized workspace. Your draft has not been submitted.');
        error.code = code; throw error;
      }
      if (code === 'canonical_evidence_changed') {
        for (const entry of session.comparisonOffers || []) {
          entry.context = {...entry.context, stale_reason: 'Prepared source evidence changed after the recorded assessment.'};
        }
        comparison?.refresh();
        staleAssessment('Source evidence changed');
        const error = new Error('Market or projection evidence refreshed during this search. Your proposal and exact protections are unchanged. Try again when the refresh settles.');
        error.code = code; throw error;
      }
      const error = new Error((typeof d?.message === 'string' ? d.message : "DTOS couldn't complete this evaluation. Your proposal is still intact."));
      error.code = code;
      if (d?.recovery_url === '/account/my-dtos#personal-compatibility') error.personalRecovery = true;
      throw error;
    }
    return body;
  }
  // Persist only the existing structured evidence, never rendered HTML or a
  // search result cache. Limits apply to every node and the complete context.
  function boundedEvidence(value, depth = 0, budget = {remaining: 12000, nodes: 512}) {
    if (depth > 9 || budget.nodes-- <= 0) return null;
    if (typeof value === 'string') { const text = value.slice(0, Math.min(1600, budget.remaining)); budget.remaining -= text.length; return text; }
    if (value == null || typeof value === 'boolean' || (typeof value === 'number' && Number.isFinite(value))) return value;
    if (Array.isArray(value)) return value.slice(0, 32).map(v => boundedEvidence(v, depth + 1, budget)).filter(v => v !== null);
    if (typeof value !== 'object') return null;
    return Object.fromEntries(Object.entries(value).filter(([key]) => !['explanation_html', 'lineup_detail_context', 'evidence_limitations', '__proto__', 'constructor', 'prototype'].includes(key))
      .slice(0, 64).map(([key, v]) => [key.slice(0, 80), boundedEvidence(v, depth + 1, budget)]));
  }
  const packageIdentity = p => JSON.stringify([Number(p.partner_roster_id ?? p.partner), [...(p.assets_sent || p.sent || [])].sort(), [...(p.assets_received || p.received || [])].sort()]);
  function compactRetainedEvaluation(value) {
    // Keep the existing 12k-character/512-node saved-context limits. Reserve
    // evidence is shared by three live DTO views; retain it once, with repeated
    // qualifications interned, so it cannot crowd out earlier decision facts.
    if (!value || typeof value !== 'object') return value;
    const withoutReserveCopies = row => {
      if (!row || typeof row !== 'object') return row;
      const {reserve_quality_by_week, reserve_quality, ...rest} = row;
      return rest;
    };
    const compactPackage = row => {
      if (!row || typeof row !== 'object' || !row.reserve_quality_by_week || row.reserve_quality_encoding === 'tuple-v1') return row;
      const qualifications = [];
      const weeks = Object.fromEntries(Object.entries(row.reserve_quality_by_week).map(([week, evidence]) => {
        const refs = (evidence?.limitations || []).map(text => {
          if (!qualifications.includes(text)) qualifications.push(text);
          return qualifications.indexOf(text);
        });
        return [week, JSON.stringify([evidence?.pre_points, evidence?.post_points, evidence?.delta,
          evidence?.pre_slots, evidence?.post_slots, evidence?.conclusion_state,
          evidence?.projection_freshness, evidence?.material_weekly_threshold,
          evidence?.material_gain, evidence?.material_loss, evidence?.availability, refs])];
      }));
      return {...row, reserve_quality_by_week: weeks, reserve_quality_encoding: 'tuple-v1', reserve_qualifications: qualifications};
    };
    const dims = value.dimensions || {}, strategies = dims.strategic_fit, packages = dims.package_quality;
    const reserveEvidence = value.reserve_evidence || (packages ? Object.fromEntries(Object.entries(packages)
      .filter(([, row]) => row?.reserve_quality_by_week).map(([key, row]) => {
        const compact = compactPackage(row);
        return [key, {reserve_quality_by_week: compact.reserve_quality_by_week,
          reserve_quality_encoding: compact.reserve_quality_encoding, reserve_qualifications: compact.reserve_qualifications}];
      })) : null);
    const trace = withoutReserveCopies(value.recommendation_trace);
    // Trace duplicates already-rendered strategy facts. Preserve its remaining
    // structured metadata in bounded strings instead of spending another node
    // per scalar before either team's earlier lineup evidence can be retained.
    const compactTrace = !trace || trace.detail_encoding === 'entries-v1' ? trace : {
      rule_reasons: trace.rule_reasons, scope: trace.scope, detail_encoding: 'entries-v1',
      details: Object.entries(trace).filter(([key]) => !['rule_reasons', 'scope'].includes(key))
        .map(entry => JSON.stringify(entry))};
    // Intern each admitted comparison once within the unchanged 12k/512-node
    // context bound. Never revive raw strategy numbers after HTML is discarded.
    const rows = value => value ? Object.fromEntries(Object.entries(value).map(([key,row]) => {
      if (typeof row === 'string' || row?.encoding === 'json-chunks-v1') return [key, row];
      const text = JSON.stringify(row);
      return [key, {encoding: 'json-chunks-v1', chunks: text.match(/[\s\S]{1,1200}/g) || []}];
    })) : value;
    const d = value.decision_context;
    const {lineup_comparisons, partner_lineup_comparisons, lineup_phase_admission,
      remaining_lineup_points, ...decisionRest} = d || {};
    const compactDecision = d ? {remaining_lineup_points: typeof remaining_lineup_points === 'string' ? remaining_lineup_points
      : remaining_lineup_points ? JSON.stringify(remaining_lineup_points) : undefined, lineup_comparisons: rows(lineup_comparisons),
      partner_lineup_comparisons: rows(partner_lineup_comparisons),
      lineup_phase_admission: lineup_phase_admission ? Object.fromEntries(Object.entries(lineup_phase_admission)
        .map(([side,weeks]) => [side,rows(weeks)])) : lineup_phase_admission} : d;
    if (compactDecision) Object.assign(compactDecision, decisionRest);
    const {decision_context, personalization, ...restValue} = value;
    return {personalization, recommendation: value.recommendation, dominant_reason: value.dominant_reason, major_drawback: value.major_drawback, assessment_state: value.assessment_state, provenance: value.provenance, decision_context: compactDecision, ...restValue, reserve_evidence: reserveEvidence, recommendation_trace: compactTrace,
      dimensions: {...dims,
        strategic_fit: strategies ? {...strategies, active: withoutReserveCopies(strategies.active), partner: withoutReserveCopies(strategies.partner)} : strategies,
        package_quality: packages ? Object.fromEntries(Object.entries(packages).map(([key, row]) => [key, withoutReserveCopies(row)])) : packages}};
  }
  function recordedEvaluation(value) {
    if (!value || typeof value !== 'object' || Array.isArray(value)) return {};
    const compact = compactRetainedEvaluation(value);
    const saved = boundedEvidence(compact);
    // Independently bounded evidence families must not evict one another.
    // Keep tuple/dictionary reserve disclosures, never raw provider catalogs.
    if (compact.decision_context?.franchise_decision) {
      saved.decision_context ??= {};
      saved.decision_context.franchise_decision = boundedEvidence(compact.decision_context.franchise_decision);
    }
    if (compact.offer_comparison) saved.offer_comparison = boundedEvidence(compact.offer_comparison);
    if (compact.decision_depth) saved.decision_depth = boundedEvidence(compact.decision_depth);
    saved.reserve_evidence = boundedEvidence(compact.reserve_evidence);
    saved.package_adjustment = boundedEvidence(compact.package_adjustment);
    return saved;
  }
  function retainedReserveRow(row, quality) {
    if (typeof row !== 'string' || quality?.reserve_quality_encoding !== 'tuple-v1') return row;
    try {
      const values = JSON.parse(row);
      if (!Array.isArray(values) || values.length !== 12) return null;
      return {pre_points: values[0], post_points: values[1], delta: values[2], pre_slots: values[3], post_slots: values[4],
        conclusion_state: values[5], projection_freshness: values[6], material_weekly_threshold: values[7],
        material_gain: values[8], material_loss: values[9], availability: values[10],
        limitations: (values[11] || []).map(index => quality.reserve_qualifications?.[index]).filter(text => typeof text === 'string')};
    } catch (_) { return null; }
  }
  function recordedLineupText(e) {
    if (e.recorded_lineup_text) return e.recorded_lineup_text;
    if (!e.explanation_html) return null;
    const parsed = parsedExplanation(e);
    const weeks = decisionPresentation(e).lineup_comparisons?.current_week?.weeks;
    if (!Array.isArray(weeks) || weeks.length !== 1 || !Number.isInteger(weeks[0])) return {omitted: 'The recorded current week is unknown; no lineup is inferred.'};
    const text = [...parsed.querySelectorAll('.dtos-explanation > .tw-lineup-details .tw-lineup-week')]
      .filter(detail => detail.querySelector('h4')?.textContent.endsWith(' · Week ' + weeks[0]))
      .map(detail => {
        const copy = detail.cloneNode(true);
        for (const cell of copy.querySelectorAll('th,td')) cell.append(' \t ');
        for (const row of copy.querySelectorAll('tr,p,h4,h5,summary,caption')) row.append('\n');
        return copy.textContent;
      }).join('\n');
    // Separate bounded presentation evidence, never provider rows or executable HTML.
    if (!text) return null;
    if (text.length > 12000) return {omitted: 'Recorded lineup details exceed the bounded saved-view limit. No current lineup is inferred.'};
    return {chunks: text.match(/[\s\S]{1,1200}/g) || []};
  }
  function boundedLineupSummary(record) {
    if (record?.version !== 1 || !Number.isInteger(record.week) || record.week < 1 || record.week > 18 ||
        !record.sides?.active || !record.sides?.partner) return null;
    const raw = JSON.stringify(record);
    if (new TextEncoder().encode(raw).length > 12000) return null;
    return JSON.parse(raw);
  }
  function appendRecordedLineups(out, context) {
    const summary = boundedLineupSummary(context?.recorded_lineup_summary);
    if (summary) {
      const body = node('div');
      body.append(node('p', 'Original analytical starters and eligible backup estimates. Individual assignments, projections and availability details are not retained in this summary.'));
      for (const [side, title] of [['active', 'Your team'], ['partner', 'Their team']]) {
        const group = node('section');
        group.append(node('h4', title));
        const {weeks, changes} = summary.sides[side];
        if (!Array.isArray(weeks) || !weeks.length) group.append(node('p', 'No lineup comparison was retained for this team.'));
        for (const [key, label] of [['entered', 'Into the optimal lineup'], ['left', 'Out of the optimal lineup']]) {
          if (changes?.[key]?.length) group.append(node('p', 'Week ' + summary.week + ' · ' + label + ': ' + changes[key].join(', ') + '.'));
        }
        for (const [week, date, state, before, after] of weeks || []) {
          const period = node('div');
          period.append(node('h5', 'Week ' + week + (state === 'provisional' ? ' · Provisional' : '')));
          for (const [label, phase] of [['Before trade', before], ['After trade', after]]) {
            const [starter, lineup, filled, reserve, cover, bench, missing, quality] = phase;
            const starterText = starter == null ? 'starter points not established' :
              (lineup === 'complete' ? 'projected starters ' : 'known starter subtotal ') + Number(starter).toFixed(2) +
              ' points (' + filled + '/' + summary.slots + ' slots)';
            const reserveText = reserve == null ? 'backup points not established' :
              (cover === 'supported' ? 'projected backups ' : 'known backup subtotal ') + Number(reserve).toFixed(2) +
              ' points (' + bench + ' covered slots)';
            const gaps = missing ? ' · ' + missing + ' missing player projection or eligibility records' : '';
            period.append(node('p', label + ' · ' + starterText + ' · ' + reserveText + gaps +
              (quality === 'provisional' ? ' · backup evidence provisional' : '') + '.'));
          }
          if (date) period.append(node('small', 'Sleeper projection publication ' + window.dtosEasternTime(date)));
          group.append(period);
        }
        body.append(group);
      }
      out.append(disclosure('Recorded before-and-after lineups · NOT REVALIDATED', body, 'tw-lineup-details'));
      return;
    }
    const record = context?.recorded_lineup_text;
    if (!record) return;
    if (record.omitted) { out.append(node('p', record.omitted)); return; }
    if (!Array.isArray(record.chunks) || record.chunks.length > 10 || record.chunks.some(v => typeof v !== 'string' || v.length > 1200)) return;
    const body = node('p', 'Recorded current-week analytical lineups, not submitted Sleeper starters. Other periods’ individual slots are not retained in this bounded view.\n' + record.chunks.join('')); body.style.whiteSpace = 'pre-wrap';
    out.append(disclosure('Recorded before-and-after lineups · NOT REVALIDATED', body, 'tw-lineup-details'));
  }
  function restoreContext(value, includePrevious = true) {
    return {schema: 1, recorded_lineup_summary: boundedLineupSummary(value.recorded_lineup_summary), recorded_lineup_text: boundedEvidence(value.recorded_lineup_text), acquisition_comparison: boundedEvidence(value.acquisition_comparison), draft_capital_record: boundedEvidence(value.draft_capital_record), identity: boundedEvidence(value.identity || {}), exploration: value.exploration === true,
      proposal_presentation: recordedPresentation(value),
      search_result_type: boundedEvidence(value.search_result_type), stale_reason: boundedEvidence(value.stale_reason), restored: true,
      attempt_state: value.attempt_state || value.evaluation?.assessment_state?.state || 'fresh_incomplete',
      previous_assessment: includePrevious && value.previous_assessment ? restoreContext(value.previous_assessment, false) : null,
      evaluation: recordedEvaluation(value.evaluation || {}), opportunity: boundedEvidence(value.opportunity)};
  }
  const assessedOfferContexts = new WeakMap();
  const comparisonScope = () => ({binding: workspace.workspace_context.binding,
    league: workspace.workspace_context.league_id, roster: active});
  function comparisonEnvironment() {
    const projection = workspace.projection_evidence || {};
    return {scope: comparisonScope(), ownership: workspace.workspace_context.ownership_generation,
      projection: projection.generation, season: projection.season, week: projection.week,
      scoring: projection.scoring_profile_id, provider: projection.canonical_provider,
      lineup: workspace.lineup_preparation?.generation, market: workspace.calculator_generation,
      personalContext: {revision: workspace.personalization?.revision, market: workspace.personalization?.market_generation,
        baseline: workspace.personalization?.baseline_generation, method: workspace.personalization?.method},
      observed: latestEvidence, personalStale: personalRevisionStale};
  }
  function comparisonTargetChooser() {
    const form = node('details', null, 'tw-comparison-target');
    form.append(node('summary', 'Choose another Trade For target'));
    const input = node('input'); input.type = 'search'; input.placeholder = 'Search players or picks';
    input.setAttribute('aria-label', 'Search other Trade For targets');
    const choices = node('ul');
    const render = () => {
      choices.replaceChildren();
      const query = input.value.trim().toLowerCase();
      if (!query) { choices.append(node('li', 'Enter a player or pick name.')); return; }
      const matches = [];
      owners: for (const owner of workspace.teams) {
        if (owner.roster_id === active) continue;
        for (const a of owner.assets) {
          if (a.asset_id !== session.requiredIncomingAsset && label(a).toLowerCase().includes(query))
            matches.push({a, owner});
          if (matches.length > 12) break owners;
        }
      }
      for (const {a, owner} of matches.slice(0, 12)) {
        const url = new URL('/trades/trade-for', location.origin);
        url.search = new URLSearchParams({front_office: active, asset_id: a.asset_id, choose_target: '1'});
        const original = a.kind === 'pick' ? ' · Original franchise: ' + (team(a.original_roster_id)?.team_name || a.original_roster_id || 'unverified') : '';
        const link = node('a', label(a) + ' · ' + owner.team_name + original);
        link.href = url.pathname + url.search;
        const item = node('li'); item.append(link); choices.append(item);
      }
      if (!matches.length) choices.append(node('li', 'No matching assets on other teams.'));
      if (matches.length > 12) choices.append(node('li', 'Enter a more specific name to narrow the results.'));
    };
    input.oninput = render;
    render(); form.append(node('p', 'Pins stay with this league and franchise.'), input, choices);
    return form;
  }
  const recordedTradeProtections = () => Object.fromEntries(['protectedAssets', 'excludedAssets', 'overrideSavedProtections']
    .map(key => [key, [...session[key]].sort()]));
  async function openSavedOffer(identifier) {
    const box = node('section', null, 'tw-trade-essentials');
    box.append(node('h3', 'Saved Trade For offer'));
    const status = node('p'); status.setAttribute('role', 'status'); box.append(status);
    el('trade-comparison-tray').before(box);
    try {
      if (!/^[a-f0-9]{32}$/.test(identifier)) throw new Error('Saved offer unavailable in this league.');
      const response = await fetch('/api/trade-shortlist/' + identifier, {credentials: 'same-origin'});
      if (!response.ok) throw new Error('Saved offer unavailable in this league.');
      const record = await response.json(), entry = record.snapshot;
      if (!window.DTOSOfferComparison.wellFormed(entry) || !window.DTOSOfferComparison.sameScope(entry, comparisonScope()))
        throw new Error('This saved offer belongs to different league evidence.');
      entry.retained = true;
      entry.context = restoreContext(entry.context);
      const changes = [], prior = entry.context.identity, proposal = entry.proposal;
      const pool = (owner, ids) => ids.filter(id => !team(owner)?.assets.some(a => a.asset_id === id));
      const unavailable = [...pool(active, proposal.assets_sent), ...pool(proposal.partner_roster_id, proposal.assets_received)];
      if (unavailable.length) {
        const labels = [...entry.assets.sent, ...entry.assets.received];
        changes.push('These exact assets are no longer tradeable by the original owners: ' +
          unavailable.map(id => labels.find(a => a.id === id)?.label || id).join(', ') + '.');
      } else if (entry.baseline.ownership !== comparisonEnvironment().ownership) changes.push('Roster ownership changed since evaluation.');
      if (entry.tradeProtections && JSON.stringify(entry.tradeProtections) !== JSON.stringify(recordedTradeProtections()))
        changes.push('Trade protections or exclusions differ from the evaluation.');
      if (prior.settingsRevision != null && prior.settingsRevision !== workspace.personalization?.revision)
        changes.push('Saved trade settings changed since evaluation.');
      if (prior.protectionGeneration && workspace.personalization?.protection_generation &&
          prior.protectionGeneration !== workspace.personalization.protection_generation)
        changes.push('Saved asset protections changed since evaluation.');
      if (entry.summary.mode !== valuationMode || prior.settingsMode !== workspace.personalization?.mode ||
          (entry.summary.mode === 'custom' && entry.summary.method !== workspace.personalization?.method))
        changes.push('Valuation mode or method differs from the evaluation.');
      if (entry.baseline.projection !== comparisonEnvironment().projection)
        changes.push('The prepared projection basis changed or is unavailable.');
      if (changes.length) entry.context.stale_reason = changes.join(' ');
      status.textContent = 'Evaluated ' + window.dtosEasternTime(record.evaluated_at) +
        ' · Original evaluation · NOT REVALIDATED.';
      for (const change of changes) box.append(node('p', change, 'tw-drawback'));
      const add = node('button', 'Open saved offer in comparison', 'ds-action'); add.type = 'button';
      add.onclick = () => {
        if (comparison.add(entry, add) && el('trade-comparison').hidden && session.comparisonOffers.some(row => row.id === entry.id)) comparison.open();
      };
      box.append(add); add.click();
      const load = node('button', 'Load exact draft to reevaluate', 'ds-action'); load.type = 'button';
      load.disabled = unavailable.length > 0;
      load.onclick = () => {
        // Only this explicit action replaces the editable proposal.
        const row = {proposal, evaluation: entry.context.evaluation, opportunity: null,
          proposal_presentation: entry.context.proposal_presentation};
        const conflict = offerConflict(row, entry.target.id);
        if (conflict) { status.textContent = conflict; return; }
        session.requiredIncomingAsset = entry.target.id; session.requiredOutgoingAsset = null;
        session.originWorkflow = 'trade_for';
        setPartner(proposal.partner_roster_id); selected.sent = [...proposal.assets_sent]; selected.received = [...proposal.assets_received];
        changed(); el('trade-comparison').hidden = true; review();
        operationStatus('Exact saved package loaded. Choose Evaluate offer to refresh the assessment.', 'ready');
        el('trade-run').focus();
      };
      box.append(load);
    } catch (_) { status.textContent = 'Saved offer unavailable in this league. Your draft is intact.'; }
  }
  function comparisonEntry(row, context, pin = false, revisionPair = false) {
    const e = row.evaluation || context?.evaluation || {}, p = row.proposal || {};
    const targetId = context?.identity?.tradeForTarget;
    if (!e.provenance?.evaluation_id || !Array.isArray(p.assets_sent) || !Array.isArray(p.assets_received)) return null;
    const d = decisionPresentation(e), inputs = e.provenance?.inputs || {}, projection = inputs.projection_evidence || {};
    // Keep exact source order and names; no current quote is substituted for
    // the neutral/personal values admitted in this completed assessment.
    const assets = {}, retained = Boolean(contextQualification(context, p));
    const recorded = row.proposal_presentation || p.preview_presentation || context?.proposal_presentation;
    for (const [side, ids] of [['sent', p.assets_sent], ['received', p.assets_received]]) {
      if (ids.length > 32 || ids.some(id => typeof id !== 'string' || id.length > 256)) {
        return null;
      }
      assets[side] = ids.map(id => {
        const presented = recorded?.[side === 'sent' ? 'send' : 'receive'];
        const original = presented?.find(item => item.asset_id === id);
        if (retained || original) return {id, label: packageText([id], presented, true).slice(0,512),
          ...(original?.kind === 'pick' ? {kind: 'pick'} : {})};
        const a = asset(id);
        const fact = recorded?.[side === 'sent' ? 'send' : 'receive']?.find(item => item.asset_id === id) || a;
        const pick = a?.kind === 'pick' ? [
          a.season + ' round ' + a.round,
          'Original franchise: ' + franchiseName(a.original_roster_id),
          fact?.exact_slot, fact?.pick_tier_label, fact?.pick_price_label,
        ] : [];
        const shown = [assetName(id), ...pick].filter(Boolean).join(' · ');
        return {id, label: shown.slice(0,512), ...(a?.kind === 'pick' ? {kind: 'pick'} : {})};
      });
    }
    const depth = {}, capacity = {};
    for (const side of ['active', 'partner']) {
      const profile = e.dimensions?.strategic_fit?.[side] || {};
      // Reuse the existing producer's reserve paragraphs, not a new injury,
      // replacement or positional model. Full original summaries stay below.
      const summary = side === 'active' ? d.your_side_summary : d.their_side_summary;
      const lines = (summary || '').split('\n').filter(line => /reserve|replacement|depth/i.test(line));
      depth[side] = lines.join(' ') || 'Complete reserve-depth consequences are unavailable in this recorded assessment; missing evidence is not zero.';
      capacity[side] = profile.roster_capacity?.additional_spots_to_resolve ?? null;
    }
    const evidence = e.market_evidence || {}, personal = e.personal_value_evidence || {};
    const entry = {schema: 1, id: e.provenance.evaluation_id + ':' + JSON.stringify([p.assets_sent, p.assets_received]),
      scope: comparisonScope(), baseline: {league: inputs.league_id, roster: inputs.active_roster_id,
        ownership: context?.identity?.ownership, lineup: d.lineup_source_generation,
        season: projection.season, week: projection.week, scoring: projection.scoring_profile_id,
        projection: inputs.projection_generation === projection.generation ? projection.generation : null,
        provider: projection.canonical_provider},
      assets, context, proposal: {active_roster_id: active, partner_roster_id: p.partner_roster_id,
        assets_sent: [...p.assets_sent], assets_received: [...p.assets_received]},
      summary: {verdict: finalVerdict(e), strategy: context?.identity?.strategy,
        partner: context?.identity?.counterparty || (retained ? 'Franchise #' + p.partner_roster_id + ' · recorded name unavailable' : team(p.partner_roster_id)?.team_name || 'Franchise identity unavailable'),
        mode: e.personalization?.mode || 'neutral', method: e.personalization?.method || null,
        personalContext: {revision: e.personalization?.revision, market: e.personalization?.market_generation,
          baseline: e.personalization?.baseline_generation, method: e.personalization?.method},
        methodLabel: e.personalization?.method === 'personal-relative-priced-order-v1' ? 'Relative priced order' :
          e.personalization?.method === 'personal-current-market-slot-curve-v1' ? 'Absolute slot' : 'Custom method not retained',
        acquisition: boundedEvidence(context?.acquisition_comparison),
        neutral: {availability: evidence.availability, sent: evidence.sent?.total, received: evidence.received?.total},
        personal: {availability: personal.availability, sent: personal.sent?.total, received: personal.received?.total},
        lineup: d.lineup_comparisons.current_week || {}, depth, capacity,
        cost: d.main_cost || e.major_drawback || 'The main cost is not established in this assessment.',
        partnerReason: d.partner_summary || 'Supported counterparty motivation is unavailable.',
        conditions: d.decision_conditions || 'Manager motivation and acceptance are not established by this comparison.',
        limitation: d.limitation || d.qualification || null}};
    if (pin) {
      entry.target = assets.received.find(row => row.id === targetId);
      entry.summary.partnerVerdict = e.dimensions?.counterparty_plausibility?.assessment || null;
      entry.summary.windows = Object.fromEntries(window.DTOSOfferComparison.windows.map(([key]) => {
        const row = d.lineup_comparisons[key] || {};
        return [key, {state: row.state, weeks: row.weeks?.slice(0, 32), pre_total: row.pre_total,
          post_total: row.post_total, delta: row.delta, subtotal: row.subtotal,
          comparable_weeks: row.comparable_weeks?.slice(0, 32)}];
      }));
    }
    if (revisionPair) {
      entry.summary.strategy = d.strategy?.resolved || entry.summary.strategy;
      entry.summary.stale = retained ? contextQualification(context, p) : null;
      entry.summary.partnerLoss = e.dimensions?.strategic_fit?.partner?.production_evidence?.material_loss === true;
      entry.summary.partnerWeek = d.partner_lineup_comparisons.current_week || {};
      entry.summary.remaining = d.remaining_lineup_points?.sides;
    }
    return JSON.parse(JSON.stringify(entry));
  }
  function addComparisonControl(target, row, context, pin = false, save = false) {
    const e = row.evaluation || context?.evaluation || {}, p = row.proposal || {};
    if (!e.provenance?.evaluation_id || !Array.isArray(p.assets_sent) || !Array.isArray(p.assets_received)) return;
    const targetId = context?.identity?.tradeForTarget;
    if (pin && (!targetId || !p.assets_received.includes(targetId))) return;
    if (save && !workspace.csrf_token) return;
    const button = node('button', save ? 'Save to Trade shortlist' : pin ? 'Pin for another target' : 'Add to comparison');
    button.type = 'button'; button.className = pin ? 'tw-cross-pin' : 'tw-compare-add';
    button.onclick = async () => {
      if (!comparison) return;
      const snapshot = comparisonEntry(row, context, pin);
      if (!snapshot) {
        button.after(node('p', 'This package exceeds the bounded comparison size. Its original offer remains available.'));
        return;
      }
      if (save) {
        snapshot.tradeProtections = context.identity?.tradeProtections || null;
        button.disabled = true;
        const feedback = node('span'); feedback.setAttribute('role', 'status'); button.after(feedback);
        try {
          const response = await fetch('/api/trade-shortlist', {method: 'POST', credentials: 'same-origin',
            headers: {'Content-Type': 'application/json', 'X-CSRF-Token': workspace.csrf_token}, body: JSON.stringify(snapshot)});
          if (!response.ok) {
            const {detail} = await response.json();
            throw new Error(typeof detail === 'string' ? detail : 'Could not save this offer.');
          }
          feedback.textContent = 'Saved. ';
          const link = node('a', 'Open Trade shortlist'); link.href = '/front-offices/shortlist'; feedback.append(link);
        } catch (error) { feedback.textContent = error instanceof TypeError ? 'Could not connect. Try saving this offer again.' : error.message; button.disabled = false; }
        return;
      }
      if (!window.DTOSOfferComparison.sameScope(snapshot, comparisonScope()) || !comparison.add(snapshot, button))
        button.after(node('p', 'The completed evidence cannot fit safely in this scoped comparison. Your offer remains unchanged.'));
    };
    target.append(button);
    if (!pin && !save && workspace.csrf_token && (target.classList.contains('tw-review-actions') || target.dataset.assessmentState)) {
      const plan = node('button', 'Add to scenario');
      plan.type = 'button';
      plan.title = 'Preview this exact package and its future roster effects in Scenario Planner';
      plan.onclick = () => {
        const entry = comparisonEntry(row, context);
        if (!entry || !entry.baseline.season || !window.DTOSOfferComparison.sameScope(entry, comparisonScope())) {
          plan.after(node('p','Confirm this offer in the active season before importing.'));
          return;
        }
        const {proposal, baseline, summary} = entry;
        const {mode, strategy, verdict, neutral, personal, methodLabel, partnerReason} = summary;
        const recorded = entry.context?.evaluation;
        const evaluation = {
          provenance: {evaluation_id: recorded?.provenance?.evaluation_id},
          offer_comparison: recorded?.offer_comparison,
          decision_depth: recorded?.decision_depth,
          decision_context: {franchise_decision: recorded?.decision_context?.franchise_decision}
        };
        const form = document.createElement('form');
        form.method = 'post'; form.action = '/front-offices/scenarios';
        const fields = {op:'offer', binding:workspace.workspace_context.binding, csrf_token:workspace.csrf_token,
          season:baseline.season, packed:JSON.stringify({proposal,baseline,evaluation,summary:{mode,strategy,verdict,neutral,personal,methodLabel,partnerReason},when:context?.identity?.captured_at})};
        for (const [name,value] of Object.entries(fields)) {
          const el = document.createElement('input');
          el.type = 'hidden'; el.name = name; el.value = value; form.append(el);
        }
        document.body.append(form); form.submit();
      };
      target.append(plan);
      if (workspace.trade_timing || workspace.closed_trade_window)
        target.append(node('small', workspace.trade_timing || 'Future window only. ' + workspace.closed_trade_window, 'tw-drawback'));
    }
  }
  function assessmentContext(row) {
    if (assessedOfferContexts.has(row)) return assessedOfferContexts.get(row);
    if (row.proposal?.preview_context) return row.proposal.preview_context;
    const e = row.evaluation || row.proposal?.preview_assessment || {};
    const keys = ['offer_comparison', 'personalization', 'personal_value_evidence', 'neutral_assessment', 'recommendation', 'dominant_reason', 'major_drawback', 'why_you_would_do_it', 'why_they_would_do_it', 'counterparty_summary', 'provenance', 'major_risks', 'major_limitations', 'recommendation_trace', 'legality', 'decision_context', 'market_evidence', 'dimensions', 'assessment_state', 'reserve_evidence', 'package_adjustment', 'neutral_values', 'personal_preference_warnings', 'personal_preference_conflicts', 'decision_depth'];
    // Independently bounded ownership evidence must survive even when the
    // existing 512-node analytical disclosure is full. The 64k context and
    // 100k offer limits remain unchanged; truncation never implies zero.
    const lineupSummary = boundedLineupSummary(e.recorded_lineup_summary);
    const context = {schema: 1, recorded_lineup_summary: lineupSummary, recorded_lineup_text: lineupSummary ? null : boundedEvidence(recordedLineupText(e)), acquisition_comparison: boundedEvidence(row.acquisition_comparison), draft_capital_record: boundedEvidence(e.draft_capital_record), evaluation: recordedEvaluation({...Object.fromEntries(keys.filter(key => key in e).map(key => [key, e[key]])),
        ...(row.offer_comparison ? {offer_comparison: row.offer_comparison} : {})}),
      proposal_presentation: recordedPresentation(row),
      exploration: row.exploration === true, search_result_type: row.search_result_type || null,
      opportunity: boundedEvidence(row.opportunity || null),
      identity: {personalization: JSON.stringify(personalPayload()), package: packageIdentity(row.proposal || selected), strategy: row.home_assessment_strategy ?? el('trade-strategy').value,
        source: row.home_source_identity || row.assessment_source_identity || null,
        tradeForTarget: (row.workflow || session.originWorkflow) === 'trade_for' ? session.requiredIncomingAsset : null,
        tradeProtections: recordedTradeProtections(),
        settingsRevision: workspace.personalization?.revision ?? null,
        settingsMode: workspace.personalization?.mode ?? null,
        protectionGeneration: workspace.personalization?.protection_generation ?? null,
        workflow: row.workflow || session.originWorkflow, binding: workspace.workspace_context.binding,
        ownership: workspace.workspace_context.ownership_generation, market: workspace.calculator_generation,
        captured_at: row.evaluated_at || new Date().toISOString(), counterparty: team(row.proposal?.partner_roster_id || partner())?.team_name || null}};
    if (JSON.stringify(context).length > 64000) {
      // Retain primary meaning and provenance even for unusually deep evidence.
      context.evaluation.dimensions = boundedEvidence({confidence: {assessment: e.dimensions?.confidence?.assessment, explanation: e.dimensions?.confidence?.explanation}, counterparty_plausibility: {assessment: e.dimensions?.counterparty_plausibility?.assessment, explanation: e.dimensions?.counterparty_plausibility?.explanation}});
      context.opportunity = null;
      context.draft_capital_record = null;
      context.identity.package = context.identity.package.slice(0, 16000);
      context.evaluation.major_limitations = [...(context.evaluation.major_limitations || []), 'Additional evidence omitted from temporary preview; reevaluate for full details.'].slice(-32);
    }
    if (JSON.stringify(context).length > 64000 && !lineupSummary) context.recorded_lineup_text = {omitted: 'Detailed lineups were too large to save with this offer. Recorded comparisons remain qualified, not revalidated.'};
    return context;
  }
  function savedAssessmentLabel(context) {
    const recorded = context?.identity?.captured_at;
    const date = typeof recorded === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(recorded) ? new Date(recorded) : null;
    if (!date || !Number.isFinite(date.getTime())) return 'Saved evaluation. Evaluation date wasn’t recorded.';
    const day = window.dtosEasternTime(recorded);
    return 'Saved evaluation from ' + day + '.';
  }
  function contextQualification(context, proposal = selected) {
    if (!context) return '';
    const identity = context.identity || {}, reasons = [];
    if (identity.package !== packageIdentity(proposal)) reasons.push('package changed');
    if (identity.strategy !== el('trade-strategy').value) reasons.push('strategy changed');
    if (identity.binding !== workspace.workspace_context.binding || identity.ownership !== workspace.workspace_context.ownership_generation) reasons.push('ownership context changed');
    if (identity.market !== workspace.calculator_generation) reasons.push('Market evidence changed');
    if (identity.personalization && identity.personalization !== JSON.stringify(personalPayload())) reasons.push('personal valuation mode or ranking revision changed');
    if (!identity.personalization && valuationMode === 'custom') reasons.push('personal valuation identity unavailable');
    const inputs = context.evaluation?.provenance?.inputs || {};
    for (const key of sourceKeys) if (Object.hasOwn(latestEvidence, key) && Object.hasOwn(inputs, key) && inputs[key] !== latestEvidence[key]) reasons.push(key.replace('_generation', '') + ' evidence changed');
    if (context.restored && workspace.projection_evidence && !Object.hasOwn(inputs, 'projection_generation')) reasons.push('projection identity unavailable in retained context');
    if (context.stale_reason) reasons.push(context.stale_reason);
    if (!context.restored && !reasons.length) return '';
    return savedAssessmentLabel(context) + ' ' + (reasons.length ? reasons.join('; ') + '. ' : '') + 'Evaluate again to check the offer with today’s information.';
  }
  function contextNotice(out, context, proposal) {
    if (context?.exploration) out.append(node('p', 'Exploratory only · not a recommendation', 'tw-drawback'));
    if (context?.identity?.ownership && context.identity.ownership !== workspace.workspace_context.ownership_generation) out.append(node('p', 'Ownership has changed. Your proposal is retained for review; evaluation will identify any assets that moved.', 'tw-drawback'));
    if (context?.identity) { const summary = node('p', 'Assessment strategy: ' + (context.identity.strategy || 'Use supported competitive window') + ' · Current selected strategy: ' + (el('trade-strategy').value || 'Use supported competitive window')); summary.dataset.assessmentStrategy = context.identity.strategy || ''; out.append(summary); }
    const qualification = contextQualification(context, proposal);
    if (qualification) { out.append(node('p', qualification, 'tw-drawback')); reevaluateAction(out); }
  }
  function reevaluateAction(out) {
    if (out.querySelector('[data-reevaluate]')) return;
    const button = node('button', 'Reevaluate Trade'); button.type = 'button'; button.dataset.reevaluate = 'true';
    button.disabled = busy || !selected.sent.length || !selected.received.length;
    button.onclick = () => run('evaluate'); out.append(button);
  }
  function assessedRows(body) {
    // Explicit bounded response collections; no arbitrary payload traversal.
    return [...(body.results || []), ...(body.exploratory_results || []), ...(body.near_misses || []),
      ...(body.comparisons || []), ...(body.markets || []).flatMap(m => m.returns || []),
      ...(body.evaluation ? [{evaluation: body.evaluation}] : [])];
  }
  function observeEvidence(body) {
    const rows = assessedRows(body).filter(row => !row.evaluation?.provenance?.inputs?.league_id || row.evaluation.provenance.inputs.league_id === workspace.manager_context.league_id);
    for (const row of rows) {
      const inputs = row.evaluation?.provenance?.inputs;
      if (!inputs) continue;
      for (const key of sourceKeys) if (Object.hasOwn(inputs, key)) latestEvidence[key] = inputs[key];
    }
    const changedSource = context => {
      const inputs = context?.evaluation?.provenance?.inputs;
      return inputs && sourceKeys.some(key => Object.hasOwn(inputs, key) && Object.hasOwn(latestEvidence, key) && inputs[key] !== latestEvidence[key]);
    };
    if (changedSource(session.currentAssessment)) staleAssessment('Source evidence changed since the completed assessment');
    if (changedSource(session.previewProposal?.preview_context)) { session.previewProposal.preview_context.restored = true; session.previewProposal.preview_context.stale_reason = 'Source evidence changed since this preview'; persist(); }
    comparison?.refresh();
  }
  function retainAssessment() {
    if (!session.currentAssessment || el('trade-evaluation-retained')) return;
    if (!el('trade-result').dataset.assessment) showEvaluation(session.currentAssessment.evaluation || {}, session.currentAssessment.opportunity, session.currentAssessment);
    const retained = node('section'); retained.id = 'trade-evaluation-retained'; retained.setAttribute('aria-label', 'Current offer assessment');
    retained.append(...el('trade-result').childNodes); el('trade-balancing').before(retained);
  }
  function staleAssessment(reason) {
    if (!session.currentAssessment) return;
    const retained = Boolean(el('trade-evaluation-retained'));
    session.currentAssessment.restored = true; session.currentAssessment.stale_reason = reason;
    showEvaluation(session.currentAssessment.evaluation, session.currentAssessment.opportunity, session.currentAssessment);
    if (retained) retainAssessment();
    persist();
  }
  function finalVerdict(e) {
    if (e.decision_context?.final_decision) return e.decision_context.final_decision.headline;
    // Older retained responses lack the presentation contract. Never elevate
    // user-side upside over their recorded bilateral admission.
    if (e.generated_trade_eligible !== true && ['SMASH ACCEPT', 'WORTH PURSUING'].includes(e.recommendation)) {
      if (e.legal === false || ['NOT EXECUTABLE', 'REQUIRES ROSTER RESOLUTION'].includes(e.legality?.execution_status)) return 'NOT EXECUTABLE';
      if (e.market_evidence?.availability !== 'full') return 'Recommendation unavailable';
      if (!['STRONG', 'PLAUSIBLE'].includes(e.dimensions?.counterparty_plausibility?.assessment)) return 'COUNTERPARTY LIMITED';
      return 'Not a qualified recommendation';
    }
    return e.recommendation || 'Recommendation unavailable';
  }
  function verdictLabel(value) {
    return window.DTOSOfferComparison.verdictLabel(value);
  }
  function parsedExplanation(e) {
    const parsed = new DOMParser().parseFromString(e.explanation_html, 'text/html');
    const primary = parsed.querySelector('.dtos-explanation > p');
    // Translate only the displayed decision copy, including retained HTML.
    // The recorded evaluation, source payload and qualifications stay untouched.
    // Older cached HTML must follow the same recorded bilateral admission in
    // expanded cards and previews as in the main result. No re-evaluation.
    if (primary && primary.firstChild?.textContent.trim() === e.recommendation && finalVerdict(e) !== e.recommendation) {
      primary.replaceChildren(node('span', verdictLabel(finalVerdict(e))), node('span', e.decision_context?.final_decision?.qualified ? e.decision_context?.franchise_decision?.reason || '' : 'The offer still needs to pass checks for both teams.', 'tw-verdict-qualification'));
    }
    const text = parsed.createTreeWalker(parsed.body, NodeFilter.SHOW_TEXT);
    while (text.nextNode()) text.currentNode.textContent = customerText(text.currentNode.textContent);
    return parsed;
  }
  function appendDecisionSummary(target, decision) {
    for (const key of ['your_side_summary', 'their_side_summary', 'decision_conditions', 'evidence_next_action']) {
      for (const line of (decision[key] || '').split('\n').filter(Boolean))
        target.append(node('p', customerText(line), key === 'decision_conditions' ? 'tw-drawback' : ''));
    }
  }
  function appendDecisionLead(target, decision) {
    if (!decision.decisive_reason && !decision.decision_next_step) return;
    const lead = node('section', null, 'tw-decision-lead');
    lead.setAttribute('aria-label', 'Decision and next step');
    if (decision.decisive_reason) lead.append(node('p', 'Why this decision: ' + customerText(decision.decisive_reason)));
    if (decision.decision_next_step) lead.append(node('p', 'Next step: ' + customerText(decision.decision_next_step)));
    target.append(lead);
  }
  function decisionPresentation(e) {
    const decision = {...(e.decision_context || {})};
    if (typeof decision.remaining_lineup_points === 'string') {
      try { decision.remaining_lineup_points = JSON.parse(decision.remaining_lineup_points); }
      catch (_) { decision.remaining_lineup_points = null; }
    }
    const row = value => window.DTOSOfferComparison.recordedPeriod(value);
    const rows = value => Object.fromEntries(Object.entries(value || {}).map(([key,value]) => [key,row(value)]));
    decision.lineup_comparisons = rows(decision.lineup_comparisons);
    decision.partner_lineup_comparisons = rows(decision.partner_lineup_comparisons);
    decision.lineup_phase_admission = Object.fromEntries(Object.entries(decision.lineup_phase_admission || {})
      .map(([side,weeks]) => [side,rows(weeks)]));
    // Presentation admission for older bounded saved fields, not re-evaluation.
    // Prefer the server qualification; preserve the canonical label/eligibility.
    if (['partial', 'unavailable'].includes(e.market_evidence?.availability)) {
      if (e.generated_trade_eligible !== true && ['SMASH ACCEPT', 'WORTH PURSUING'].includes(e.recommendation))
        decision.qualification ||= 'Conditional exploration · not an endorsement. Required Market pricing is missing or incompatible.';
      const unknownCost = 'Market cost cannot be fully assessed because required pricing is missing or incompatible.';
      const cost = decision.main_cost || e.major_drawback || '';
      const knownCost = cost.replace(/^No material downside identified in supported evidence; projections remain conditional\.\s*/, '');
      if (!cost.includes(unknownCost)) decision.main_cost = unknownCost + (knownCost ? ' ' + knownCost : '');
    }
    return decision;
  }
  function catalystDelta(c, decision) {
    // Copied opportunity labels cannot qualify their own numbers. Reuse the
    // already-admitted period and source; never fill a missing comparison.
    if (!decision.lineup_source_generation || c.generation !== decision.lineup_source_generation || !Array.isArray(c.weeks)) return null;
    const numeric = value => typeof value === 'number' && Number.isFinite(value);
    if (c.type === 'UPCOMING_BYE_LINEUP_FIT' && c.weeks.length === 1) {
      const value = decision.lineup_weekly_comparisons?.[c.side]?.[String(c.weeks[0])];
      return numeric(value) && c.delta === value ? value : null;
    }
    const periods = c.side === 'active' ? decision.lineup_comparisons : c.side === 'partner' ? decision.partner_lineup_comparisons : {};
    const period = periods?.[c.horizon];
    return numeric(period?.delta) && c.delta === period.delta && JSON.stringify(c.weeks) === JSON.stringify(period.weeks) ? period.delta : null;
  }
  function appendLineupComparisons(out, e, horizons, title, retained) {
      if (Object.entries(horizons).some(([key,h]) => key !== 'current_week' && typeof h?.delta === 'number' && Number.isFinite(h.delta) && h.weeks?.length > 1))
        out.append(node('small', 'Next-N and longer-period changes are totals across the listed weeks, not per-week averages.'));
      for (const [key, horizon] of Object.entries(horizons)) {
        if (!horizon || typeof horizon !== 'object') continue;
        const sourceWeek = e.decision_context?.lineup_timing?.source_week;
        const assessedWeek = horizon.weeks?.[0];
        const opening = sourceWeek && sourceWeek !== assessedWeek
          ? assessedWeek ? 'Week ' + assessedWeek : 'First week assessed'
          : 'Current week';
        const label = {current_week: opening, next_n: 'Next-N', rest_of_regular_season: 'Rest of regular season', playoff_window: 'Playoff window'}[key] || key;
        if (horizon.state === 'not_applicable' && horizon.weeks?.length === 0) {
          out.append(node('p', title + ' · ' + label + ': No weeks remaining in this period.'));
          continue;
        }
        out.append(node('p', `${title} · ${label}: ${displayPoints(horizon.delta)}`),
          node('small', `Season ${e.provenance?.inputs?.projection_evidence?.season ?? 'not verified'} · weeks ${(horizon.weeks || []).join(', ') || 'not verified'}. ${['supported','provisional'].includes(horizon.state) ? 'Best projected lineup before and after. See the player availability notes.' : 'A full lineup comparison needs matching projections for those weeks.'}`));
        if (retained && horizon.pre_total != null && horizon.post_total != null)
          out.append(node('p', `${title} at the previous assessment · ${label}: ${displayPoints(horizon.pre_total)} → ${displayPoints(horizon.post_total)} Sleeper-projected legal-lineup points. Earlier evidence, not current or revalidated.`));
        if (horizon.delta == null && horizon.subtotal != null)
          out.append(node('small', `Comparable-week change subtotal: ${displayPoints(horizon.subtotal)} across ${horizon.comparable_weeks?.length || 0} weeks. Not a complete horizon projection.`));
      }
  }
  function showEvaluation(e, opportunity = null, context = null, previousContainer = null) {
    const decision = decisionPresentation(e);
    const out = previousContainer || el('trade-result');
    if (!previousContainer) {
      el('trade-evaluation-retained')?.remove(); root.append(out); root.append(el('trade-balancing')); out.hidden = false; out.className = ''; out.replaceChildren();
      const marketDetail = root.querySelector('.tw-market-detail'); if (marketDetail) root.append(marketDetail);
      contextNotice(out, context, selected);
    } else {
      out.setAttribute('aria-label', 'Previous assessment · NOT REVALIDATED · not current');
      out.append(node('p', savedAssessmentLabel(context)));
      out.append(node('p', 'These details reflect the earlier evaluation, not current conclusions. Its Market, lineup, counterparty and execution evidence have not been revalidated.', 'tw-drawback'));
      out.append(node('p', 'Earlier analysis strategy: ' + (context?.identity?.strategy || 'Use supported competitive window') + ' · Counterparty at assessment: ' + (context?.identity?.counterparty || 'Unavailable')));
      try {
        const [, sent, received] = JSON.parse(context?.identity?.package || 'null');
        if ([sent, received].every(ids => Array.isArray(ids) && ids.length <= 32 && ids.every(id => typeof id === 'string'))) {
          const recorded = context?.proposal_presentation;
          const order = (ids, rows) => [...new Set([...(rows || []).map(row => row.asset_id).filter(id => ids.includes(id)), ...ids])];
          out.append(evaluationOverview(e, {assets_sent: order(sent, recorded?.send), assets_received: order(received, recorded?.receive)}, recorded, true));
        }
      } catch (_) { out.append(node('p', 'Earlier exact package identities unavailable in retained context.')); }
    }
    out.dataset.assessment = 'true';
    const retained = Boolean(previousContainer || contextQualification(context));
    out.dataset.assessmentFreshness = retained ? 'retained' : 'current';
    if (!previousContainer) {
      const proposal = {active_roster_id: active, partner_roster_id: partner(), assets_sent: [...selected.sent], assets_received: [...selected.received]};
      const betterOffer = retained ? null : betterOfferControl(e, proposal, context);
      out.append(evaluationOverview(e, proposal, context?.proposal_presentation, retained, betterOffer,
        retained ? null : betterOfferControl(e, proposal, context, true)));
    }
    if (retained && !e.explanation_html) appendRecordedLineups(out, context);
    out.append(capitalDisclosure(context?.draft_capital_record || e.draft_capital_record, retained));
    const attemptState = context?.attempt_state || e.assessment_state?.state || 'fresh_incomplete';
    out.dataset.assessmentState = retained ? 'retained' : attemptState;
    if (!previousContainer) {
      const row = {evaluation: e, proposal_presentation: context?.proposal_presentation, proposal: {active_roster_id: active, partner_roster_id: selected.partner,
        assets_sent: [...selected.sent], assets_received: [...selected.received]}};
      addComparisonControl(out, row, context);
      addComparisonControl(out, row, context, true);
      addComparisonControl(out, row, context, true, true);
    }
    const incomplete = !retained && attemptState === 'fresh_incomplete';
    if (incomplete) {
      out.append(node('p', 'Current evaluation completed · incomplete evidence. ' + (e.assessment_state?.limitation || e.decision_context?.blocker || e.decision_context?.limitation || 'A complete supported recommendation is unavailable; review the evidence and reevaluate.'), 'tw-assessment-status'));
      reevaluateAction(out);
    }
    if (e.personalization?.mode === 'custom') {
      const neutral = e.neutral_assessment;
      const explanation = neutral?.assessment_state?.limitation || neutral?.decision_context?.blocker || neutral?.decision_context?.limitation;
      const separate = neutral?.recommendation && neutral.recommendation.toLowerCase() !== 'unavailable'
        ? 'Neutral DTOS: ' + neutral.recommendation : (explanation || 'This review has no separate Neutral strategy verdict.');
      out.append(node('h3', 'Custom DTOS · your personal assessment'), node('p', separate + ' Market prices and your counterparty’s supported evidence remain neutral.', 'tw-verdict-qualification'));
      const value = e.personal_value_evidence;
      if (value) {
        if (retained) out.append(node('small', valuationSummary(e).split(':', 1)[0]));
        out.append(node('p', 'Your personal values from Custom Rankings · You send ' + (value.sent?.total == null ? 'Unavailable' : displayMarket(value.sent.total)) + ' / You receive ' + (value.received?.total == null ? 'Unavailable' : displayMarket(value.received.total))));
      }
    }
    for (const warning of e.personal_preference_warnings || []) out.append(node('p', warning + '. Your manually entered offer was not altered.', 'tw-drawback'));
    if (!retained) for (const conflict of e.personal_preference_conflicts || []) {
      if (conflict.kind !== 'protect') continue;
      const name = assetName(conflict.asset_id);
      const override = node('button', session.overrideSavedProtections.includes(conflict.asset_id) ? 'Restore saved protection for ' + name : 'Allow ' + name + ' in suggestions for this trade only');
      override.type = 'button'; override.onclick = () => {
        if (busy) return;
        if (session.overrideSavedProtections.includes(conflict.asset_id)) session.overrideSavedProtections = session.overrideSavedProtections.filter(id => id !== conflict.asset_id);
        else session.overrideSavedProtections.push(conflict.asset_id);
        revision++; session.previewProposal = null; persist(); message('Temporary protection override updated. Saved My DTOS preferences are unchanged. Run an explicit search or adjustment to use it.');
      };
      out.append(override);
    }
    if (retained) out.append(node('h4', 'Previous assessment explanation · NOT REVALIDATED'));
    if (!previousContainer && context?.previous_assessment) {
      const prior = context.previous_assessment, detail = node('details');
      detail.append(node('summary', 'Previous assessment · NOT REVALIDATED'));
      // Render the already-bounded saved fields; no re-evaluation, new copy or
      // persistence. Embedded rendering cannot move the current result/actions.
      showEvaluation(prior.evaluation || {}, prior.opportunity, prior, detail);
      out.append(detail);
    }
    if (!previousContainer) appendPartnerHistory(out, context);
    let renderedPartnerDetails = null;
    if (e.explanation_html) {
      // Same-origin server renderer escapes all evidence text. No client-side
      // recommendation/scoring or reason-code interpretation is performed.
      const document = parsedExplanation(e);
      renderedPartnerDetails = document.querySelector('.tw-partner-evidence');
      document.querySelector('.tw-decision-market .tw-market-bar')?.remove();
      if (incomplete && e.recommendation && e.assessment_state?.recommendation_supported !== true) {
        const conclusion = document.querySelector('.dtos-explanation > p');
        if (conclusion) conclusion.textContent = 'Recommendation unavailable · current evaluation is incomplete.';
      }
      if (retained) {
        const explanation = document.querySelector('.dtos-explanation');
        if (explanation) {
          explanation.dataset.assessmentFreshness = 'retained';
          explanation.setAttribute('aria-label', 'Previous assessment explanation · not current');
          const conclusion = explanation.querySelector(':scope > p');
          if (conclusion) { conclusion.dataset.retainedConclusion = 'true'; conclusion.setAttribute('aria-label', 'Retained prior assessment: ' + conclusion.textContent + ' · not revalidated'); }
        }
      }
      out.append(...document.body.childNodes);
      if (!previousContainer && e.decision_context?.strategy?.selection_required) strategyAction(out);
      const balanceLink = node('a', 'See ways to even out the price', 'ds-action'); balanceLink.href = '#trade-balancing';
      if (!previousContainer) out.querySelector('.dtos-explanation > p')?.after(balanceLink);
      if (e.legality?.execution_status && !retained && (!incomplete || e.legal === false || e.legality.execution_status === 'REQUIRES ROSTER RESOLUTION')) out.append(node('p', e.legality.execution_status));
    } else {
    out.append(node('h3', retained ? 'Saved decision: ' + (verdictLabel(finalVerdict(e)) || 'No recommendation recorded') : incomplete && e.assessment_state?.recommendation_supported !== true ? 'More information needed' : verdictLabel(finalVerdict(e))), node('p', customerText(e.dominant_reason || '')));
    if (retained && !decision.final_decision?.qualified && ['SMASH ACCEPT', 'WORTH PURSUING'].includes(e.recommendation) && e.recommendation !== finalVerdict(e)) {
      out.append(node('p', 'Your side of the saved evaluation: ' + e.recommendation + '. The offer still needed to pass checks for both teams.', 'tw-side-assessment'));
    }
    if (previousContainer && e.market_evidence) {
      const m = e.market_evidence, side = name => m[name]?.total != null ? displayMarket(m[name].total) : m[name]?.known_subtotal != null ? 'Incomplete · known subtotal ' + displayMarket(m[name].known_subtotal) : 'Unavailable';
      out.append(node('h4', 'Market evidence at the previous assessment'),
        node('p', `You send ${side('sent')} / You receive ${side('received')}. Difference: ${m.availability === 'full' && m.difference != null ? displayMarket(Math.abs(m.difference)) : 'Unavailable · incomplete comparison'}.`),
        node('small', 'Retained displayed values, not new quotes or trade-date grades.'));
    }
    if (decision.qualification) out.append(node('p', customerText(decision.qualification), 'tw-verdict-qualification'));
    if (e.decision_context) {
      const brief = node('section', null, 'tw-decision');
      if (retained) brief.append(node('p', 'Previous decision context · NOT REVALIDATED. Numbers and conclusions below describe the original assessment.'));
      for (const text of [decision.blocker, decision.lineup?.explanation, decision.summary, decision.coverage_explanation, decision.limitation]) if (text) brief.append(node('p', text));
      out.append(brief);
      if (!previousContainer && e.decision_context.strategy?.selection_required) strategyAction(out);
    }
    if (decision.main_cost || e.major_drawback || e.major_risks?.length) out.append(node('p', 'Cost and uncertainty: ' + customerText(decision.main_cost || e.major_drawback || e.major_risks.join('; ').replaceAll('_', ' ')), 'tw-drawback'));
    else if (context?.restored) out.append(node('p', 'Major drawback unavailable in retained context. Reevaluate for supported costs.', 'tw-drawback'));
    if (previousContainer) for (const risk of e.major_risks || []) if (risk !== e.major_drawback) out.append(node('p', 'Previous risk: ' + risk.replaceAll('_', ' '), 'tw-drawback'));
    if (e.legality?.execution_status && !retained && (!incomplete || e.legal === false || e.legality.execution_status === 'REQUIRES ROSTER RESOLUTION')) out.append(node('p', e.legality.execution_status));
    if (e.recommendation_trace) {
      const trace = node('details'); trace.append(node('summary', 'Recommendation evidence'));
      for (const reason of decision.lineup_rationale_verified?.active === false ? [] : e.recommendation_trace.rule_reasons || []) trace.append(node('p', reason.replaceAll('_', ' ')));
      trace.append(node('small', e.recommendation_trace.scope)); out.append(trace);
    }
    for (const [title, value] of [['Why you may do it', decision.summary || e.why_you_would_do_it], ['Why they may do it', decision.partner_summary || e.why_they_would_do_it]]) if (value) out.append(node('h4', title), node('p', value));
    const historyFit = e.dimensions?.league_partner_context?.package_history_match;
    if (!retained && historyFit) {
      out.append(node('p', 'Similar past deals: ' + historyFit));
      if (decision.partner_cost) out.append(node('p', 'Their main concern: ' + customerText(decision.partner_cost), 'tw-drawback'));
    }
    if (retained && (decision.partner_summary || e.counterparty_summary)) out.append(node('h4', 'Previous counterparty package explanation · NOT REVALIDATED'), node('p', decision.partner_summary || e.counterparty_summary));
    for (const [key, dim] of Object.entries(e.dimensions || {})) if (dim && dim.assessment) {
      const detail = node('details'); detail.append(node('summary', (dim.label || key.replaceAll('_', ' ')) + ': ' + dim.assessment));
      if (dim.explanation) detail.append(node('p', key === 'counterparty_plausibility' && decision.lineup_rationale_verified?.partner === false ? decision.partner_summary : dim.explanation));
      for (const reason of dim.reasons || []) detail.append(node('p', reason));
      if (key === 'confidence' && dim.dimensions) {
        const coverage = dim.dimensions;
        if (coverage.market) detail.append(node('p', `Market coverage: ${coverage.market.priced_assets}/${coverage.market.asset_count} assets (${coverage.market.availability}).`));
        if (coverage.fois) detail.append(node('p', `FOIS context: ${coverage.fois.availability}. This is not an acceptance probability.`));
        for (const [side, horizons] of Object.entries(coverage.projection_and_lineup || {}))
          for (const [name, row] of Object.entries(horizons)) detail.append(node('p', `${side} · ${name.replaceAll('_', ' ')}: ${row.availability}`));
      }
      out.append(detail);
    }
    for (const [which, title] of [['active', 'Your team'], ['partner', 'Their team']]) {
      const impact = e.lineup_impact?.[which], quality = e.dimensions?.package_quality?.[which];
      const reserveEvidence = e.reserve_evidence?.[which] || quality;
      const verified = decision.lineup_rationale_verified?.[which];
      if (quality) out.append(node('p', title + ' package: ' + quality.assessment), node('small', verified === false ? 'The recorded package-production rationale cannot be verified.' : quality.explanation));
      const horizons = (which === 'active' ? decision.lineup_comparisons : decision.partner_lineup_comparisons) || {};
      if (impact) out.append(node('p', title + ' projected lineup change: ' + displayPoints(horizons.current_week?.delta)), node('small', 'Best projected lineup before and after, using the league’s lineup rules.'));
      const strategy = e.dimensions?.strategic_fit?.[which];
      if (strategy) {
        const detail = node('details'); detail.append(node('summary', title + ' depth and roster space'));
        const effects = {CURRENT_LINEUP_UPGRADE: 'Projected starting points rise for the selected week.',
          CURRENT_LINEUP_DOWNGRADE: 'Projected starting points fall for the selected week.',
          NEXT_N_UPGRADE: 'Projected starting points rise over the next supported weeks.',
          NEXT_N_DOWNGRADE: 'Projected starting points fall over the next supported weeks.',
          ROS_UPGRADE: 'Projected starting points rise over the remaining regular-season weeks.',
          ROS_DOWNGRADE: 'Projected starting points fall over the remaining regular-season weeks.',
          PLAYOFF_WINDOW_UPGRADE: 'Projected starting points rise during the supported playoff weeks.',
          PLAYOFF_WINDOW_DOWNGRADE: 'Projected starting points fall during the supported playoff weeks.',
          MIXED_WEEKLY_DEPTH_EFFECTS: 'The effect on backup options varies by week.',
          DEPTH_GAIN: 'The team gains projected points from eligible backups.',
          DEPTH_LOSS: 'The team loses projected points from eligible backups.',
          FUTURE_CAPITAL_RECEIVED: 'The team receives draft picks.',
          FUTURE_CAPITAL_SENT: 'The team sends draft picks.',
          ROSTER_SPOT_COST: 'The team may need to make room on the roster.',
          PARTIAL_PROJECTION_EVIDENCE: 'Some lineup projections could not be verified.'};
        for (const reason of verified === false ? [] : strategy.reason_codes || []) {
          if (effects[reason]) detail.append(node('p', effects[reason]));
        }
        const reserves = reserveEvidence?.reserve_quality_by_week || strategy.reserve_quality_by_week || {};
        if (Object.keys(reserves).length) {
          detail.append(node('p', retained ? 'Previous useful replacement production · NOT REVALIDATED' : 'Useful replacement production'));
          for (const [week, savedRow] of Object.entries(reserves)) {
            const row = retainedReserveRow(savedRow, reserveEvidence);
            if (!row) { detail.append(node('p', `Week ${week}: retained reserve details are incomplete; reevaluate for current evidence.`)); continue; }
            const admitted = decision.lineup_phase_admission?.[which]?.[week] || [];
            const number = value => typeof value === 'number' && Number.isFinite(value) ? (Object.is(value, -0) ? 0 : value).toFixed(2) : 'unavailable';
            detail.append(node('p', `Week ${week}: ${number(admitted[0] === true ? row.pre_points : null)} → ${number(admitted[1] === true ? row.post_points : null)} projected reserve points; change ${displayPoints(admitted[2] === true ? row.delta : null)}. Legal reserve slots: ${admitted[0] === true ? row.pre_slots ?? 'unavailable' : 'unavailable'} → ${admitted[1] === true ? row.post_slots ?? 'unavailable' : 'unavailable'}.`));
            if (row.conclusion_state !== 'current' || admitted[2] !== true) detail.append(node('small', row.delta == null || admitted[2] !== true ? 'Complete replacement-production comparison unavailable; missing evidence is not zero.' : 'Conditional replacement projection; availability and source evidence remain qualified.'));
            for (const limitation of row.limitations || []) detail.append(node('small', limitation));
          }
          detail.append(node('small', 'One set of different eligible backups. This does not predict injuries, games played or a complete second starting lineup.'));
        }
        if (strategy.roster_capacity) detail.append(node('p', `Additional roster spots to clear: ${strategy.roster_capacity.additional_spots_to_resolve}. Review who you might need to drop.`));
        const missing = Array.isArray(strategy.unavailable_dimensions) ? strategy.unavailable_dimensions.map(evidenceLabel).filter(Boolean) : [];
        if (missing.length) detail.append(node('small', 'What we couldn’t assess: ' + missing.join(', ') + '.'));
        out.append(detail);
      }
      appendLineupComparisons(out, e, horizons, title, retained);
    }
    }
    const partnerHistory = e.dimensions?.league_partner_context;
    if (partnerHistory) {
      const detail = renderedPartnerDetails || node('details');
      const title = retained ? 'Previous partner context · NOT REVALIDATED' : 'Why this partner?';
      if (renderedPartnerDetails) {
        detail.querySelector('summary').textContent = title;
      } else {
        detail.append(node('summary', title),
          node('p', decision.partner_summary || partnerHistory.current_benefit || partnerHistory.summary || 'Supported counterparty benefit unavailable.'));
      }
      if (decision.partner_cost || partnerHistory.current_cost) detail.append(node('p', 'Their principal cost: ' + (decision.partner_cost || partnerHistory.current_cost)));
      if (partnerHistory.track_record) {
        detail.querySelector('summary').append(document.createTextNode(' · About this trade partner'));
        detail.append(node('p', partnerHistory.track_record));
      }
      if (partnerHistory.manager_observations) {
        detail.append(node('h4', 'About this manager'), node('p', partnerHistory.manager_observations));
      }
      if (!renderedPartnerDetails) {
        if (partnerHistory.contrasting_history) detail.append(node('p', 'Different from these recent deals: ' + partnerHistory.contrasting_history));
        if (partnerHistory.recent_manager_history) detail.append(node('p', partnerHistory.recent_manager_history));
        if (partnerHistory.recent_manager_history && partnerHistory.package_history_basis) detail.append(node('small', partnerHistory.package_history_basis));
      }
      if (partnerHistory.manager_qualification) detail.append(node('p', partnerHistory.manager_qualification));
      detail.append(node('p', partnerHistory.attribution || 'Historical manager attribution unavailable.'));
      if (retained) detail.append(node('p', 'This retained context is not revalidated against current roster needs or sources.'));
      for (const ref of partnerHistory.references || []) {
        if (/^\/trades\/history\/TRADE-[a-zA-Z0-9_-]+$/.test(ref.url || '')) {
          const link = node('a', `Original trade · ${ref.season || 'season unavailable'}`, 'ds-action');
          link.href = ref.url; const item = node('p'); item.append(link); detail.append(item);
        }
      }
      if (!renderedPartnerDetails) out.append(detail);
    }
    for (const [which, title] of [['active', 'Your team'], ['partner', 'Their team']]) {
      const diagnostic = e.dimensions?.roster_diagnostics?.sides?.[which];
      if (diagnostic) {
        const detail = node('details');
        detail.append(node('summary', (retained ? 'Previous ' : '') + title + ' roster evidence · ' + (retained ? 'NOT REVALIDATED' : diagnostic.numeric_impact_state || diagnostic.evidence?.conclusion_state || 'unavailable')));
        if (retained) detail.append(node('p', 'Previous package evidence is retained, not revalidated against current sources or availability.'));
        detail.append(node('p', diagnostic.summary || 'Package evidence unavailable.'));
        for (const player of diagnostic.post_lineup_assignments || []) if (player.slot === 'SUPER_FLEX') detail.append(node('p', (retained ? 'Previous post-trade scenario (not current): ' : 'Post-trade conditional lineup: ') + player.name + ' occupies Superflex; this player is counted once.'));
        for (const [phase, evidence, eligibility] of [['Before', diagnostic.pre_evidence, diagnostic.pre_eligibility], ['After', diagnostic.post_evidence, diagnostic.post_eligibility]]) {
          let provenance;
          if (evidence) {
            detail.append(node('p', (retained ? 'Previous ' + phase.toLowerCase() + ' evidence (not current)' : phase) + ': ' + (evidence.conclusion_state || 'unavailable') + ' · Projection evidence ' + (evidence.projection_freshness || ['Unavailable']).join(', ')));
            provenance = sourceProvenance(evidence);
            detail.append(provenance.summary);
          }
          for (const player of eligibility || []) if (player.excluded || player.status !== 'active') detail.append(node('p', phase + ' · ' + player.name + ': ' + player.status + (player.excluded ? ' — excluded from backup options.' : ' — availability uncertain.')));
          if (provenance) detail.append(provenance.detail);
        }
        out.append(detail);
      }
    }
    if (retained) {
      out.append(node('p', 'Current ownership and execution eligibility are not established by this retained assessment.', 'tw-drawback'));
      if (e.legality?.execution_status) { const detail = node('details'); detail.append(node('summary', 'Previous execution evidence · not current'), node('p', 'Previous execution assessment (not current): ' + e.legality.execution_status)); out.append(detail); }
    }
    if (opportunity) {
      const timing = opportunity.why_now?.availability === 'supported_current_state'
        ? (opportunity.why_now.catalysts || []).filter(c => c.availability === 'supported'
          && ['UPCOMING_BYE_LINEUP_FIT', 'SUPPORTED_PLAYOFF_WINDOW_FIT'].includes(c.type)
          && catalystDelta(c, decision) !== null) : [];
      if (timing.length) out.append(node('h4', retained ? 'Timing context at assessment · not revalidated' : 'Why now · supported context'));
      for (const c of timing) out.append(node('p', `${c.side} · ${c.horizon.replaceAll('_', ' ')}: ${displayPoints(catalystDelta(c, decision))}`), node('small', c.limitation));
      if (opportunity.stable_opportunity_reasons?.length) {
        out.append(node('h4', 'Supported trade fit — not urgency'));
        for (const c of opportunity.stable_opportunity_reasons) out.append(node('p', `${c.side} · ${c.horizon.replaceAll('_', ' ')}: ${displayPoints(catalystDelta(c, decision))}`));
      }
    } else if (e.why_now) out.append(node('h4', 'Recorded trade context · not a timing signal'), node('p', e.why_now));
    const limits = Array.isArray(e.major_limitations) ? e.major_limitations.map(evidenceLabel).filter(Boolean) : [];
    if (limits.length) {
      const limitations = node('section', null, 'tw-assessment-limits');
      limitations.append(node('h4', 'What affects this evaluation'), node('p', limits.join(' · ')));
      out.append(limitations);
    }
    if (context) {
      const detail = node('details'); detail.append(node('summary', 'Assessment source & strategy context'));
      const goals = {WIN_NOW: 'Win Now', REBUILD: 'Rebuild', RETOOL: 'Retool', BALANCED: 'Balanced'};
      const strategy = goals[String(context.identity?.strategy || '').toUpperCase()];
      const partnerAtAssessment = team(context.identity?.counterparty)?.name;
      detail.append(node('p', 'Goal for this assessment: ' + (strategy || 'Use the team’s supported outlook')));
      if (partnerAtAssessment) detail.append(node('p', 'Trade partner at assessment: ' + partnerAtAssessment));
      out.append(detail);
    }
  }
  function strategyAction(out, label = 'Choose analysis strategy') {
    const button = node('button', label); button.type = 'button'; button.dataset.selectStrategy = 'true';
    button.onclick = () => { const detail = root.querySelector('.tw-strategy-detail'); if (detail?.tagName === 'DETAILS') detail.open = true; el('trade-strategy').focus(); };
    out.append(button);
  }
  function projectionTimingText(evidence) {
    const states = new Set((evidence.projection_freshness || []).map(value => String(value).toLowerCase())), parts = [];
    if (states.has('fresh')) parts.push(states.size > 1 ? 'Some projection observations are recent' : 'Projection observations are recent');
    if (states.has('aging')) parts.push(parts.length ? 'some are at least an hour old' : 'Projection observations are at least an hour old');
    if (states.has('stale')) parts.push(parts.length ? 'some are at least six hours old' : 'Projection observations are at least six hours old');
    if (!states.size || [...states].some(value => !['fresh','aging','stale'].includes(value))) parts.push(parts.length ? 'other update times are not verified' : 'Projection update times are not verified');
    return parts.join('; ');
  }
  function sourceProvenance(evidence) {
    // Presentation only: canonical qualification remains authoritative.
    const original = [...new Set((evidence.source_observations || []).map(String))];
    const valid = original.map(t => /(?:Z|[+-]\d{2}:\d{2})$/.test(t) ? Date.parse(t) : NaN).filter(t => Number.isFinite(t) && t <= Date.now()).sort((a,b) => a-b);
    const label = t => window.dtosEasternTime(new Date(t).toISOString());
    const parts = ['Projection updates: ' + projectionTimingText(evidence), valid.length + ' distinct source observations'];
    if (valid.length) parts.push(valid.length === 1 ? 'Observed ' + label(valid[0]) : 'Earliest ' + label(valid[0]) + '; latest ' + label(valid[valid.length-1]));
    if (valid.length !== original.length || !original.length) parts.push('Some source update times cannot be verified; provenance is incomplete');
    if (evidence.refresh?.retained_publication) parts.push('Using retained projection evidence; latest refresh did not complete');
    if (evidence.conclusion_state !== 'current') parts.push(evidence.conclusion_state === 'provisional'
      ? 'This comparison is provisional; freshness or player availability is not fully verified'
      : 'A complete compatible lineup comparison cannot be verified');
    const summary = node('p', parts.join(' · ') + '.', 'diagnostic-source-summary');
    const detail = node('details', '', 'diagnostic-source-provenance');
    detail.append(node('summary', 'Detailed source provenance'), node('p', 'Original source observations; retrieval and refresh attempts do not reset source age. Fresh before 1 hour; Aging from 1 hour; Stale from 6 hours.'));
    const observations = node('div', null, 'tw-source-observations');
    observations.setAttribute('aria-label', 'Complete source observations');
    detail.append(observations);
    detail.addEventListener('toggle', () => {
      if (!detail.open || observations.childElementCount) return;
      const dated = original.filter(stamp => Number.isFinite(Date.parse(stamp)));
      if (!dated.length) observations.append(node('p', 'No source observation times could be verified.'));
      for (let i = 0; i < dated.length; i += 12) {
        const group = node('details'), slice = dated.slice(i, i + 12);
        group.append(node('summary', 'Observations ' + (i + 1) + '–' + (i + slice.length)));
        observations.append(group);
        group.addEventListener('toggle', () => {
          if (!group.open || group.querySelector('ol')) return;
          const list = node('ol');
          list.start = i + 1;
          for (const stamp of slice) {
            const time = node('time', window.dtosEasternTime(stamp));
            time.dateTime = stamp;
            const row = node('li');
            row.append(time, node('code', stamp));
            list.append(row);
          }
          group.append(list);
        });
      }
    });
    detail.append(node('p', 'Sleeper projection evidence.'));
    for (const limitation of evidence.limitations || []) detail.append(node('p', limitation));
    return {summary, detail};
  }
  function focusResult() {
    // Focusing a tall container alone can reveal its bottom rather than verdict.
    const result = el('trade-result');
    result.focus({preventScroll: true});
    const verdict = result.querySelector(':scope > .dtos-explanation > p');
    (verdict || result).scrollIntoView({block: verdict ? 'center' : 'start', behavior: 'instant'});
  }
  const newRecommendedObjective = row => (row.workflow || row.proposal.preview_origin_workflow) === 'recommended' && session.originWorkflow !== 'recommended';
  function offerConflict(row, nextTarget = null) {
    const p = row.proposal;
    if (!team(active) || !team(p.partner_roster_id) || p.assets_sent.some(id => !team(active).assets.some(a => a.asset_id === id)) || p.assets_received.some(id => !team(p.partner_roster_id).assets.some(a => a.asset_id === id))) return 'Ownership changed or unavailable. Your proposal is unchanged; review current assets before adopting.';
    if (p.assets_sent.some(id => session.protectedAssets.includes(id) || session.excludedAssets.includes(id)) || p.assets_received.some(id => session.excludedAssets.includes(id))) return 'This offer violates an exact asset lock. Your proposal is unchanged.';
    if (!nextTarget && !newRecommendedObjective(row)) {
      if ((session.requiredOutgoingAsset && !p.assets_sent.includes(session.requiredOutgoingAsset)) || (session.requiredIncomingAsset && !p.assets_received.includes(session.requiredIncomingAsset))) return 'This offer removes the required trade target. Your proposal is unchanged.';
      if (session.requiredIncomingAsset && !team(p.partner_roster_id)?.assets.some(a => a.asset_id === session.requiredIncomingAsset)) return 'The required target belongs to a different owner. Your proposal is unchanged.';
    }
    return null;
  }
  function openOffer(row) {
    const conflict = offerConflict(row); if (conflict) return message(conflict, true);
    if (newRecommendedObjective(row)) { session.requiredOutgoingAsset = null; session.requiredIncomingAsset = null; session.originWorkflow = 'recommended'; }
    setPartner(row.proposal.partner_roster_id); selected.sent = [...row.proposal.assets_sent]; selected.received = [...row.proposal.assets_received];
    session.adoptedProposal = {...selected, sent: [...selected.sent], received: [...selected.received]};
    const context = {...assessmentContext(row), stale_reason: 'Package adopted for editing; its assessment has not been revalidated'};
    changed(); session.currentAssessment = context; persist(); review(); showEvaluation(row.evaluation || context.evaluation || {}, row.opportunity || context.opportunity, context); focusResult();
  }
  function betterOfferControl(evaluation, original, context, walkAway = false) {
    if (evaluation.legal !== true) return null;
    if (walkAway ? session.originWorkflow !== 'trade_for' || !original.assets_received.includes(session.requiredIncomingAsset)
      : evaluation.generated_trade_eligible !== false || !(evaluation.recommendation || evaluation.decision_context?.blocker)
        || (evaluation.decision_context?.verdict_change && evaluation.decision_context.verdict_change.action !== 'revision')) return null;
    const panel = node('section', null, 'tw-trade-essentials ' + (walkAway ? 'tw-walk-away' : 'tw-better-offer'));
    const search = node('button', walkAway ? 'What can I afford to add?' : 'Find a better deal for both teams', 'ds-action'); search.type = 'button';
    search.dataset.betterOfferAction = 'true'; search.disabled = busy;
    const status = node('p'); status.setAttribute('role', 'status'); status.hidden = true;
    const results = node('div', null, walkAway ? null : 'tw-revision-grid'); results.hidden = true;
    panel.append(search, status, results);
    const report = (text, state) => { status.hidden = false; status.textContent = text; panel.dataset.state = state; };
    search.onclick = async () => {
      if (busy || personalRevisionStale || contextQualification(context, original)) {
        if (!busy) report('Reevaluate this exact package before checking revisions.', 'stale');
        return;
      }
      const mode = walkAway ? 'WALK_AWAY' : 'BETTER_OFFER';
      const requestPayload = {...payload(), ...original, repair_mode: mode,
        origin_workflow: session.requiredIncomingAsset ? 'trade_for' : session.requiredOutgoingAsset ? 'shop' : 'create',
        origin_asset_id: session.requiredIncomingAsset || session.requiredOutgoingAsset || null};
      const started = revision, controller = new AbortController();
      activeRequest = controller; busy = true;
      betterSearch = {button: search, cancelled: () => report('Search cancelled. Your draft is intact.', 'cancelled')};
      let timedOut = false;
      const timeout = setTimeout(() => { timedOut = true; controller.abort(); }, 120000);
      results.replaceChildren(); results.hidden = true;
      report(walkAway ? 'Checking additions for both teams. Your draft is intact.' : 'Checking revisions for both teams. Your draft is intact.', 'loading'); paint();
      try {
        const body = await post('assist', requestPayload, controller.signal);
        if (activeRequest !== controller || started !== revision || !panel.isConnected) return;
        if (body.requested_mode !== mode || body.preview_only !== true || !body.original_proposal
            || packageIdentity(body.original_proposal) !== packageIdentity(original) || !Array.isArray(body.results)
            || body.results.length > 2 || body.results.some(row => !row.proposal || offerConflict(row)
              || row.proposal.active_roster_id !== active || row.proposal.partner_roster_id !== original.partner_roster_id
              || (walkAway ? !row.asset || packageIdentity(row.proposal) !== packageIdentity({...original,
                assets_sent: [...original.assets_sent, row.asset.asset_id]}) : !qualifiedOffer(row)))) {
          throw new Error('The revision result could not be verified. Your draft is intact.');
        }
        observeEvidence(body);
        if (walkAway) {
          if (contextQualification(context, original)) return report('Reevaluate this exact package before checking additions.', 'stale');
          if (!body.results.length) return report(customerText(body.quiet_state), body.state);
          report(customerText(body.quiet_state), body.state);
          const current = node('p', 'Current offer: ' + body.current_verdict + (body.strategy ? ' · ' + body.strategy : '') +
            '. Each preview adds one asset. Your draft is intact.');
          const cards = node('div', null, 'tw-revision-grid');
          for (const row of body.results) cards.append(walkAwayCard(row, body.cutoff_asset_id));
          const passing = body.results.filter(row => row.credible && row.impact?.lineup && Number.isFinite(row.market_cost));
          if (passing.length) {
            const highest = Math.max(...passing.map(row => row.market_cost));
            current.append(document.createTextNode(' Highest extra Neutral Market cost that still fit among these tests: ' + displayMarket(highest) + '. This applies only to the specific additions below.'));
          }
          results.append(current, cards, node('small', 'Only these additions were checked. Other assets can change your lineup and depth differently.'));
          results.hidden = false;
          return;
        }
        if (!body.results.length) return report(customerText(body.quiet_state) || 'No offer found that meets the trade checks.', body.state);
        results.append(node('p', 'These revisions passed the trade checks. Compare what both teams give up before changing your draft.'));
        for (const [index, row] of body.results.entries()) {
          const card = revisionCard(row, original, index + 1);
          const use = node('button', 'Use revision ' + (index + 1) + ' in my draft', 'ds-action primary'); use.type = 'button';
          use.dataset.betterOfferAction = 'true';
          use.onclick = () => {
            if (busy) return;
            if (revision !== started || personalRevisionStale || contextQualification(context, original))
              return report('The draft or its evidence changed. Check this exact offer again before choosing a revision.', 'stale');
            openOffer(row);
          };
          const compare = node('button', 'Compare with original', 'ds-action');
          compare.type = 'button';
          compare.onclick = () => {
            if (revision !== started || !comparison) return;
            const revisionContext = assessmentContext(row);
            const entries = [
              comparisonEntry({proposal: original, evaluation, proposal_presentation: context?.proposal_presentation}, context, false, true),
              comparisonEntry(row, revisionContext, false, true),
            ];
            if (!comparison.openRevision(entries, compare))
              report('The recorded assessments cannot be opened in this comparison. Your draft is intact.', 'comparison-unavailable');
          };
          card.append(compare, use); results.append(card);
        }
        results.hidden = false;
        report(`${body.results.length === 1 ? 'One revision' : 'Two revisions'} passed checks for both teams. Your draft is intact.`, 'complete');
      } catch (error) {
        if (activeRequest !== controller || started !== revision) return;
        report(timedOut ? 'The revision search timed out. Try again when ready. Your draft is intact.' : error.message,
          error.code === 'trade_capacity_deferred' ? 'deferred' : 'error');
      } finally {
        clearTimeout(timeout);
        if (activeRequest === controller) { activeRequest = null; betterSearch = null; busy = false; paint(); }
      }
    };
    return panel;
  }
  function walkAwayCard(row, cutoff) {
    const card = node('article', null, 'tw-offer');
    const addition = packageText([row.asset.asset_id], [row.asset], false);
    card.append(node('h4', 'Add ' + addition));
    if (row.asset.kind === 'pick' && addition.includes('(Unknown)')) {
      card.append(node('small', '“Unknown” means the pick label lacked a team name. Check the original franchise separately.'));
    }
    const verdict = row.asset.asset_id === cutoff ? 'Past your walk-away point'
      : row.credible ? 'Still fits both teams' : row.partner_limit ? 'It’s unclear how this helps the other team' : window.DTOSOfferComparison.verdictLabel(row.verdict);
    card.append(node('p', verdict, 'tw-offer-verdict'), node('p', 'Added Neutral Market cost: ' + displayMarket(row.market_cost)));
    if (row.custom_cost != null) {
      const method = row.custom_method === 'personal-relative-priced-order-v1' ? 'Relative priced order'
        : row.custom_method === 'personal-current-market-slot-curve-v1' ? 'Absolute slot' : 'method not recorded';
      card.append(node('p', 'Added Custom cost · ' + method + ': ' + displayMarket(row.custom_cost)));
    }
    const effect = (label, comparison) => label + ': ' + (comparison
      ? (comparison.delta > 0 ? '+' : '') + displayPoints(comparison.delta) + ' projected points' + (comparison.provisional ? ' · provisional' : '')
      : 'Change not established');
    if (row.impact.week != null) card.append(node('small', 'Week ' + row.impact.week + ' compared with your current offer'));
    card.append(node('p', effect('Starting lineup', row.impact.lineup)), node('p', effect('Eligible backups', row.impact.reserves)));
    const partner = row.impact.partner;
    if (partner) card.append(node('p', effect('Their starting lineup', partner)));
    if (row.partner_limit) card.append(node('p', customerText(row.partner_limit)));
    if (row.reason) {
      const explanation = node('p', (row.partner_limit ? 'Your team: ' : '') + customerText(row.reason));
      if (row.verdict === 'Evidence incomplete' || row.verdict === 'Roster issue') card.append(explanation);
      else card.append(disclosure('Why this result', explanation));
    }
    return card;
  }
  function revisionCard(row, original, number) {
    const e = row.evaluation, d = decisionPresentation(e), card = node('article', null, 'tw-offer');
    card.append(node('h4', 'Revision ' + number), node('p', verdictLabel(finalVerdict(e)), 'tw-offer-verdict'));
    for (const [title, key, facts] of [['You send', 'assets_sent', row.proposal_presentation?.send], ['You receive', 'assets_received', row.proposal_presentation?.receive]]) {
      const previous = original[key], current = row.proposal[key];
      const added = current.filter(id => !previous.includes(id)), removed = previous.filter(id => !current.includes(id));
      const text = [[added, 'Add'], [removed, 'Remove']].filter(([ids]) => ids.length)
        .map(([ids, verb]) => verb + ' ' + packageText(ids, facts, false)).join(' · ');
      card.append(node('p', title + ': ' + packageText(current, facts, false), 'tw-offer-package'));
      if (text) card.append(node('p', 'Change: ' + text));
    }
    appendCurrentLineupSummary(card, d);
    appendNegotiation(card, e, d);
    const adjustment = e.package_adjustment?.partner;
    const reason = e.dimensions?.counterparty_plausibility?.explanation || e.why_they_would_do_it;
    if (reason) card.append(node('p', 'Why it may help them: ' + customerText(reason)));
    const change = row.revision_evidence || {};
    if (change.new_historical_fit) card.append(node('p', 'Similar past deals: ' + change.new_historical_fit));
    const before = change.partner_mean_before, after = change.partner_mean_after;
    if (Number.isFinite(before) && Number.isFinite(after) && before < 0 && after > before
        && Array.isArray(change.partner_comparison_weeks)) {
      const loss = after < 0
        ? ' Their lineup still projects to lose ' + displayPoints(-after) + ' points per week compared with keeping their roster.'
        : ' The projected loss is removed in the compared weeks.';
      card.append(node('p', 'Compared with your original offer, their projected lineup improves by '
        + displayPoints(after - before) + ' points per week.' + loss));
    }
    if (row.personal_preference_matches?.avoid_received?.length) card.append(node('p', 'Includes an asset you prefer to avoid.', 'tw-risk-summary'));
    const cost = d.main_cost || e.major_drawback;
    if (cost) card.append(node('p', 'Your cost or risk: ' + customerText(cost), 'tw-drawback'));
    card.append(node('p', valuationSummary(e), 'tw-offer-market'));
    const evidence = node('div');
    if (adjustment?.explanation) evidence.append(node('p', customerText(adjustment.explanation)));
    if (d.partner_summary && d.partner_summary !== reason) evidence.append(node('p', customerText(d.partner_summary)));
    const ownReserve = e.dimensions?.strategic_fit?.active?.reserve_quality;
    if (ownReserve?.material_loss && typeof ownReserve.mean_weekly_delta === 'number') {
      evidence.append(node('p', 'Your eligible backup production changes by ' + displayPoints(ownReserve.mean_weekly_delta) + ' projected points per supported week.'));
    }
    if (Array.isArray(change.partner_comparison_weeks)) {
      evidence.append(node('p', `Their projected change per week versus keeping their roster: ${displayPoints(change.partner_mean_before)} with your original offer and ${displayPoints(change.partner_mean_after)} with this revision. Compared weeks ${change.partner_comparison_weeks.join(', ')}.`));
    }
    evidence.append(assessedGauge(e, false), capitalDisclosure(e.draft_capital_record, false));
    evidence.append(node('small', 'A supported fit does not establish that the other manager will accept.'));
    card.append(disclosure('Revision evidence', evidence));
    return card;
  }
  function rememberPreview(row, context) {
    session.originalProposal = {sent: [...selected.sent], received: [...selected.received], partner: partner()};
    session.previewProposal = {...row.proposal, preview_presentation: recordedPresentation(row), preview_context: context, preview_balance_adjustment: row.balance_adjustment || row.proposal.preview_balance_adjustment, preview_origin_workflow: row.workflow || row.proposal.preview_origin_workflow || session.originWorkflow};
    persist();
  }
  function previewOffer(row) {
    const conflict = offerConflict(row); if (conflict) return message(conflict, true);
    const adjustment = row.balance_adjustment || row.proposal.preview_balance_adjustment;
    if (adjustment && adjustment.market_generation !== workspace.calculator_generation) {
      session.previewProposal = null; persist();
      return message('Market evidence updated. Your current offer and protections are retained; balance again to preview current totals.', true);
    }
    const original = {sent: [...selected.sent], received: [...selected.received], partner: partner()};
    const context = assessmentContext(row);
    row = {...row, proposal: {...row.proposal, preview_context: context}, evaluation: row.evaluation || context.evaluation, exploration: context.exploration, search_result_type: context.search_result_type, opportunity: row.opportunity || context.opportunity};
    retainAssessment();
    rememberPreview(row, context);
    const out = el('trade-result'); out.hidden = false; out.replaceChildren(node('h3', 'Trade review'));
    delete out.dataset.assessment;
    const names = ids => ids.map(assetName).join(' + ') || 'None';
    const comparison = node('details');
    comparison.append(node('summary', 'Compare with your current draft'));
    comparison.append(node('p', 'Original: ' + names(original.sent) + ' → ' + names(original.received)),
      node('p', 'Alternative: ' + packageText(row.proposal.assets_sent, (row.proposal_presentation || row.proposal.preview_presentation)?.send, Boolean(contextQualification(context, row.proposal))) + ' → ' + packageText(row.proposal.assets_received, (row.proposal_presentation || row.proposal.preview_presentation)?.receive, Boolean(contextQualification(context, row.proposal)))));
    const cost = ids => ids.every(id => asset(id)?.trade_value != null) ? ids.reduce((sum, id) => sum + asset(id).trade_value, 0) : null;
    const oldCost = cost(original.sent), newCost = cost(row.proposal.assets_sent);
    if (!contextQualification(context, row.proposal) && original.sent.length && (adjustment || oldCost != null && newCost != null)) comparison.append(node('p', 'Outgoing Market cost: ' + (adjustment ? balanceMarketDisplay(adjustment, 'original').sent : displayMarket(oldCost)) + ' → ' + (adjustment ? balanceMarketDisplay(adjustment, 'suggested').sent : displayMarket(newCost))));
    if (adjustment) {
      for (const [heading, name] of [['Original', 'original'], ['Suggested', 'suggested']]) {
        const shown = balanceMarketDisplay(adjustment, name);
        comparison.append(node('p', `${heading} Market: ${shown.sent} sent / ${shown.received} received · Gap ${shown.gap}`));
      }
      comparison.append(node('p', adjustment.reason), node('small', adjustment.meaning));
    }
    out.append(offerCard(row, true));
    out.append(comparison);
    contextNotice(out, context, row.proposal);
    const adopt = node('button', 'Use this offer in my draft'); adopt.type = 'button'; adopt.onclick = () => openOffer(row);
    const keep = node('button', lastOffers ? 'Back to offers' : 'Back to your draft'); keep.type = 'button'; keep.disabled = busy; keep.onclick = () => { session.previewProposal = null; persist(); if (lastOffers) showOffers(lastOffers, lastOffersIsBalance, displayedSearch); else if (session.currentAssessment) showEvaluation(session.currentAssessment.evaluation, session.currentAssessment.opportunity, session.currentAssessment); else message('Original proposal kept.'); };
    out.append(adopt, keep); focusResult();
  }
  function balanceMarketDisplay(balance, name) {
    const m = balance[name] || {}, compatible = Boolean(balance.market_generation) && balance.market_generation === workspace.calculator_generation;
    const full = compatible && [m.sent?.total, m.received?.total, m.absolute_gap].every(value => typeof value === 'number' && Number.isFinite(value)) && m.availability !== 'partial' && m.availability !== 'unavailable';
    const shown = balance.display?.[name] || {};
    const side = name => !compatible ? 'Comparison needs matching Market prices' : m[name]?.total != null ? shown[name] ?? displayMarket(m[name].total) : m[name]?.known_subtotal != null ? 'Incomplete · known subtotal ' + displayMarket(m[name].known_subtotal) : 'Unavailable';
    return {sent: side('sent'), received: side('received'), gap: full ? shown.gap ?? displayMarket(m.absolute_gap) : 'Unavailable · incomplete comparison'};
  }
  function balanceOfferCard(row, preview, context) {
    const e = row.evaluation || row.proposal.preview_assessment || {}, balance = row.balance_adjustment || row.proposal.preview_balance_adjustment;
    const card = node('article', null, 'tw-offer tw-balance-offer');
    card.append(node('h3', (balance?.valuation_context?.startsWith('Custom') ? 'Personal valuation' : 'Market') + ' adjustment · preview'));
    const retained = Boolean(contextQualification(context, row.proposal)), decision = decisionPresentation(e);
    const packageLabel = (ids, presented) => packageText(ids, presented, retained);
    card.append(node('p', 'You send: ' + packageLabel(row.proposal.assets_sent, (row.proposal_presentation || row.proposal.preview_presentation)?.send), 'tw-offer-package'),
      node('p', 'You receive: ' + packageLabel(row.proposal.assets_received, (row.proposal_presentation || row.proposal.preview_presentation)?.receive), 'tw-offer-package'));
    const shown = balanceMarketDisplay(balance, 'suggested');
    card.append(node('p', `${balance?.valuation_context?.startsWith('Custom') ? 'Your personal valuation' : 'Current Market'}: You send ${shown.sent} / You receive ${shown.received}. Difference: ${shown.gap}.`, 'tw-offer-market'));
    if (balance.strategic_caution) card.append(node('p', 'Price adjustment only. A better deal for both teams is unconfirmed.', 'tw-drawback'));
    const original = preview ? session.originalProposal || selected : selected;
    const changes = (before, after, side) => {
      const names = ids => ids.slice(0, 2).map(assetName).join(' + ') + (ids.length > 2 ? ' + ' + (ids.length - 2) + ' more' : '');
      const added = after.filter(id => !before.includes(id)), removed = before.filter(id => !after.includes(id));
      return [added.length ? 'Add ' + names(added) + ' to ' + side : '', removed.length ? 'Remove ' + names(removed) + ' from ' + side : ''].filter(Boolean).join('; ');
    };
    card.append(node('p', [changes(original.sent, row.proposal.assets_sent, 'your outgoing package'), changes(original.received, row.proposal.assets_received, 'the assets you receive')].filter(Boolean).join('; '), 'tw-adjustment'));

    if (context.exploration) card.append(node('p', 'Exploratory only · not a recommendation', 'tw-drawback'));
    card.append(node('p', (retained ? 'Saved decision: ' : e.personalization?.mode === 'custom' ? 'Trade decision using your Custom prices: ' : 'Trade decision: ') + verdictLabel(finalVerdict(e))));
    if (decision.qualification) card.append(node('p', customerText(decision.qualification), 'tw-verdict-qualification'));
    appendNegotiation(card, e, decision, retained);
    appendDecisionSummary(card, decision);
    card.append(capitalDisclosure(context?.draft_capital_record || e.draft_capital_record, retained));
    const unfavorable = ['REJECT', 'NOT WORTH IT'].includes(e.recommendation);
    const reason = unfavorable ? 'Closer current Market terms do not make this a recommended trade.' : decision.lineup?.explanation || e.why_you_would_do_it || 'Market balance is separate from strategic fit; no supported positive roster case is established.';
    card.append(node('p', 'Why consider: ' + reason),
      node('p', 'Major drawback: ' + customerText(decision.main_cost || e.major_drawback || 'A supported main cost is unavailable; reevaluate before deciding.'), 'tw-drawback'));
    if (decision.limitation) card.append(node('p', 'Evidence limit: ' + decision.limitation, 'tw-drawback'));
    if (retained) card.append(node('p', 'Prior benefits and drawbacks are not current conclusions. Reevaluate after adoption.', 'tw-drawback'));
    for (const id of [...row.proposal.assets_sent, ...row.proposal.assets_received]) { const protection = lockDetail(id); if (protection) card.append(protection); }
    if (!preview) {
      const button = node('button', 'Preview adjustment', 'tw-next-action primary'); button.type = 'button'; button.onclick = () => previewOffer(row); card.append(button);
    }
    const detail = node('details'); detail.append(node('summary', 'Why this offer · evidence and risks'));
    detail.append(node('p', balance.reason), node('p', balance.meaning), node('p', 'Counterparty: ' + (decision.partner_summary || e.counterparty_summary || e.why_they_would_do_it || 'Supported partner context unavailable.')));
    if (e.explanation_html) {
      const parsed = parsedExplanation(e);
      for (const evidence of parsed.querySelectorAll('.dtos-explanation > .tw-lineup-warning, .dtos-explanation > .tw-lineup-details')) card.append(evidence);
      detail.append(...parsed.body.childNodes);
    } else {
      for (const text of [decision.summary || e.why_you_would_do_it, e.dominant_reason, ...(e.major_risks || []), ...(e.major_limitations || [])]) if (text) detail.append(node('p', text));
      appendLineupComparisons(detail, e, decision.lineup_comparisons, 'Your team', true);
      appendLineupComparisons(detail, e, decision.partner_lineup_comparisons, 'Their team', true);
    }
    card.append(detail, node('small', 'Current values, not trade-date grades. Preview before adopting.'));
    addComparisonControl(card, row, context);
    return card;
  }
  function disclosure(title, body, className = '') {
    const detail = node('details', null, className); detail.append(node('summary', title));
    if (body) detail.append(body); return detail;
  }
  function capitalDisclosure(record, retained) {
    return disclosure('Draft capital · picks before and after',
      window.DTOSOfferComparison.capitalView(record, node, comparisonScope(), retained), 'tw-capital-disclosure');
  }
  function customerText(value) {
    return window.DTOSOfferComparison?.customerText?.(value) ?? String(value || '');
  }

  function evidenceLabel(value) {
    if (typeof value !== 'string') return '';
    const label = value.trim().replaceAll('_', ' ');
    return ({
      'competitive window': 'when this team can compete',
      'asset longevity': 'how long these assets may retain value',
      liquidity: 'how easy these assets may be to trade',
      'cut cost': 'who this team might need to drop',
      'limited manager history': 'too few past results for this manager',
      'low confidence pick range': 'the expected draft-slot range is uncertain',
    })[label.toLowerCase()] || customerText(label);
  }

  function recordedPresentation(row) {
    const supplied = row.proposal_presentation || row.proposal?.preview_presentation;
    if (!supplied || typeof supplied !== 'object') return null;
    return boundedEvidence(Object.fromEntries(['send', 'receive'].map(side => [side,
      Array.isArray(supplied[side]) ? supplied[side].slice(0, 32).filter(item => item && typeof item.asset_id === 'string' && item.asset_id.length <= 256).map(item => Object.fromEntries(
        ['asset_id', 'label', 'kind', 'year', 'round', 'original_franchise', 'original_franchise_name', 'current_owner', 'exact_slot', 'pick_tier_label', 'pick_price_label', 'market_value', 'personal_value'].filter(key => Object.hasOwn(item, key)).map(key => [key, item[key]]))) : []])));
  }
  function packageText(ids, presented, retained = false) {
    return ids.map(id => {
      const original = presented?.find(row => row.asset_id === id), current = retained ? null : asset(id);
      const name = original?.label || (current ? label(current) : 'Asset name not recorded');
      if (original?.kind === 'pick' && Object.hasOwn(original, 'original_franchise_name')) {
        return [name + ' · original franchise: ' + (original.original_franchise_name || 'Name not recorded'),
          original.exact_slot, original.pick_tier_label, original.pick_price_label].filter(Boolean).join(' · ');
      }
      if (retained) {
        if (original?.kind !== 'pick') return name;
        return name + ' · ' + (original.year || 'Year not recorded') + ' round ' + (original.round || 'not recorded')
          + (original.pick_tier_label || original.exact_slot ? ' · At assessment: ' + [original.exact_slot, original.pick_tier_label, original.pick_price_label].filter(Boolean).join(' · ') : '');
      }
      if (current?.kind !== 'pick') return name;
      const origin = franchiseName(current.original_roster_id);
      const captured = original?.pick_tier_label ? original : current;
      return [name + ' · original franchise: ' + origin,
        captured.exact_slot, captured.pick_tier_label, captured.pick_price_label].filter(Boolean).join(' · ');
    }).join(' + ') || 'None';
  }
  function valuationSummary(e) {
    const personal = e.personalization?.mode === 'custom', value = personal ? e.personal_value_evidence : e.market_evidence;
    const side = key => value?.[key]?.total != null ? displayMarket(value[key].total)
      : value?.[key]?.known_subtotal != null ? displayMarket(value[key].known_subtotal) + ' known subtotal' : 'Unknown';
    const method = e.personalization?.method === 'personal-relative-priced-order-v1' ? 'Relative priced order'
      : e.personalization?.method === 'personal-current-market-slot-curve-v1' ? 'Absolute slot' : 'method not recorded';
    return (personal ? 'Your Custom values · ' + method : 'Neutral Market') + ': ' + side('sent') + ' sent / ' + side('received') + ' received';
  }
  function lineupReason(reason) {
    return ({
      incompatible: 'Projected lineups don’t match this assessment.',
      missing_context: 'Projection source details are missing.',
      missing_week: 'No projected lineups were recorded.',
      missing_before: 'The projected lineup before the trade is missing or couldn’t be verified.',
      missing_after: 'The projected lineup after the trade is missing or couldn’t be verified.',
      missing_both: 'Neither projected lineup could be verified.',
      unverified_change: 'The before-and-after point difference couldn’t be verified.',
    })[reason];
  }
  function appendCurrentLineupSummary(card, decision, selectedWeek) {
    const effects = node('div', null, 'tw-offer-effects'); effects.setAttribute('aria-label', 'Projected lineup effects');
    const timing = decision.lineup_timing || {};
    const reasons = new Map(), earlier = [];
    for (const [side, title] of [['active', 'Your team'], ['partner', 'Their team']]) {
      const period = (side === 'active' ? decision.lineup_comparisons : decision.partner_lineup_comparisons)?.current_week;
      const verified = period && ['supported', 'provisional'].includes(period.state) && typeof period.delta === 'number' && Number.isFinite(period.delta);
      const status = timing.sides?.[side];
      const week = period?.weeks?.length ? 'Week ' + period.weeks.join(', ') : status?.week ? 'Week ' + status.week
        : !status && selectedWeek ? 'Week ' + selectedWeek : status ? 'First week assessed' : 'Selected week';
      const text = verified ? week + ': ' + (period.delta > 0 ? '+' : '') + displayPoints(period.delta) + ' projected points' + (period.state === 'provisional' ? ' · needs confirmation' : '')
        : status?.state === 'closed' || status?.state === 'no_week' ? 'No actionable lineup week was established.'
        : week + ': ' + ((status && lineupReason(decision.remaining_lineup_points?.sides?.[side]?.selected_reason))
          || 'projected lineup change could not be verified.');
      const row = node('p');
      row.append(node('b', title + ': '));
      if (verified) {
        const amount = (period.delta > 0 ? '+' : '') + displayPoints(period.delta);
        row.append(node('span', week + ': '), node('strong', amount, period.delta > 0 ? 'tw-up' : period.delta < 0 ? 'tw-down' : ''),
          node('span', ' projected points' + (period.state === 'provisional' ? ' · needs confirmation' : '')));
      } else row.append(document.createTextNode(text));
      effects.append(row);
      if (status?.reason) reasons.set(status.reason, reasons.has(status.reason) ? null : title);
      if (typeof status?.earlier_context_delta === 'number')
        earlier.push(title + ' ' + displayPoints(status.earlier_context_delta) + ' projected points');
    }
    card.append(effects);
    for (const [reason, team] of reasons)
      card.append(node('small', (team ? team + ' · ' : '') + reason, 'tw-timing-note'));
    if (earlier.length) card.append(disclosure('Week ' + timing.source_week + ' · earlier scenario only',
      node('p', earlier.join(' · ') + '. These points are outside the verdict’s lineup window.')));
  }
  function availabilityCautions(e) {
    if (!e.explanation_html) return [];
    return [...new Set(Array.from(parsedExplanation(e).querySelectorAll('.dtos-explanation > .tw-lineup-warning')).map(p => p.textContent.trim()).filter(Boolean))];
  }
  function offerCard(row, preview = false, grouped = false) {
    const context = assessmentContext(row), retained = Boolean(contextQualification(context, row.proposal));
    assessedOfferContexts.set(row, context);
    const assessment = row.evaluation || row.proposal.preview_assessment || {};
    const terms = row.offer_comparison || context?.evaluation?.offer_comparison;
    const e = terms ? {...assessment, offer_comparison: terms} : assessment, decision = decisionPresentation(e);
    const balance = row.balance_adjustment || row.proposal.preview_balance_adjustment;
    if (balance && preview) {
      const review = balanceOfferCard(row, preview, context);
      review.prepend(evaluationOverview(e, row.proposal, row.proposal_presentation || row.proposal.preview_presentation, retained));
      for (const capital of review.querySelectorAll(':scope > .tw-draft-capital')) capital.replaceWith(disclosure('Draft capital · picks before and after', capital));
      return review;
    }
    const card = node('article', null, preview ? 'tw-offer tw-offer-review' : 'tw-offer tw-offer-summary');
    if (['REJECT', 'NOT WORTH IT', 'NOT EXECUTABLE'].includes(finalVerdict(e))) card.dataset.outcome = 'declined';
    else if (!row.exploration && !retained && !balance && qualifiedOffer(row)) card.dataset.outcome = 'qualified';
    if (row.exploration) card.append(node('p', e.package_adjustment?.partner?.counterparty_direction_unconfirmed
      ? 'It’s unclear how this helps the other team.' : 'Exploratory only · not a recommendation', 'tw-drawback'));
    if (retained) card.append(node('p', 'Retained assessment · NOT REVALIDATED', 'tw-drawback'));
    const partnerTeam = team(row.proposal.partner_roster_id);
    const partnerName = context.identity?.counterparty || (retained ? 'Recorded franchise name unavailable' : partnerTeam?.team_name || 'the selected partner');
    const partnerHeading = node('h3', null, 'tw-offer-partner');
    if (!retained && partnerTeam) partnerHeading.append(teamPortrait(partnerTeam));
    partnerHeading.append(node('span', partnerName));
    card.append(partnerHeading);
    if (balance && !preview) card.append(node('p', verdictLabel(finalVerdict(e)), 'tw-offer-verdict'));
    if (preview) card.append(evaluationOverview(e, row.proposal, row.proposal_presentation || row.proposal.preview_presentation, retained,
      retained || session.originWorkflow !== 'trade_for' ? null : betterOfferControl(e, row.proposal, context),
      retained ? null : betterOfferControl(e, row.proposal, context, true)));
    const lead = node('section', null, 'tw-decision-lead');
    if (!preview && !balance) {
      // Keep the compact decision and the existing Review action in one
      // reading sequence. Exact packages and qualifications still follow.
      appendTradeDecision(lead, e, decision, {compact: true, retained});
      card.append(lead);
    }
    if (!preview) {
      const facts = row.proposal_presentation || row.proposal.preview_presentation;
      for (const [title, ids, rows] of [['You send: ',row.proposal.assets_sent,facts?.send],['You receive: ',row.proposal.assets_received,facts?.receive]]) {
        const line = node('p', null, 'tw-offer-package');
        ids.forEach((id, i) => {
          if (i) line.append(' + ');
          line.append(portrait(asset(id)));
          if (!i) line.append(title);
          line.append(node('b', packageText([id], rows, retained)));
        });
        card.append(line);
      }
      if (!balance) {
        const scale = assessedGauge(e, retained);
        scale.classList.add('tw-mini-gauge');
        lead.querySelector('.tw-offer-market').after(scale);
      }
    }
    if (decision.qualification) card.append(node('p', customerText(decision.qualification), 'tw-verdict-qualification'));
    const reason = decision.decisive_reason || decision.summary || e.why_you_would_do_it || e.dominant_reason;
    if (reason && !preview) lead.append(node('p', 'Why: ' + customerText(reason), 'tw-offer-reason'));
    const historyFit = !retained && e.dimensions?.league_partner_context?.package_history_match;
    if (!preview && historyFit) lead.append(node('p', 'Similar past deals: ' + historyFit));
    const mainCost = decision.main_cost || e.major_drawback || e.major_risks?.join('; ').replaceAll('_', ' ')
      || e.major_limitations?.join('; ').replaceAll('_', ' ') || 'The principal cost is not established in this assessment.';
    if (!preview || !(decision.main_cost || e.major_drawback)) {
      // One primary risk on the compact card. Full original costs remain in Review.
      const caution = !preview && !balance && !row.exploration && e.generated_trade_eligible === true
        ? e.decision_depth?.strategy?.lead : null;
      const risk = typeof caution === 'string' && caution ? caution : customerText(mainCost);
      lead.append(node('p', 'Main cost or risk: ' + risk, 'tw-drawback'));
    }
    const cautions = availabilityCautions(e);
    let reviewHint;
    if (cautions.length) {
      const material = cautions.filter(line => /\b(?:OUT|IR|PUP|SUSPENDED|INACTIVE|RETIRED)\b|Bye \/ no scheduled game/.test(line)).filter(line => {
        const name = line.match(/: (.*?) — /)?.[1], state = line.match(/\b(?:OUT|IR|PUP|SUSPENDED|INACTIVE|RETIRED)\b/)?.[0];
        return !(name && state && mainCost.includes(name) && mainCost.includes(state));
      }).map(line => line.replace(/ · Season (\d+) · Week (\d+): /, ' · week $2: '));
      // Keep specific availability changes above Review. A generic count describes the action itself.
      if (terms && !preview && !balance && !material.length) {
        reviewHint = node('small', cautions.length + ' player caution' + (cautions.length === 1 ? '' : 's') + ' in Review trade.', 'tw-risk-summary');
      } else lead.append(node('p', 'Availability and depth: ' + cautions.length + ' player-specific caution' + (cautions.length === 1 ? '' : 's') + '. ' + material.join(' ') + ' Full player details in Review trade.', 'tw-risk-summary'));
    }
    if (!preview && balance) appendCurrentLineupSummary(lead, decision);
    const balanceShown = balance ? balanceMarketDisplay(balance, 'suggested') : null;
    if (preview || balance) {
      lead.append(node('p', balanceShown ? (balance.valuation_context?.startsWith('Custom') ? 'Your personal valuation' : 'Current Market') + ': You send ' + balanceShown.sent + ' / You receive ' + balanceShown.received + '. Difference: ' + balanceShown.gap + '.' : valuationSummary(e), 'tw-offer-market'));
      card.append(lead);
    }
    window.DTOSOfferComparison.acquisitionView(card, context?.acquisition_comparison, node, displayMarket, retained, !preview);
    const matches = row.personal_preference_matches;
    if (matches?.avoid_received?.length) card.append(node('p', 'Includes an asset you prefer to avoid.', 'tw-drawback'));
    if (!preview) {
      const review = node('button', 'Review trade', 'tw-next-action primary'); review.type = 'button'; review.onclick = () => previewOffer(row); card.append(review);
      if (reviewHint) card.append(reviewHint);
      const secondary = node('div', null, 'tw-offer-secondary'); addComparisonControl(secondary, row, context); card.append(secondary);
      return card;
    }
    const teams = node('section', null, 'tw-team-summary'); teams.setAttribute('aria-label', 'Both teams');
    for (const [side, title] of [['active', 'Your team'], ['partner', 'Their team']]) {
      const section = node('section'); section.append(node('h4', title));
      const explanation = side === 'active' ? decision.summary || e.why_you_would_do_it : decision.partner_summary || e.counterparty_summary || e.why_they_would_do_it;
      section.append(node('p', customerText(explanation || 'A supported team-specific explanation is not available.')));
      if (side === 'partner') section.append(node('small', 'Their fit is an evidence-based inference, not a statement of the manager’s intent.'));
      teams.append(section);
    }
    if (decision.decision_conditions) card.append(node('p', decision.decision_conditions, 'tw-decision-conditions'));
    card.append(node('p', 'Partner fit is an inference, not evidence that the manager will accept.', 'tw-fit-qualification'));
    card.append(disclosure('Why this may fit each team', teams, 'tw-team-fit-details'));
    const depth = node('div');
    for (const line of cautions) depth.append(node('p', line, 'tw-lineup-warning'));
    for (const [side, title] of [['active', 'Your team'], ['partner', 'Their team']]) {
      const summary = side === 'active' ? decision.your_side_summary : decision.their_side_summary;
      const lines = (summary || '').split('\n').filter(line => /reserve|replacement|depth/i.test(line));
      const section = node('section'); section.append(node('h5', title));
      for (const line of [...new Set(lines)]) section.append(node('p', line));
      if (!lines.length) section.append(node('p', 'Replacement-depth effects are not established in this assessment.'));
      const spots = e.dimensions?.strategic_fit?.[side]?.roster_capacity?.additional_spots_to_resolve;
      section.append(node('p', typeof spots === 'number' && Number.isFinite(spots) ? 'Additional roster spots needed: ' + spots + '. No cut is assumed.' : 'Roster-space consequences are unknown.')); depth.append(section);
    }
    card.append(disclosure('Availability, depth and roster space' + (cautions.length ? ' · ' + cautions.length + ' cautions' : ''), depth, 'tw-depth-details'));
    card.append(capitalDisclosure(context?.draft_capital_record || e.draft_capital_record, retained));
    appendPartnerHistory(card, context);
    const sources = node('div');
    if (retained && !e.explanation_html) appendRecordedLineups(card, context);
    if (e.explanation_html) {
      const parsed = parsedExplanation(e), explanation = parsed.querySelector('.dtos-explanation');
      explanation?.querySelector('.tw-decision-market .tw-market-bar')?.remove();
      // Move the already-admitted slot view once; no new optimization or request.
      for (const detail of parsed.querySelectorAll('.dtos-explanation > .tw-lineup-details')) card.append(detail);
      for (const warning of parsed.querySelectorAll('.dtos-explanation > .tw-lineup-warning')) warning.remove();
      // The concise summary above is the primary presentation. The exact
      // evaluator explanation remains available once under calculations.
      if (explanation) sources.append(explanation); else sources.append(...parsed.body.childNodes);
    } else {
      appendLineupComparisons(sources, e, decision.lineup_comparisons, 'Your team', retained);
      appendLineupComparisons(sources, e, decision.partner_lineup_comparisons, 'Their team', retained);
      for (const [key, dim] of Object.entries(e.dimensions || {})) if (dim?.assessment) sources.append(node('p', (dim.label || key.replaceAll('_', ' ')) + ': ' + dim.assessment), node('small', key === 'counterparty_plausibility' && decision.lineup_rationale_verified?.partner === false ? decision.partner_summary : dim.explanation));
      for (const reason of [...(e.major_risks || []), ...(e.major_limitations || [])].map(evidenceLabel).filter(Boolean)) sources.append(node('p', reason));
    }
    if (decision.evidence_next_action) sources.append(node('p', decision.evidence_next_action));
    card.append(disclosure('Calculations and sources', sources, 'tw-offer-sources'));
    const actions = node('div', null, 'tw-review-actions'); addComparisonControl(actions, row, context);
    addComparisonControl(actions, row, context, true);
    addComparisonControl(actions, row, context, true, true);
    for (const id of [...row.proposal.assets_sent, ...row.proposal.assets_received]) { const protection = lockDetail(id); if (protection) actions.append(protection); }
    card.append(actions);
    if (!grouped && row.variants?.length) {
      const variants = node('div'); for (const variant of row.variants) variants.append(offerCard(variant)); card.append(disclosure('Related package options', variants));
    }
    return card;
  }
  function explainSearch(body, out) {
    const info = body.search_guidance;
    if (!info || body.search_completed === false) return;
    const panel = node('section', null, 'tw-search-guidance');
    panel.setAttribute('aria-label', 'What to do next');
    if (info.status === 'incomplete') panel.append(node('strong', 'Too little information to decide'));
    if (body.quiet_state) panel.append(node('p', customerText(body.quiet_state)));
    const example = info.example;
    if (example && !body.results?.length && example.recommendation === false) {
      const names = ids => ids.map(id => assetName(id)).join(' + ');
      const other = team(example.partner)?.team_name || 'The other team';
      const detail = node('details', null, 'tw-search-example');
      panel.append(node('span', 'Rejected example · do not send', 'tw-excluded'));
      detail.append(node('summary', 'Why a projected upgrade fell short'),
        node('p', 'Do not send as shown. Give ' + names(example.sent) + ' for ' + names(example.received) + '.'),
        node('p', 'You gain ' + example.active_weekly.toFixed(2) + ' projected points per week. ' +
          other + ' would lose ' + Math.abs(example.partner_weekly).toFixed(2) + '.'),
        node('p', 'Try a starter they can use before adding picks. Recheck both lineups. Hold if that erases your gain.'));
      panel.append(detail);
    }
    const sides = info.space_sides || {};
    if (sides.active || sides.partner) {
      const line = [sides.active && 'Your team in ' + sides.active, sides.partner && 'the other team in ' + sides.partner].filter(Boolean);
      panel.append(node('p', 'Who needs space? ' + line.join(' · ') + (line.length > 1 ? '. Both can need space in the same offer.' : '.')));
      if (sides.active) {
        const planner = node('a', 'Plan roster space', 'ds-action');
        planner.href = '/front-offices/roster-space';
        const link = node('p');
        link.append(planner);
        panel.append(link);
      }
    }
    if (info.hold) {
      const n = info.hold.count;
      panel.append(node('strong', 'Holding is better in ' + n + ' of the ' + info.evaluated + (info.evaluated === 1 ? ' offer checked' : ' offers checked')),
        node('p', info.hold.explanation));
    }
    if (info.evaluated) {
      const counts = node('div');
      for (const item of info.limits) counts.append(node('p', item.count + ' · ' + item.reason));
      counts.append(node('small', 'Each offer counts once here. An offer can have other drawbacks. Only the packages checked in this search are covered.'));
      panel.append(disclosure('How the ' + info.evaluated + (info.evaluated === 1 ? ' offer was' : ' offers were') + ' assessed', counts));
    }
    out.append(panel);
  }

  // Compare only one exact pick substitution with all other terms held fixed.
  // Saved or partial records must never borrow a pick label from today's roster.
  function pickChoice(original, variant) {
    if (!qualifiedOffer(original) || !qualifiedOffer(variant)) return null;
    const a = original.proposal, b = variant.proposal;
    if (a.partner_roster_id !== b.partner_roster_id || a.active_roster_id !== b.active_roster_id) return null;
    const changed = [];
    for (const [key, side] of [['assets_sent', 'send'], ['assets_received', 'receive']]) {
      for (const [row, other] of [[original, b], [variant, a]]) {
        for (const id of row.proposal[key]) if (!other[key].includes(id)) {
          const item = row.proposal_presentation?.[side]?.find(x => x.asset_id === id);
          if (item?.kind !== 'pick' || !item.year || !item.round || !item.label) return null;
          changed.push({row, item, side});
        }
      }
    }
    if (changed.length !== 2 || changed[0].row === changed[1].row || changed[0].side !== changed[1].side) return null;
    const [first, second] = changed.map(x => x.item);
    if (first.year === second.year && first.round === second.round &&
        (!first.original_franchise || !second.original_franchise || first.original_franchise === second.original_franchise)) return null;
    return {first, second, receiving: changed[0].side === 'receive'};
  }

  function pickTradeoff(choice) {
    const {first, second, receiving} = choice;
    const later = Number(first.year) > Number(second.year) ? first : second;
    const earlier = later === first ? second : first;
    const detail = node('div', null, 'tw-pick-choice');
    detail.append(node('strong', (receiving ? 'You receive ' : 'You give up ') + second.label + ' instead of ' + first.label + '.'));
    if (Number(first.year) !== Number(second.year)) {
      detail.append(node('p', (receiving ? 'You' : 'They') + ' can use the ' + earlier.year + ' pick sooner. The ' + later.year +
        ' pick preserves a later draft option' + (Number(later.round) < Number(earlier.round) ? ' in an earlier round.' : '.')));
    }
    if (Number.isFinite(first.market_value) && Number.isFinite(second.market_value))
      detail.append(node('p', 'Neutral Market for the pick only · ' + displayMarket(first.market_value) + ' → ' + displayMarket(second.market_value)
        + (receiving ? ' paid by them.' : ' paid by you.')));
    detail.append(node('small', 'Same players on both sides. Picks add no projected lineup points.'));
    return detail;
  }

  function searchDetails(body, out) {
    if (body.zero_result_guidance?.analysis_goal?.selection_required || body.search_guidance?.limits?.some(item => item.kind === 'goal')) strategyAction(out, 'Choose temporary analysis goal');
    if (body.other_trade_ideas?.length) {
      const section = node('section'); section.setAttribute('aria-label', 'Other trade ideas');
      section.append(node('h3', 'Other trade ideas'), node('p', 'These change your requested incoming target. Your original trade stays intact unless you explicitly preview and adopt one.'));
      for (const row of body.other_trade_ideas) section.append(offerCard(row));
      out.append(section);
    }
    if (body.exploratory_results?.length) {
      const section = node('section'); section.setAttribute('aria-label', 'Supported alternatives · not recommended');
      section.append(node('h3', 'Supported alternatives · not recommended'), node('p', 'Do not send these offers as shown. Review the drawback before testing different terms.'));
      for (const row of body.exploratory_results) section.append(offerCard(row));
      out.append(section);
    }

    const assessedBlocker = body.near_misses?.find(row => row.proposal && row.evaluation && (row.blocking_asset_ids?.length || row.conflict_explanation));
    const blocker = body.blocking_asset_ids?.length || body.conflict_explanation || body.smallest_optional_relaxation ? body : assessedBlocker;
    if (blocker) {
      const conflict = node('section', null, 'tw-conflict');
      conflict.append(node('h4', blocker === body ? 'What’s preventing this offer' : 'Why this package fell short'));
      for (const id of blocker.blocking_asset_ids || []) conflict.append(node('p', 'Blocking asset: ' + assetName(id)));
      if (blocker.conflict_explanation) conflict.append(node('p', blocker.conflict_explanation));
      else if (blocker.blocking_asset_ids?.length) conflict.append(node('p', 'These exact locks conflict with the required trade objective.'));
      if (blocker.smallest_optional_relaxation) conflict.append(node('p', 'Optional change: ' + blocker.smallest_optional_relaxation));
      conflict.append(node('small', 'Your locks and original proposal remain unchanged.'));
      out.append(conflict);
    }
    if (body.near_misses?.length) {
      const detail = node('details', null, 'tw-near-misses'); detail.append(node('summary', 'Other evaluated offers · not recommended'));
      detail.append(node('p', 'Do not send these offers as shown. A suggested change still needs a fresh evaluation.'));
      for (const row of body.near_misses) {
        const p = row.proposal;
        if (!p || !row.evaluation) continue; // A near miss must be an assessed package.
        const names = (presented, ids) => presented?.length ? presented.map(a => a.label).join(' + ') : (ids || []).map(assetName).join(' + ');
        detail.append(node('p', names(row.proposal_presentation?.send, p.assets_sent) + ' → ' + names(row.proposal_presentation?.receive, p.assets_received)),
          node('p', row.conflict_explanation || row.assessed_cost || ({
            'MISSING REQUIRED EVIDENCE': 'There isn’t enough information to judge this offer.',
            'ANALYSIS GOAL REQUIRED': 'Choose a goal to assess this pick exchange.',
            FILTERED: 'This offer falls outside the requested terms.',
          })[row.blocker_type] || 'This offer didn’t meet the trade checks.'));
        for (const id of row.blocking_asset_ids || []) detail.append(node('p', 'Blocking asset: ' + assetName(id)));
        if (row.smallest_optional_relaxation && !row.assessed_cost) detail.append(node('p', (row.blocker_type === 'MISSING REQUIRED EVIDENCE' ? 'Evidence limit: ' : row.blocker_type === 'ANALYSIS GOAL REQUIRED' ? 'Analysis choice: ' : 'Optional change: ') + row.smallest_optional_relaxation));
        detail.append(node('p', 'Other franchise: ' + (team(p.partner_roster_id)?.team_name || 'selected counterparty')));
        const diagnosed = decisionPresentation(row.evaluation);
        for (const key of ['their_side_summary', 'decision_conditions', 'evidence_next_action']) if (diagnosed[key]) detail.append(node('p', diagnosed[key]));
        if (flow === 'trade_for' && row.evaluation.legal === true) {
          const review = node('button', 'Review trade'); review.type = 'button';
          review.onclick = () => previewOffer(row); detail.append(review);
        }
        if (row.evaluation.explanation_html) {
          const parsed = parsedExplanation(row.evaluation);
          for (const evidence of parsed.querySelectorAll('.dtos-explanation > .tw-lineup-warning, .dtos-explanation > .tw-lineup-details')) detail.append(evidence);
        }
        if (row.evaluation?.decision_context?.strategy?.selection_required) strategyAction(detail);
        if (row.blocker_type === 'MISSING REQUIRED EVIDENCE') {
          const gaps = row.evaluation.evidence_limitations?.blocking_requirements || [];
          const firstWeek = gaps.find(gap => Number.isInteger(gap.week))?.week;
          if (firstWeek) {
            const link = node('a', 'Review Week ' + firstWeek + ' matchup projections');
            link.href = '/matchups?week=' + firstWeek;
            detail.append(link);
          }
          if (row.evaluation?.market_evidence?.availability !== 'full' ||
              gaps.some(gap => gap.cause === 'exchanged_asset_market_price')) {
            const market = node('a', 'Review current Market evidence'); market.href = '/market';
            detail.append(market);
          }
        }
      }
      out.append(detail);
    }
    const gaps = body.search_evidence?.evidence_limitations;
    if (gaps?.assessments) {
      const assessments = n => n + (n === 1 ? ' assessment' : ' assessments');
      const detail = node('details'); detail.append(node('summary', `Why ${assessments(gaps.assessments)} needed more evidence`));
      const labels = {exchanged_asset_market_price: 'Compatible Market prices for exchanged assets', projection_context: 'Matching league, week, scoring and publication', current_week_lineup: 'Current-week legal lineup evidence', future_week_lineup: 'Future-week legal lineup evidence', projection_horizon: 'Supported weekly horizon', future_capital_qualification: 'Exact future-capital evidence', future_capital_tradeoff: 'Future-capital strategy trade-off'};
      for (const [cause, count] of Object.entries(gaps.blocking_requirement_counts || {})) detail.append(node('p', `${labels[cause] || 'Other recorded evidence requirement'}: ${assessments(count)}.`));
      if (gaps.unknown_cause_count) detail.append(node('p', `Specific cause not established: ${assessments(gaps.unknown_cause_count)}.`));
      detail.append(node('small', 'Categories overlap. These are recorded evaluation gaps, not proof that Sleeper lacks the data. Availability, reserve and manager-history qualifications are recorded separately; changing a pick cannot supply missing projections.'));
      out.append(detail);
    }
    const searched = body.search_evidence;
    if (searched) {
      const detail = node('details'); detail.append(node('summary', 'What this search checked'));
      for (const [key, label] of [['constructed', 'Packages considered'], ['full_evaluations', 'Fully evaluated offers'], ['projection_weeks_read', 'Projection weeks used']]) {
        if (Number.isInteger(searched[key])) detail.append(node('p', label + ': ' + searched[key]));
      }
      if (searched.repair_stop_reason === 'CONSTRUCTIONS_EXHAUSTED') {
        detail.append(node('p', 'The search tried all packages it could build within the selected terms.'));
      }
      if (searched.budget_reached) detail.append(node('p', 'This search reached its limit before checking every possible offer.'));
      out.append(detail);
    }
  }
  const expandedTradeIdeas = new WeakMap();
  function appendRankedOffers(out, rows, originalOrder = rows) {
    if (!rows.length) return;
    if (!expandedTradeIdeas.has(originalOrder)) expandedTradeIdeas.set(originalOrder, new Set());
    const expanded = expandedTradeIdeas.get(originalOrder);
    const groups = new Map();
    // A buyer's ranked returns may also be nested variants. Keep the
    // original rank, and preserve distinct years, rounds and original clubs.
    const exact = ({proposal: p}) => JSON.stringify([p.active_roster_id, p.partner_roster_id,
      [...p.assets_sent].sort(), [...p.assets_received].sort()]);
    const listed = new Set(rows.map(exact));
    rows.forEach((row, index) => {
      const key = window.DTOSOfferComparison.tradeIdeaKey(row, id => asset(id)?.kind);
      const entries = groups.get(key) || [];
      const rank = originalOrder.indexOf(row) + 1 || index + 1;
      entries.push({row, rank, variant: 0});
      for (const [variant, related] of (row.variants || []).entries()) {
        const id = exact(related);
        if (listed.has(id)) continue;
        listed.add(id);
        entries.push({row: related, rank, variant: variant + 1});
      }
      groups.set(key, entries);
    });
    const view = ({row, rank, variant}) => {
      const card = offerCard(row, false, true);
      card.prepend(node('small', 'Search rank ' + rank + (variant ? ' · Variant ' + variant : ''), 'tw-result-rank'));
      return card;
    };
    for (const [key, entries] of groups) {
      const first = view(entries[0]);
      if (entries.length > 1) {
        const choice = entries.slice(1).map(entry => pickChoice(entries[0].row, entry.row)).find(Boolean);
        if (choice) {
          const brief = item => item.year + ' Round ' + item.round +
            (choice.first.year === choice.second.year && choice.first.round === choice.second.round
              ? ' · ' + (item.original_franchise_name || 'Original team') + ' #' + item.original_franchise : '');
          first.append(node('p', (choice.receiving ? 'Pick you receive' : 'Pick you send') + ' · ' +
            brief(choice.first) + ' or ' + brief(choice.second), 'tw-pick-options'));
        }
        const related = node('div', null, 'tw-related-offers');
        const detail = disclosure((entries.length - 1) + ' related package ' + (entries.length === 2 ? 'option' : 'options'), related);
        const sync = () => {
          if (!detail.open) { expanded.delete(key); return; }
          expanded.add(key);
          if (!related.childElementCount) for (const entry of entries.slice(1)) {
            const swap = pickChoice(entries[0].row, entry.row);
            if (swap) related.append(pickTradeoff(swap));
            else if (!qualifiedOffer(entry.row)) related.append(node('strong', 'Review only · this alternative did not qualify.'));
            related.append(view(entry));
          }
        };
        detail.open = expanded.has(key);
        if (detail.open) sync();
        detail.addEventListener('toggle', sync);
        first.append(detail);
      }
      out.append(first);
    }
  }
  function showOffers(body, isBalance, search) {
    displayedSearch = search;
    offers(body, isBalance, search);
    if (search) {
      el('recommendation-previous').hidden = true;
      el('trade-result').prepend(searchContext(search));
    }
  }
  function offers(body, isBalance, search) {
    delete el('trade-result').dataset.assessment;
    lastOffers = body; lastOffersIsBalance = isBalance;
    if (isBalance) el('calculator-balance-status').after(el('trade-result'));
    if (flow === 'recommended' && body.workflow === 'recommended') {
      session.recommendedSearch = {context: search, position: body.recommendation_position || '', type: body.recommendation_filter || 'all',
        protections: Array.isArray(body.constraints?.protected_assets) ? protectionFacts(body.constraints.protected_assets) : null,
        count: (body.results || []).length + (body.exploratory_results || []).length,
        offers: [...(body.results || []), ...(body.exploratory_results || [])].slice(0, 8).map(row => assessmentContext(row))};
      persist(); el('recommendation-previous').hidden = true;
      displayedFamilies = [...(body.results || []), ...(body.exploratory_results || [])].map(row => row.family_id);
      searchExhausted = body.has_more === false;
      const out = el('trade-result'); out.hidden = false; out.replaceChildren();
      out.append(node('p', `Search position: ${body.recommendation_position || 'all positions'}. These results belong to this completed search.`));
      appliedProtections(out, session.recommendedSearch.protections);
      const qualified = (body.results || []).filter(qualifiedOffer);
      const relatedOnly = !qualified.length && (body.results || []).some(row => row.variants?.some(qualifiedOffer));
      const other = (body.results || []).filter(row => !qualifiedOffer(row));
      out.append(node('h3', qualified.length ? `Qualified recommendations · ${qualified.length}` : relatedOnly ? 'A related package qualified' : 'No qualified recommendations'));
      if (body.search_guidance) explainSearch(body, out);
      else if (!qualified.length && !relatedOnly) out.append(node('p', customerText(body.quiet_state) || 'No offer is endorsed as Worth Pursuing in this search. Optional or limited offers are shown separately.'));
      appendRankedOffers(out, qualified, body.results);
      if (other.length) {
        const section = node('section', null, 'tw-other-offers'); section.setAttribute('aria-label', 'Other evaluated offers · not qualified');
        section.append(node('h3', relatedOnly ? 'Open the related packages to see the qualified option' : 'Other evaluated offers · not qualified'));
        appendRankedOffers(section, other, body.results);
        out.append(section);
      }
      const bounds = new Set(['BOUNDED_PLAYER_AND_CAPITAL_DISCOVERY', 'NOT_EXHAUSTIVE_DYNASTY_OR_PICK_OPPORTUNITY_SEARCH']);
      if ((body.discovery?.limitations || []).some(reason => bounds.has(reason))) {
        const scope = node('p', 'DTOS explored a limited set of possible offers, not every theoretical trade.', 'tw-discovery-scope');
        scope.setAttribute('role', 'note'); scope.setAttribute('aria-label', 'Discovery coverage'); out.append(scope);
      }
      for (const reason of body.discovery?.limitations || []) if (!bounds.has(reason)) out.append(node('p', reason.replaceAll('_', ' '), 'tw-discovery-scope'));
      searchDetails(body, out);
      return;
    }
    if (flow === 'shop' && body.markets) {
      const out = el('trade-result'); out.hidden = false; out.replaceChildren();
      const refineLink = node('a', 'Refine returns · optional', 'ds-action'); refineLink.href = '#shop-refinements'; out.append(refineLink);
      if (body.search_guidance) explainSearch(body, out);
      else if (!body.markets.length) out.append(node('p', customerText(body.quiet_state) || 'No suitable returns came up for this asset.'));
      for (const limitation of body.shop_preference?.limitations || []) out.append(node('p', limitation));
      for (const market of body.markets) {
        out.append(node('h3', team(market.counterparty_roster_id)?.team_name || 'Counterparty'),
          node('p', market.buyer_rationale?.explanation || 'Review the shared counterparty evidence.'));
        appendRankedOffers(out, market.returns);
      }
      searchDetails(body, out);
      return;
    }
    if (flow === 'trade_for' && body.search_guidance) {
      const out = el('trade-result'); out.hidden = false; out.replaceChildren();
      explainSearch(body, out);
      appendRankedOffers(out, body.results);
      searchDetails(body, out);
      return;
    }
    if (!body.results?.length) { message(customerText(body.conflict_explanation || body.quiet_state) || 'No suitable adjustment came up. Your offer is unchanged.'); searchDetails(body, el('trade-result')); return; }
    const out = el('trade-result'); out.hidden = false; out.replaceChildren();
    if (!isBalance && search) appendRankedOffers(out, body.results);
    else for (const row of body.results) out.append(offerCard(row));
    searchDetails(body, out);
  }
  function qualifiedOffer(row) {
    const e = row.evaluation || {};
    return row.exploration !== true && e.generated_trade_eligible === true && (['SMASH ACCEPT', 'WORTH PURSUING'].includes(finalVerdict(e))
      || (finalVerdict(e) === 'SECURE QB COVER FIRST' && e.decision_context?.final_decision?.qualified === true));
  }
  async function run(path, extra = {}, options = {}) {
    interruptedNavigation = false;
    if (personalRevisionStale) {
      if (el('trade-price-recovery')?.hidden !== false) return personalChangedNotice();
      return el('trade-price-recovery').querySelector('button')?.focus();
    }
    if (busy || !workspace) return;
    if (path === 'generate' && (entryBlocked || workspace.discovery_restriction || el('trade-window-closed'))) return;
    if (path === 'generate' && ((flow === 'shop' && !session.requiredOutgoingAsset && selected.sent.length !== 1) || (flow === 'trade_for' && !session.requiredIncomingAsset && selected.received.length !== 1))) return message('Choose one target asset for this search. Multi-asset proposals can still be evaluated directly.', true);
    if (path === 'generate' && flow === 'shop') {
      session.requiredOutgoingAsset = session.requiredOutgoingAsset || selected.sent[0]; session.requiredIncomingAsset = null; session.originWorkflow = 'shop';
      if (session.shopScopeAsset !== session.requiredOutgoingAsset) {
        session.shopScopeAsset = session.requiredOutgoingAsset; session.shopSearchPartner = 0; session.shopPreference = 'best_overall'; session.shopPosition = 'QB';
        el('trade-partner').value = ''; el('shop-preference').value = session.shopPreference; el('shop-position').value = session.shopPosition;
      }
      extra = {...extra, partner_roster_id: session.shopSearchPartner, asset_id: session.requiredOutgoingAsset,
        shop_preference: el('shop-preference').value,
        shop_position: el('shop-preference').value === 'position_need' ? el('shop-position').value : null};
    }
    if (path === 'generate' && flow === 'trade_for') { session.requiredIncomingAsset = session.requiredIncomingAsset || selected.received[0]; session.requiredOutgoingAsset = null; session.originWorkflow = 'trade_for'; }
    if (path === 'generate' && flow === 'trade_for')
      extra = {...extra, partner_roster_id: targetOwner(targetId())?.roster_id, asset_id: targetId()};
    if (path === 'generate' && flow === 'recommended') extra = {...extra, partner_roster_id: 0, asset_id: null,
      ...(recommendationPartner ? {recommendation_partner: recommendationPartner} : {}),
      protected_assets: [...session.recommendationProtectedAssets],
      recommendation_filter: el('recommendation-filter').value, recommendation_position: el('recommendation-position').value || null,
      excluded_recommendation_families: [...excludedFamilies]};
    if (path === 'generate' && offseasonProtections.size) {
      const target = extra.asset_id || payload().asset_id;
      if (flow === 'shop' && offseasonProtections.has(target)) {
        operationStatus('Remove this player from the search protections before shopping them.', 'error');
        return focusResult();
      }
      extra = {...extra, protected_assets: [...new Set([...(extra.protected_assets || session.protectedAssets), ...offseasonProtections])]};
    }
    // A display control over the established exact exclusion contract, not a
    // new search policy or persistent intent. Manual evaluation is unaffected.
    const temporaryPickExclusions = new Set();
    if (path === 'generate' && el('trade-include-picks')?.checked === false) {
      for (const t of workspace.teams) for (const a of t.assets) if (a.kind === 'pick') temporaryPickExclusions.add(a.asset_id);
      if (flow !== 'recommended' && temporaryPickExclusions.has(extra.asset_id || payload().asset_id)) {
        operationStatus('Your selected target is an exact pick. Include picks to search for that target, or choose a player.', 'error');
        message('The selected pick stays intact. Include picks in Search options to generate offers for it.', true); return focusResult();
      }
      extra = {...extra, excluded_assets: [...new Set([...session.excludedAssets, ...temporaryPickExclusions])]};
    }
    if (path === 'assist' || path === 'alternatives') {
      extra.origin_workflow = session.originWorkflow;
      const instruction = (extra.instruction || '').toLowerCase();
      const exact = extra.constraint_asset_id;
      if (exact && /^(keep|protect|do not trade|don't trade)/.test(instruction)) addLock('protectedAssets', exact);
      if (exact && /^(replace|exclude)/.test(instruction)) addLock('excludedAssets', exact);
      if (session.requiredOutgoingAsset) extra.origin_asset_id = session.requiredOutgoingAsset;
      const text = (extra.instruction || '').trim().toLowerCase();
      extra.repair_mode = text === 'alternative target' ? 'ALTERNATIVE_TARGET' : text === 'alternative construction' ? 'ALTERNATIVE_CONSTRUCTION' : 'MAKE_THIS_TRADE_WORK';
      session.adjustmentConstraints = {instruction: extra.instruction || '', constraint_asset_id: exact || null, repair_mode: extra.repair_mode};
    }
    if (path === 'balance') extra = {...extra, market_generation: workspace.calculator_generation, required_outgoing_asset: session.requiredOutgoingAsset, required_incoming_asset: session.requiredIncomingAsset};
    session.previewProposal = null; persist();
    if (path === 'balance' || path === 'evaluate') retainAssessment();
    busy = true; const started = revision, startedRun = ++runSequence;
    const controller = new AbortController(); activeRequest = controller;
    let timedOut = false;
    const timeout = controller ? setTimeout(() => { timedOut = true; controller.abort(); }, path === 'balance' ? 45000 : 120000) : null;
    if (path === 'balance') { balanceRequest = controller; balanceStatus('Finding balancing options… Asset changes pause until this search finishes. Your offer stays intact.'); }
    // Freeze the exact request, including binding, anchors and locks. A retry
    // must never reinterpret it under a newer navigation or strategy intent.
    const requestPayload = {...payload(), ...extra};
    const search = path === 'generate' ? {goal: requestPayload.strategy || '', origin: goalOrigin(),
      target: requestPayload.asset_id || null, partner: requestPayload.recommendation_partner || null,
      partnerLabel: team(requestPayload.recommendation_partner)?.team_name, label: assetName(requestPayload.asset_id)} : null;
    if (path === 'generate') el('trade-results-home').after(el('trade-result'));
    if (path === 'generate') searchStatus('Searching supported trades… Your offer stays intact.', 'loading', started, startedRun);
    else operationStatus(path === 'balance' ? 'Finding balancing options… Your offer stays intact.' : path === 'evaluate' ? 'Evaluating your exact offer…' : 'Checking revised offers… Your original stays intact.', 'loading');
    paint();
    message(path === 'balance' ? 'Checking how to bring both price totals closer…' : path === 'generate' ? 'Looking for trade offers… Your draft stays intact.' : path === 'assist' ? 'Checking revised offers… Your draft stays intact.' : 'Evaluating your proposal…');
    if (path === 'evaluate') el('trade-result').dataset.assessmentState = 'evaluating';
    try {
      let body;
      try { body = await post(path, requestPayload, controller?.signal); } catch (error) {
        if (error.code !== 'canonical_evidence_changed' || started !== revision ||
            (path === 'balance' && workspace.personalization)) throw error;
        message('Evidence refreshed. Checking the same request once more… Your proposal stays intact.');
        body = await post(path, requestPayload, controller?.signal);
      }
      if (started !== revision || startedRun !== runSequence || departed) return;
      if (search?.partner && (body.recommendation_partner !== search.partner ||
          ['results', 'near_misses', 'exploratory_results'].some(key =>
            (body[key] || []).some(row => row.proposal?.partner_roster_id !== search.partner)))) {
        throw new Error('Search returned a different partner. Run the search again.');
      }
      if (search && body.target_asset_id && body.target_asset_id !== search.target) throw new Error('Search returned a different target. Run the search again.');
      const validSearchRows = Array.isArray(body.results) || (flow === 'shop' && Array.isArray(body.markets) && body.markets.every(m => Array.isArray(m.returns)));
      if (path === 'generate' && ((body.workflow != null && body.workflow !== flow) || !validSearchRows)) throw new Error('Search response was incomplete. Your offer is unchanged; try generating again.');
      if (path === 'balance' && (!Array.isArray(body.results) || [body.results, body.other_trade_ideas ?? []].some(rows =>
          !Array.isArray(rows) || rows.some(row => !row?.evaluation || !Array.isArray(row.proposal?.assets_sent)
            || !row.proposal.assets_sent.length || !Array.isArray(row.proposal.assets_received) || !row.proposal.assets_received.length)))) {
        throw new Error('The balancing response was incomplete. Your offer is unchanged.');
      }
      const completedOffers = body.results?.length ? body.results : (body.markets || []).flatMap(m => m.returns || []);
      if (path === 'generate' && flow === 'recommended') hasDiscovered = true;
      observeEvidence(body);
      if (path === 'evaluate' && !body.evaluation?.recommendation && !body.evaluation?.explanation_html) throw new Error('Evaluation incomplete. Retained assessment is not revalidated; try Reevaluate Trade again.');
      // Recommended search protections belong to that search's retained
      // settings, not to the independent Evaluate/Shop adjustment locks.
      if (!(path === 'generate' && flow === 'recommended'))
        for (const id of body.constraints?.protected_assets || [])
          if (path !== 'generate' || !offseasonProtections.has(id)) addLock('protectedAssets', id);
      for (const id of body.constraints?.excluded_assets || []) if (!temporaryPickExclusions.has(id)) addLock('excludedAssets', id);
      if (path === 'assist') {
        const lostTarget = body.results?.some(row => selected.received.some(id => !row.proposal.assets_received.includes(id)));
        const youngerChange = (extra.instruction || '').toLowerCase().includes('younger') && !['shop', 'trade_for'].includes(session.originWorkflow);
        const invalidPreservation = body.results?.length && !youngerChange && extra.repair_mode !== 'ALTERNATIVE_TARGET' && (body.target_preserved !== true || lostTarget);
        if (body.requested_mode !== extra.repair_mode || body.returned_modes?.some(mode => mode !== extra.repair_mode) || invalidPreservation) throw new Error('DTOS rejected a mismatched repair mode. Your proposal is unchanged.');
      }
      if (['generate', 'evaluate', 'assist', 'alternatives', 'compare'].includes(path) && el('trade-search-readiness')) {
        el('trade-search-readiness').textContent = 'Review the result and its supporting details below.';
        el('trade-search-readiness').dataset.state = 'ready';
      }
      if (path === 'generate') {
        const blocked = body.search_completed === false || body.result_state === 'UNSUPPORTED GOAL' || body.search_evidence?.missing_asset_ids?.length;
        const incomplete = body.search_guidance?.status === 'incomplete';
        const anyQualified = [...completedOffers, ...(body.markets || []).flatMap(m => m.returns || [])]
          .some(row => qualifiedOffer(row) || row.variants?.some(qualifiedOffer));
        searchStatus(blocked ? 'No offers evaluated. Review the issue below.'
          : incomplete ? 'No qualified recommendations. More information is needed.'
          : anyQualified ? 'Trade options ready. Search complete; review the qualified offers before adopting.'
          : 'Search complete. No qualified recommendations. Review the limits below.', 'complete', started, startedRun);
      }
      else if (path === 'balance') {
        const feedback = body.results?.length ? 'Balancing options ready. Preview before adopting.'
          : body.other_trade_ideas?.length ? 'We couldn’t find a better offer that keeps your target. See other trade ideas below.'
          : body.state === 'ALREADY_BALANCED' ? 'No balancing options needed. The individual-price totals are equal.'
          : body.state === 'MARKET_EVIDENCE_UNAVAILABLE' ? 'Complete prices are needed to find a balancing option.'
          : body.state === 'PROTECTED_ASSET_CONFLICT' ? 'Resolve the stated asset protection before balancing.'
          : 'No balancing options returned. Your offer is unchanged.';
        balanceStatus(feedback, started, startedRun);
        operationStatus(feedback, 'complete');
      } else operationStatus(path === 'evaluate' ? 'Evaluation complete. Review the decision for both teams.' : completedOffers.length
        ? 'Options ready. Preview before adopting; your original stays intact.' : 'No revisions returned. Your offer is unchanged.', 'complete');
      if (path === 'evaluate') {
        const context = assessmentContext({...body, evaluation: body.evaluation});
        context.attempt_state = body.assessment_source_identity ? body.evaluation?.assessment_state?.state || 'fresh_incomplete' : 'fresh_incomplete';
        if (context.attempt_state === 'fresh_incomplete' && session.currentAssessment) {
          // The new attempt owns current supported findings. Keep at most one
          // genuine previous assessment, separately qualified and never current.
          context.previous_assessment = restoreContext(session.currentAssessment.previous_assessment || session.currentAssessment, false);
        }
        session.currentAssessment = context; persist(); review(); showEvaluation(body.evaluation, null, context); el('trade-result').after(el('trade-balancing'));
      } else {
        const context = path === 'generate' ? search : null;
        if (context) {
          if (targeted) {
            const draft = {workflow: flow, context, count: body.count ?? completedOffers.length,
              protections: protectionFacts(body.constraints?.protected_assets || requestPayload.protected_assets),
              offers: [...completedOffers, ...(body.exploratory_results || [])].slice(0, 4).map(row => assessmentContext(row))};
            session.targetedSearch = JSON.stringify(draft).length <= 260000 ? draft : {...draft, offers: []};
            persist();
          }
        }
        showOffers(body, path === 'balance', context);
      }
    } catch (error) { if (started === revision) {
      if (pricingConflicts.has(error.code)) {
        requirePriceReview();
        operationStatus('Review updated prices before running another analysis.', 'error');
        if (path === 'balance') balanceStatus('Prices changed. Your offer is still here.', started, startedRun);
        if (!session.currentAssessment) el('trade-result').hidden = true;
        el('trade-price-recovery')?.querySelector('button')?.focus();
        return;
      }
      const feedback = timedOut ? (path === 'balance' ? 'Balancing' : 'Search') + ' timed out. Your offer is unchanged. Try again.' : error instanceof TypeError ? 'Could not connect. Your offer is unchanged. Try again.' : error.message;
      if (path === 'balance') balanceStatus(feedback, started, startedRun);
      const capacityDeferred = error.code === 'trade_capacity_deferred';
      if (capacityDeferred && el('trade-search-readiness')) {
        el('trade-search-readiness').textContent = feedback;
        el('trade-search-readiness').dataset.state = 'deferred';
      }
      if (path === 'generate') searchStatus(feedback, capacityDeferred ? 'deferred' : 'error', started, startedRun);
      else operationStatus('This operation could not complete. Review the explanation below; your offer is retained.', 'error');
      const hasMissingPrices = error.code === 'personal_evidence_unavailable'
        && workspace.personalization?.compatibility_issues?.length;
      if (path === 'evaluate' && session.currentAssessment) {
        staleAssessment(error.code === 'ownership_changed' ? 'Current ownership blocker: ' + feedback : 'Reevaluation failed or incomplete: ' + feedback);
        showEvaluation(session.currentAssessment.evaluation, session.currentAssessment.opportunity, session.currentAssessment);
        if (hasMissingPrices) el('trade-result').append(missingPricesLink());
        return;
      }
      message(feedback, true);
      if (hasMissingPrices) {
        el('trade-result').append(missingPricesLink());
      } else if (error.personalRecovery) {
        const link = node('a', 'Review affected Custom Rankings assets'); link.href = '/account/my-dtos#personal-compatibility';
        el('trade-result').append(link);
      }
      if (path === 'evaluate') { el('trade-result').dataset.assessmentState = 'failed'; reevaluateAction(el('trade-result')); }
      if (path === 'balance' && error.code === 'canonical_evidence_changed') {
        if (workspace.personalization) {
          requirePriceReview();
          el('trade-result').hidden = Boolean(!session.currentAssessment);
        } else {
          const reload = node('button', 'Reload Market facts');
          reload.type = 'button';
          reload.onclick = () => location.reload();
          el('trade-result').append(reload);
        }
      }
      if (['workspace_context_changed', 'unauthorized_league', 'unauthorized_franchise'].includes(error.code)) {
        const link = node('a', 'Open current Trade Center'); link.href = '/trades';
        el('trade-result').append(link);
      }
    } } finally {
      if (timeout !== null) clearTimeout(timeout);
      if (startedRun === runSequence) {
        if (balanceRequest === controller) balanceRequest = null;
        if (activeRequest === controller) activeRequest = null;
        busy = false; paint();
        if (started === revision && !el('trade-result').hidden && options.focusOnCompletion !== false
            && el('trade-price-recovery')?.hidden !== false) focusResult();
      }
    }
  }
  root.querySelectorAll('[data-add-side]').forEach(button => button.onclick = () => {
    side = button.dataset.addSide;
    paint();
    const search = el('trade-' + side + '-board').querySelector('input[type=search]');
    (search || el('trade-partner')).focus();
  });
  el('trade-view').onclick = review; el('trade-tray-view').onclick = review; el('trade-edit').onclick = edit;
  el('trade-run').onclick = () => run('evaluate'); el('trade-find').onclick = () => run('generate');
  el('trade-cancel').onclick = () => {
    if (!activeRequest) return;
    const revisionAction = betterSearch?.button;
    cancelBalance();
    if (revisionAction) { paint(); revisionAction.focus(); return; }
    operationStatus('Cancelled. Your exact offer is unchanged; choose Generate or Evaluate to try again.', 'cancelled');
    message('Operation cancelled. Your selected assets, target and protections are unchanged.');
    paint(); (['recommended', 'shop', 'trade_for'].includes(flow) ? el('trade-find') : el('trade-run')).focus();
  };
  if (el('trade-include-picks')) el('trade-include-picks').onchange = () => {
    cancelBalance(); revision++; lastOffers = null; excludedFamilies.clear(); searchExhausted = false; hasDiscovered = false; displayedFamilies = [];
    el('trade-result').hidden = true; persist(); paint();
    searchStatus('Search options changed. Generate again to use them; your entered offer is unchanged.', 'ready');
  };
  el('trade-balance-offer').onclick = () => run('balance');
  if (marketEditor) {
    el('calculator-protect').onclick = () => { el('trade-assist').hidden = false; el('trade-constraint-asset').focus(); };
    el('calculator-lock').onclick = () => { if (busy) return; const exact = el('trade-constraint-asset').value; if (!exact) return message('Choose an exact owned player or pick to protect.', true); addLock('protectedAssets', exact); revision++; clearBalancePreview(); persist(); paint(); message('Exact outgoing protection added. Original offer retained; remove this asset if it is currently outgoing.'); };
  }
  function clearDraft(keepPartner = false) {
    const existingPartner = keepPartner ? partner() : 0;
    session.recommendationProtectedAssets = [];
    cancelBalance(); revision++; runSequence++; busy = false;
    selected.sent = []; selected.received = []; selected.partner = 0;
    for (const key of ['originalProposal','previewProposal','adoptedProposal','currentAssessment','requiredOutgoingAsset','requiredIncomingAsset','shopScopeAsset','recommendedSearch','targetedSearch','teamNeedChoice']) session[key] = null;
    session.comparisonOffers = []; comparison?.refresh(); if (el('trade-comparison')) el('trade-comparison').hidden = true;
    session.protectedAssets = []; session.excludedAssets = []; session.overrideSavedProtections = []; session.adjustmentConstraints = {};
    for (const which of ['sent','received']) {filters[which].q = ''; filters[which].pos = 'ALL'; filters[which].offset = 0;}
    side = 'sent'; interruptedNavigation = false;
    if (el('trade-include-picks')) el('trade-include-picks').checked = true;
    if (el('recommendation-filter')) el('recommendation-filter').selectedIndex = 0;
    if (el('recommendation-position')) el('recommendation-position').selectedIndex = 0;
    if (el('recommendation-previous')) el('recommendation-previous').hidden = true;
    session.originWorkflow = 'create'; session.shopSearchPartner = 0;
    session.shopPreference = 'best_overall'; session.shopPosition = 'QB';
    session.resetGeneration = String(Date.now()) + ':' + Math.random().toString(36).slice(2);
    excludedFamilies.clear(); displayedFamilies = []; searchExhausted = false; hasDiscovered = false;
    lastOffers = null; lastOffersIsBalance = false; balanceFeedback = null; searchFeedback = null;
    el('trade-instruction').value = ''; el('trade-constraint-asset').value = '';
    el('trade-result').replaceChildren(); el('trade-result').hidden = true;
    el('trade-assist').hidden = true; el('trade-review').hidden = true;
    el('trade-evaluation-retained')?.remove();
    delete el('trade-result').dataset.assessment;
    delete el('trade-result').dataset.assessmentFreshness;
    el('trade-result').dataset.assessmentState = 'not_evaluated';
    if (personalRevisionStale && el('trade-price-recovery')?.hidden === false) renderPriceRecovery();
    setPartner(existingPartner); syncLocks(); persist(); paint();
  }
  if (el('trade-clear-all')) el('trade-clear-all').onclick = () => {
    if (!workspace || !confirm('Clear all assets and temporary locks from this offer? Your partner, strategy and valuation mode stay selected.')) return;
    clearDraft(true);
    el('calculator-balance-status').textContent = 'Offer cleared.';
    el('trade-operation-announcement').textContent = 'Offer cleared. Partner, strategy and valuation are retained.';
    root.querySelector('[data-add-side="sent"]')?.focus();
  };
  el('trade-clear-package').onclick = () => {
    if (!workspace) return;
    cancelBalance(); revision++; runSequence++;
    selected.sent = session.requiredOutgoingAsset ? [session.requiredOutgoingAsset] : [];
    selected.received = session.requiredIncomingAsset ? [session.requiredIncomingAsset] : [];
    session.originalProposal = null; session.previewProposal = null; session.adoptedProposal = null; session.currentAssessment = null;
    lastOffers = null; lastOffersIsBalance = false;
    el('trade-result').replaceChildren(); el('trade-result').hidden = true;
    persist(); paint();
  };
  el('trade-start-new').onclick = () => {
    if (!workspace) return;
    const hasDraft = selected.sent.length || selected.received.length || partner() || session.requiredOutgoingAsset || session.requiredIncomingAsset || session.currentAssessment || session.previewProposal || session.protectedAssets.length || session.excludedAssets.length || Object.keys(session.adjustmentConstraints).length;
    if (hasDraft && !confirm('Start a new trade? This clears this league’s current package, target, previews and temporary protections. Your Trade strategy and other league drafts stay unchanged.')) return;
    try { sessionStorage.removeItem(storageKey()); } catch (_) { message('The saved draft could not be cleared. Allow browser session storage and try again; your strategy is unchanged.', true); return; }
    clearDraft();
    // Replace the cleared entry; Back cannot resurrect its old Shop/Trade For objective.
    replacePage('/trades/create?front_office=' + active);
  };
  el('trade-build-own').onclick = () => {
    if (!workspace) return;
    cancelBalance(); if (busy) return;
    // The destination gets a new draft. Leave this document and its history
    // snapshot intact so a BF-cache return can resume the original Shop scope.
    persist(false, {...session, requiredOutgoingAsset: null, requiredIncomingAsset: null, originWorkflow: 'create',
      currentProposal: {sent: [], received: [], partner: 0}, originalProposal: null, adoptedProposal: null, previewProposal: null, currentAssessment: null});
    location.assign('/trades/create?front_office=' + active);
  };
  el('trade-adjust').onclick = () => { el('trade-assist').hidden = false; el('trade-instruction').focus(); };
  el('trade-apply-adjust').onclick = () => run('assist', {instruction: el('trade-instruction').value || 'make this trade work', constraint_asset_id: el('trade-constraint-asset').value || null});
  const saveAdjustment = () => { session.adjustmentConstraints = {...session.adjustmentConstraints, instruction: el('trade-instruction').value, constraint_asset_id: el('trade-constraint-asset').value || null}; persist(); };
  el('trade-instruction').oninput = saveAdjustment; el('trade-constraint-asset').onchange = saveAdjustment;
  el('trade-alternatives').onclick = () => run('alternatives');
  el('trade-release-lock').onclick = () => {
    if (busy) return;
    const exact = el('trade-constraint-asset').value;
    if (!exact) return message('Choose the exact adjustment lock to remove.', true);
    session.protectedAssets = session.protectedAssets.filter(id => id !== exact); session.excludedAssets = session.excludedAssets.filter(id => id !== exact); syncLocks(); revision++; clearBalancePreview(); persist(); paint();
    message('Adjustment lock removed for ' + label(asset(exact)) + '. Original proposal kept.');
  };
  root.querySelectorAll('[data-adjust]').forEach(b => b.onclick = () => {
    const exact = asset(el('trade-constraint-asset').value), instruction = b.dataset.adjust;
    if ((instruction.includes('this pick') && exact?.kind !== 'pick') || (instruction.includes('this player') && exact?.kind !== 'player') || (instruction.includes('this asset') && !exact)) return message('Choose the specific owned player or pick first.', true);
    el('trade-instruction').value = instruction;
    saveAdjustment();
  });
  root.querySelectorAll('[data-side]').forEach(b => b.onclick = () => { side = b.dataset.side; root.querySelectorAll('[data-side]').forEach(x => x.setAttribute('aria-pressed', String(x === b))); paint(); });
  el('trade-partner').onchange = () => { if (flow === 'shop') { session.shopSearchPartner = Number(el('trade-partner').value || 0); if (!selected.received.length) selected.partner = session.shopSearchPartner; searchControlsChanged(); return; } if (session.requiredIncomingAsset) { el('trade-partner').value = String(partner()); return message('The required target stays with its actual owner. Choose Build My Own to change the objective.', true); } setPartner(el('trade-partner').value); selected.received = []; changed();  };
  el('trade-strategy').onchange = () => {
    if (discoveryFlow) {
      if (recommendationPartner) partnerGoalOverride = el('trade-strategy').value;
      else workflowGoals[flow] = el('trade-strategy').value;
      searchControlsChanged(flow === 'recommended' ? 'Strategy changed. Choose Generate Trades to search again.' : 'Strategy changed. Choose Find offers to search again.');
      comparison?.refresh();
      return;
    }
    el('trade-evaluation-retained')?.remove(); session.currentAssessment = null; cancelBalance(); revision++; session.previewProposal = null;
    lastOffers = null; lastOffersIsBalance = false; el('trade-result').hidden = true;
    paint(); searchStatus('Strategy changed. Evaluate again to use this goal.', 'ready'); persist(); comparison?.refresh();
  };
  if (discoveryFlow) el('trade-goal-reset').onclick = () => {
    if (recommendationPartner) partnerGoalOverride = null;
    else delete workflowGoals[flow];
    el('trade-strategy').value = savedGoal;
    searchControlsChanged('Team goal restored. Run a search to use it.');
    comparison?.refresh();
  };
  // A document restored from browser history must not accept a response from
  // work started before leaving it. Normal navigation loads fresh server context.
  function retainNavigationView() {
    if (!workspace || departed || navigationHandoff) return;
    if (history.state?.dtosTrade?.binding && history.state.dtosTrade.binding !== workspace.workspace_context.binding) return;
    try {
      const retained = JSON.parse(sessionStorage.getItem(storageKey()) || 'null');
      // Start New / deliberate primary Trade entry invalidates old history.
      if (retained?.endedAtHome || (retained?.resetGeneration && retained.resetGeneration !== session.resetGeneration)) return;
    } catch (_) { /* In-page work still functions without browser storage. */ }
    interruptedNavigation = interruptedNavigation || busy && !!activeRequest;
    persist();
  }
  addEventListener('dtos:navigation-leave', retainNavigationView);
  addEventListener('dtos:context-invalidated', () => { cancelBalance(); departed = true; revision++; runSequence++; });
  addEventListener('pagehide', () => {
    retainNavigationView(); cancelBalance(); departed = true; revision++; runSequence++;
    busy = false; el('trade-result').hidden = true; if (workspace) paint();
  });
  addEventListener('pageshow', async event => {
    if (event.persisted && window.dtosNavigation && !(await window.dtosNavigation.verify())) return;
    // BF-cache keeps this document's own proposal and locks. Make it the active
    // draft again; a later explicit action must start from this history entry.
    if (event.persisted) {
      departed = false;
      if (workspace && history.state?.dtosTrade?.binding === workspace.workspace_context.binding) {
        const retained = retainedDraft();
        if (retained?.resetGeneration && retained.resetGeneration !== session.resetGeneration) {
          replacePage('/trades/create?front_office=' + active); return;
        }
        if (session.currentAssessment) { session.currentAssessment = restoreContext(session.currentAssessment); showEvaluation(session.currentAssessment.evaluation || {}, session.currentAssessment.opportunity, session.currentAssessment); }
        if (session.previewProposal) { if (session.previewProposal.preview_context) session.previewProposal.preview_context = restoreContext(session.previewProposal.preview_context); previewOffer({proposal: session.previewProposal}); }
        session.comparisonOffers = session.comparisonOffers.map(row => ({...row, retained: true, context: restoreContext(row.context || {})}));
        comparison?.refresh();
        persist();
      }
      // A new document already reads current authorized workspace revisions.
      // Recheck after a cached return, once restored and context-verified.
      checkPersonalRevision();
    }
  });
  matchMedia('(max-width:760px)').addEventListener('change', () => { if (workspace) paint(); });
  fetch(workspaceURL(), {credentials: 'same-origin'}).then(async response => { if (!response.ok) throw new Error('Unable to load this authorized workspace.'); return response.json(); }).then(data => {
    workspace = data;
    if (data.personalization) {
      const p = data.personalization;
      const savedMode = restoredDraft()?.valuationMode;
      valuationMode = new URL(location.href).searchParams.has('home_offer') ? 'neutral' : (savedMode || p.mode || 'neutral');
      if (valuationMode === 'custom' && (!(p.revision > 0) || p.available !== true)) valuationMode = 'neutral';
      const panel = node('section', null, 'tw-valuation-mode');
      const label = node('label', 'Valuation mode'); label.htmlFor = 'trade-valuation-mode';
      const select = node('select'); select.id = 'trade-valuation-mode';
      const preparing = ['market_unavailable', 'market_source_changed', 'market_incomplete'].includes(p.readiness_code);
      for (const [value, text] of [['neutral', 'Neutral Market'], ['custom', p.available === true ? 'Custom DTOS' : p.revision > 0 ? preparing ? 'Custom · prepare Market' : 'Custom · review prices' : 'Custom · create rankings']]) { const option = node('option', text); option.value = value; option.disabled = value === 'custom' && (!(p.revision > 0) || p.available !== true); select.append(option); }
      select.value = valuationMode;
      const needsReview = p.revision > 0 && p.compatibility_issues?.length;
      const edit = needsReview ? missingPricesLink() : node('a', 'Edit My DTOS rankings');
      if (!needsReview) edit.href = '/account/my-dtos';
      const customPricing = node('details', null, 'tw-custom-pricing');
      customPricing.append(node('summary', 'Custom pricing'), node('p', 'Neutral Market and Sleeper lineup facts stay unchanged. Custom uses your saved ranking values for your decision.'));
      const notice = node('section', null, 'tw-active-valuation-notice'); notice.setAttribute('aria-live', 'polite');
      panel.append(label, select, notice);
      if (p.method_label) customPricing.append(node('p', `Custom pricing: ${p.method_label}. Neutral Market is separate.`, 'muted'));
      if (p.method_review?.publication_changed) {
        const review = node('a', 'Review Custom pricing after the Market update'); review.href = '/account/my-dtos';
        customPricing.append(node('p', p.method_review.message, 'muted'), review);
      }
      customPricing.append(edit);
      if (p.personal_partial_available) customPricing.append(node('p', `${p.personal_value_count} ${p.follows_market ? 'current' : 'saved'} assets have verified Custom values. Only supported packages can be assessed.`, 'muted'));
      if (p.available !== true) customPricing.append(node('p', !(p.revision > 0)
        ? 'Create Custom Rankings in My DTOS to use Custom Trade. Neutral Market is available now.'
        : (p.limitations || []).join(' ') || 'Saved Custom Rankings need compatible Market prices. Open My DTOS to retry; Neutral Trade remains available.', 'muted'));
      if (p.available !== true && p.revision > 0) {
        const retry = node('button', 'Reload Custom evidence', 'btn'); retry.type = 'button'; retry.id = 'trade-personal-retry';
        retry.title = 'Reload prepared evidence while keeping this offer. Saved rankings are unchanged.';
        retry.onclick = () => location.reload(); customPricing.append(retry);
      }
      paintValuationHelp = () => {
        notice.replaceChildren(); notice.hidden = valuationMode !== 'custom';
        if (notice.hidden) return;
        notice.append(node('b', 'Custom · ' + (p.method_label || 'saved ranking values')));
        if (personalRevisionStale || p.available !== true) notice.append(node('p', 'Custom values need review before another search or evaluation. Your draft is unchanged.', 'tw-drawback'));
        else if (p.personal_partial_available || needsReview) {
          const owned = team(active)?.assets || [];
          const priced = owned.filter(a => Number.isFinite(p.values?.[a.asset_id]) && p.values[a.asset_id] >= 0);
          if (owned.length && priced.length === owned.length) {
            notice.append(node('p', 'All ' + owned.length + ' assets on your team have Custom prices. Check incoming prices before evaluating.'));
          } else {
            notice.append(node('p', 'Some assets have unverified personal values. Only supported packages can be evaluated.', 'tw-drawback'));
          }
        }
        if (p.method_review?.publication_changed) notice.append(node('p', 'Market prices changed; this can change your Custom values.', 'tw-drawback'));
      };
      panel.append(customPricing); paintValuationHelp();
      el('trade-intent-controls').append(panel);
      select.onchange = () => {
        activeRequest?.abort(); activeRequest = null; balanceRequest = null; revision++; runSequence++; busy = false;
        valuationMode = select.value;
        if (personalRevisionStale && el('trade-price-recovery')?.hidden === false) renderPriceRecovery();
        paintValuationHelp(); clearBalancePreview(); lastOffers = null; excludedFamilies.clear(); searchExhausted = false; hasDiscovered = false; displayedFamilies = [];
        if (session.currentAssessment) staleAssessment('Valuation mode changed. Reevaluate this exact proposal.');
        comparison?.refresh();
        el('trade-result').hidden = true;
        persist(); paint(); message('Valuation mode changed. Your exact offer is unchanged; reevaluate or run an explicit search.');
      };
    }
    if (window.dtosStrategy) savedGoal = window.dtosStrategy.get(data.workspace_context);
    savedGoalOrigin = savedGoal ? (data.workspace_context.franchise_goal_revision > 0 ? 'Saved team strategy' : 'Retained team strategy') : 'Use supported team outlook when available';
    draftGoal = savedGoal;
    el('trade-strategy').value = savedGoal;
    if (targeted) {
      const picker = el('trade-search-target');
      for (const owner of data.teams.filter(t => (t.roster_id === active) === (flow === 'shop'))) {
        const group = node('optgroup'); group.label = owner.team_name;
        for (const a of pickerAssets(owner.assets)) {
          const text = a.kind === 'pick' ? label(a) + ' · Original franchise: ' + franchiseName(a.original_roster_id) : label(a);
          const option = node('option', text); option.value = a.asset_id; group.append(option);
        }
        picker.append(group);
      }
      picker.onchange = () => chooseTarget(picker.value);
      const query = el('trade-target-query'), matches = el('trade-target-matches');
      query.oninput = () => {
        matches.replaceChildren();
        const term = query.value.trim();
        matches.hidden = !term;
        if (!term) return;
        const groups = workspace.teams.filter(t => (t.roster_id === active) === (flow === 'shop'));
        const found = [];
        for (const owner of groups) {
          for (const item of pickerAssets(owner.assets)) {
            if (matchesAsset(item, term)) found.push({item, owner});
            if (found.length >= 12) break;
          }
          if (found.length >= 12) break;
        }
        for (const {item, owner} of found) {
          const option = node('button'); option.type = 'button'; option.disabled = busy;
          option.append(identity(item, true), node('small', owner.team_name));
          option.onclick = () => {
            if (busy) return;
            chooseTarget(item.asset_id);
            query.value = ''; matches.replaceChildren(); matches.hidden = true;
            picker.focus();
          };
          matches.append(option);
        }
        if (!found.length) matches.append(node('p', 'Try another player, position, or pick.'));
      };
      query.onkeydown = event => {
        if (event.key !== 'Escape' || matches.hidden) return;
        query.value = ''; matches.replaceChildren(); matches.hidden = true;
      };
    }
    pickerOptions(el('trade-constraint-asset'), team(active)?.assets || []);
    loadOffseasonControl();
    if (flow === 'recommended') {
      el('recommendation-protection-asset').onchange = () => { el('recommendation-protection-add').disabled = busy || !el('recommendation-protection-asset').value; };
      el('recommendation-protection-add').onclick = () => {
        const id = el('recommendation-protection-asset').value;
        if (busy || !(team(active)?.assets || []).some(a => a.asset_id === id) || session.recommendationProtectedAssets.includes(id)) return;
        session.recommendationProtectedAssets.push(id); el('recommendation-protection-asset').value = '';
        positionChanged(false); el('recommendation-protection-asset').focus({preventScroll: true});
      };
      el('recommendation-protection-clear').onclick = () => { if (busy) return; session.recommendationProtectedAssets = []; positionChanged(false); };
      el('trade-find').textContent = 'Generate Trades';
      el('recommendation-refresh').onclick = () => {
        if (busy) return;
        for (const family of displayedFamilies) if (excludedFamilies.size < 256) excludedFamilies.add(family);
        run('generate');
      };
      el('recommendation-filter').onchange = () => positionChanged(false);
      el('recommendation-position').onchange = () => positionChanged();
      el('recommendation-position-clear').onclick = () => { if (busy) return; el('recommendation-position').value = ''; positionChanged(); };
    }
    if (flow === 'shop') {
      pickerOptions(el('shop-protected'), team(active)?.assets || []);
      el('shop-preference').onchange = () => { session.shopPreference = el('shop-preference').value; searchControlsChanged(); };
      el('shop-position').onchange = () => { session.shopPosition = el('shop-position').value; searchControlsChanged(); };
      el('shop-protected').onchange = () => { session.protectedAssets = Array.from(el('shop-protected').selectedOptions, option => option.value); searchControlsChanged(); };
    }
    // Independent league drafts are retained within the bounded workspace cache.
    for (const t of data.teams) if (t.roster_id !== active) { const option = node('option', t.team_name); option.value = t.roster_id; el('trade-partner').append(option); }
    try {
      let saved = restoredDraft();
      const temporary = retainedDraft();
      if (!saved?.endedAtHome && temporary?.tabOwner === tabOwner && Array.isArray(temporary.recommendationProtectedAssets)
          && temporary.recommendationProtectedAssets.length <= 128) {
        const owned = new Set((team(active)?.assets || []).map(a => a.asset_id));
        session.recommendationProtectedAssets = [...new Set(temporary.recommendationProtectedAssets.filter(id => typeof id === 'string' && owned.has(id)))];
      }
      // Results are retained separately from the draft, never relabeled under
      // a new filter. Exact ownership/source checks still gate every operation.
      const retainedSearch = temporary?.tabOwner === tabOwner && !temporary?.endedAtHome ? temporary.recommendedSearch : null;
      const earlierTarget = temporary?.tabOwner === tabOwner && !temporary?.endedAtHome ? temporary.targetedSearch : null;
      if (earlierTarget && Array.isArray(earlierTarget.offers) && earlierTarget.offers.length <= 4 &&
          JSON.stringify(earlierTarget).length <= 260000) session.targetedSearch = earlierTarget;
      if (temporary?.tabOwner === tabOwner && !temporary?.endedAtHome) {
        for (const mode of ['recommended', 'shop', 'trade_for'])
          if (Object.hasOwn(goalLabels, temporary.workflowGoals?.[mode])) workflowGoals[mode] = temporary.workflowGoals[mode];
      }
      if (retainedSearch && Array.isArray(retainedSearch.offers) && retainedSearch.offers.length <= 8
          && JSON.stringify(retainedSearch).length <= 520000 && !saved?.endedAtHome)
        session.recommendedSearch = retainedSearch;
      const retainedComparison = retainedDraft();
      if (!retainedComparison?.endedAtHome && (!retainedComparison?.tabOwner || retainedComparison.tabOwner === tabOwner) &&
          Array.isArray(retainedComparison?.comparisonOffers) && retainedComparison.comparisonOffers.length <= 2 &&
          JSON.stringify(retainedComparison.comparisonOffers).length <= 200000) {
        session.comparisonOffers = retainedComparison.comparisonOffers.filter(row => window.DTOSOfferComparison.wellFormed(row) && window.DTOSOfferComparison.sameScope(row, comparisonScope()))
          .map(row => ({...row, retained: true, context: restoreContext(row.context || {})}));
      }
      if (saved?.endedAtHome) { clearDraft(); saved = null; }
      const proposal = saved?.currentProposal || (saved?.selected ? {...saved.selected, partner: saved.partner} : null);
      if (proposal && (team(proposal.partner) || Number(proposal.partner) === 0) && Array.isArray(proposal.sent) && Array.isArray(proposal.received)) {
        setPartner(proposal.partner); selected.sent = [...proposal.sent]; selected.received = [...proposal.received];
        for (const key of ['resetGeneration', 'originalProposal', 'previewProposal', 'adoptedProposal', 'requiredOutgoingAsset', 'requiredIncomingAsset', 'adjustmentConstraints', 'originWorkflow', 'shopSearchPartner', 'shopScopeAsset', 'shopPreference', 'shopPosition', 'currentAssessment']) if (saved.schema === 2 && key in saved) session[key] = saved[key];
        const view = saved.navigationView;
        if (view && typeof view === 'object' && view.workflow === flow) {
          for (const which of ['sent','received']) {
            const f = view.filters?.[which];
            if (Number.isFinite(f?.offset)) filters[which].offset = Math.max(0, f.offset);
            if (f && typeof f.q === 'string') filters[which].q = f.q.slice(0,200);
            if (f && typeof f.pos === 'string' && f.pos.length < 40) filters[which].pos = f.pos;
          }
          if (['sent','received'].includes(view.side)) side = view.side;
          if (el('trade-include-picks') && typeof view.includePicks === 'boolean') el('trade-include-picks').checked = view.includePicks;
          if (Array.from(el('recommendation-filter')?.options || []).some(o => o.value === view.typeFilter)) el('recommendation-filter').value = view.typeFilter;
          if (Array.from(el('recommendation-position')?.options || []).some(o => o.value === view.positionFilter)) el('recommendation-position').value = view.positionFilter;
          session.teamNeedChoice = view.teamNeedChoice || null;
          for (const id of ['trade-asset-options','trade-search-options','shop-refinements']) if (el(id) && typeof view.details?.[id] === 'boolean') el(id).open = view.details[id];
          if (view.assistOpen === true) el('trade-assist').hidden = false;
          if (view.reviewOpen === true) el('trade-review').hidden = false;
          if (typeof view.openPriceEvaluation === 'string' && view.openPriceEvaluation.length <= 256)
            openPriceEvaluation = view.openPriceEvaluation;
          interruptedNavigation = view.interrupted === true;
        }
        session.currentAssessment = session.currentAssessment ? restoreContext(session.currentAssessment) : null;
        if (session.previewProposal?.preview_context) session.previewProposal.preview_context = restoreContext(session.previewProposal.preview_context);
        // Older drafts retained only a string summary: it is prior context,
        // never a freshly validated assessment or an inferred endorsement.
        if (session.previewProposal && !session.previewProposal.preview_context) {
          const context = assessmentContext({proposal: session.previewProposal});
          context.identity.captured_at = null;
          session.previewProposal.preview_context = {...context, restored: true,
            stale_reason: 'Legacy preview qualification and supporting evidence were not retained'};
        }
        for (const key of ['protectedAssets', 'excludedAssets', 'overrideSavedProtections']) if (Array.isArray(saved[key])) session[key] = [...new Set(saved[key])];
        const restoredGoal = saved.draftGoal ?? saved.strategy;
        if (Object.hasOwn(goalLabels, restoredGoal)) {
          draftGoal = restoredGoal;
          if (!discoveryFlow) el('trade-strategy').value = draftGoal;
        }
        if (saved.ownership !== data.workspace_context.ownership_generation) message('Ownership has changed. Your proposal is retained for review; evaluation will identify any assets that moved.', true);
      }
    } catch (_) { /* No persisted draft is required. */ }
    if (discoveryFlow) el('trade-strategy').value = recommendationPartner ? savedGoal : (workflowGoals[flow] ?? savedGoal);
    previousSearch();
    const entry = history.state?.dtosTrade;
    const restoringTarget = ['reload', 'back_forward'].includes(performance.getEntriesByType('navigation')[0]?.type)
      && entry?.draft?.tabOwner === tabOwner && entry.binding === data.workspace_context.binding && entry.workflow === flow && entry.preload === root.dataset.preloadAsset;
    const preload = restoringTarget ? targetId() : root.dataset.preloadAsset;

    if (preload) {
      const owner = data.teams.find(t => t.assets.some(a => a.asset_id === preload));
      if (!owner || (flow === 'shop' && owner.roster_id !== active) || (flow === 'trade_for' && owner.roster_id === active)) {
        entryBlocked = true; message('This asset is not currently owned by the required franchise. Review current ownership or choose another Trade Center entry.', true);
      } else {
        const freshNavigation = !['reload', 'back_forward'].includes(performance.getEntriesByType('navigation')[0]?.type);
        const compatible = session.originWorkflow === flow && (flow === 'shop'
          ? session.requiredOutgoingAsset === preload && !session.requiredIncomingAsset && selected.sent.includes(preload)
          : session.requiredIncomingAsset === preload && !session.requiredOutgoingAsset && selected.received.includes(preload));
        if (!compatible && !restoringTarget) {
          const replaced = selected.sent.length || selected.received.length;
          // Explicit entry targets outrank unrelated restored intent. Exact
          // locks survive within this authorized binding and remain enforced.
          revision++;
          selected.sent = []; selected.received = []; setPartner(0);
          session.originalProposal = null; session.previewProposal = null; session.adoptedProposal = null; session.currentAssessment = null;
          session.adjustmentConstraints = {}; session.originWorkflow = flow;
          session.requiredOutgoingAsset = flow === 'shop' ? preload : null;
          session.requiredIncomingAsset = flow === 'trade_for' ? preload : null;
          if (flow === 'shop') selected.sent = [preload];
          else { setPartner(owner.roster_id); selected.received = [preload]; }
          if (replaced) { const notice = node('p', (flow === 'shop' ? 'Now shopping ' : 'Now pursuing ') + label(asset(preload)) + '. The previous package was cleared. Exact protections are retained.', 'ds-inline-feedback'); notice.id = 'trade-entry-feedback'; el('trade-target').after(notice); }
        } else if (!restoringTarget && flow === 'trade_for') setPartner(owner.roster_id);
        if (flow === 'shop') {
          if (!compatible && !restoringTarget) { session.shopSearchPartner = 0; session.shopPreference = 'best_overall'; session.shopPosition = 'QB'; }
          session.shopScopeAsset = preload;
          // Query refinements represent new navigation only. Reload/history
          // restores the controls actually chosen, not stale URL defaults.
          if (freshNavigation) {
            const query = new URL(location.href).searchParams;
            const explicitPartner = query.get('partner_roster_id'), explicitPreference = query.get('shop_preference');
            if (explicitPartner !== null && (explicitPartner === '0' || (team(Number(explicitPartner)) && Number(explicitPartner) !== active))) { session.shopSearchPartner = Number(explicitPartner); }
            if (explicitPreference !== null && Array.from(el('shop-preference').options).some(o => o.value === explicitPreference)) { session.shopPreference = explicitPreference; }
          }
        }
      }
    }
    if (flow === 'trade_for' && session.requiredIncomingAsset) side = 'sent';
    el('trade-instruction').value = session.adjustmentConstraints.instruction || '';
    el('trade-constraint-asset').value = session.adjustmentConstraints.constraint_asset_id || '';
    if (flow === 'shop') {
      if (!team(session.shopSearchPartner) || session.shopSearchPartner === active) session.shopSearchPartner = 0;
      el('trade-partner').value = session.shopSearchPartner ? String(session.shopSearchPartner) : '';
      if (Array.from(el('shop-preference').options).some(o => o.value === session.shopPreference)) el('shop-preference').value = session.shopPreference;
      if (Array.from(el('shop-position').options).some(o => o.value === session.shopPosition)) el('shop-position').value = session.shopPosition;
    }

    if (flow === 'recommended') {
      try {
        const need = JSON.parse(root.dataset.teamNeed || 'null');
        const restoring = ['reload', 'back_forward'].includes(performance.getEntriesByType('navigation')[0]?.type);
        if (need && Array.from(el('recommendation-position').options).some(o => o.value === need.position)) {
          const manual = restoring && session.teamNeedChoice?.fingerprint === need.fingerprint && session.teamNeedChoice.manual;
          if (!manual) {
            el('recommendation-position').value = need.position;
            session.teamNeedChoice = {fingerprint: need.fingerprint, position: need.position, manual: false};
            el('recommendation-position-origin').textContent = 'From My Team · ' + need.reason + ' Change or clear, then Generate.';
          } else el('recommendation-position-origin').textContent = 'Position filter selected here. My Team’s original suggestion has been changed; choose Generate to search.';
        } else if (root.dataset.teamNeedExpired === 'true') {
          if (restoring && session.teamNeedChoice?.manual) {
            session.teamNeedChoice.fingerprint = null;
            el('recommendation-position-origin').textContent = 'Position filter selected here. My Team’s earlier need is no longer current. Generate rechecks current evidence.';
          } else {
            el('recommendation-position').value = ''; session.teamNeedChoice = null;
          }
        }
      } catch (_) { /* An unavailable need never guesses a position. */ }
      previousSearch();
    }
    syncLocks(); el('trade-find').hidden = flow === 'create'; persist(); paint();
    if (data.projection_evidence) latestEvidence.projection_generation = data.projection_evidence.generation;
    if (el('trade-search-readiness') && data.search_readiness) {
      const capacityText = {ready: 'You can start a search.', deferred: 'DTOS is busy preparing league data. Try the search again shortly.', unknown: 'DTOS will check whether it can start a search when you select Generate.'};
      el('trade-search-readiness').textContent = [data.lineup_preparation?.state === 'prepared' ? 'Lineup projections are ready.' : 'Lineup projections are still needed to estimate points. You can compare Market prices.', capacityText[data.search_readiness.state] || data.search_readiness.message].filter(Boolean).join(' ');
      el('trade-search-readiness').dataset.state = data.search_readiness.state;
      if (data.discovery_restriction) {
        el('trade-search-readiness').textContent = data.discovery_restriction;
        el('trade-search-readiness').dataset.state = 'closed';
      }
    }
    if (flow === 'recommended') searchStatus(data.search_readiness && data.search_readiness.state !== 'ready' ? 'Search capacity is temporarily unconfirmed. Generate rechecks it before searching eligible teams; no search has run.' : 'Choose Generate to search eligible teams; choosing a goal is optional.', data.search_readiness && data.search_readiness.state !== 'ready' ? 'deferred' : 'ready');
    if (flow === 'create') operationStatus('', 'ready');
    comparison = window.DTOSOfferComparison.create({node, points: displayPoints, market: displayMarket,
      tray: el('trade-comparison-tray'), panel: el('trade-comparison'),
      getEntries: () => session.comparisonOffers || [], setEntries: rows => {session.comparisonOffers = rows; persist();},
      environment: comparisonEnvironment,
      targetChooser: comparisonTargetChooser,
      selectedBasis: () => ({mode: valuationMode, goal: el('trade-strategy').value}),
      details: (entry, target) => {
        const e = entry.context?.evaluation || {}, d = decisionPresentation(e);
        appendNegotiation(target, e, d, true);
        appendDecisionSummary(target, d);
        appendLineupComparisons(target, e, d.lineup_comparisons, 'Your team', true);
        appendLineupComparisons(target, e, d.partner_lineup_comparisons, 'Their team', true);
        appendRecordedLineups(target, entry.context);
        for (const text of e.major_limitations || []) target.append(node('p', text));
      }});
    if (flow === 'trade_for') searchStatus('Review the goal and target, then choose Find offers.', 'ready');
    if (flow === 'shop') { el('trade-find').textContent = 'Find offers'; searchStatus('Not started. Find offers searches the selected teams; a goal does not fill missing projections.', 'not_started'); }
    if (data.discovery_restriction && ['shop', 'trade_for', 'recommended'].includes(flow))
      searchStatus(data.discovery_restriction, 'closed');
    if (session.currentAssessment && !entryBlocked) showEvaluation(session.currentAssessment.evaluation || {}, session.currentAssessment.opportunity, session.currentAssessment);
    if (session.previewProposal && !entryBlocked) previewOffer({proposal: session.previewProposal});
    if (interruptedNavigation && !entryBlocked) operationStatus('The previous operation stopped when you left. Your exact workspace is retained; Generate or Evaluate explicitly to continue.', 'cancelled');
    window.dtosNavigation?.restoreView();
    if (flow === 'recommended' && root.dataset.teamNeed && root.dataset.teamNeed !== 'null' &&
        !['reload', 'back_forward'].includes(performance.getEntriesByType('navigation')[0]?.type)) {
      // This explicit contextual action lands at its editable filter on phones.
      // Reload/Back retain their existing focus and scroll restoration.
      requestAnimationFrame(() => {
        el('recommendation-position').focus({preventScroll: true});
        root.querySelector('.tw-position-filter').scrollIntoView({block: 'start'});
      });
    }
    const homeOffer = new URL(location.href).searchParams.get('home_offer');
    if (homeOffer && !entryBlocked && !departed && (!['reload', 'back_forward'].includes(performance.getEntriesByType('navigation')[0]?.type) || (!session.adoptedProposal && !session.previewProposal && history.state?.dtosHomeOffer !== homeOffer))) {
      const navigationRevision = revision;
      const requestedStrategy = el('trade-strategy').value;
      const query = new URLSearchParams({front_office: active, offer: homeOffer,
        protected: JSON.stringify(session.protectedAssets), excluded: JSON.stringify(session.excludedAssets)});
      fetch('/api/trades/home-opportunities?' + query, {credentials: 'same-origin'}).then(async response => {
        if (!response.ok) throw new Error('This Home idea expired or its evidence, strategy or protections changed. Your draft is unchanged. Find current ideas on Home.');
        const row = await response.json();
        if (departed || revision !== navigationRevision || requestedStrategy !== el('trade-strategy').value) return;
        try { history.replaceState({...history.state, dtosHomeOffer: homeOffer}, ''); } catch (_) { /* Navigation state may be unavailable. */ }
        previewOffer(row);
      }).catch(error => { if (!departed && revision === navigationRevision) message(error.message, true); });
    }
    if (flow === 'trade_for' && savedOfferId && !departed) openSavedOffer(savedOfferId);

  }).catch(error => {
    operationStatus('Current league assets could not be prepared. Your saved workspace has not been reset.', 'error');
    message(error.message, true);
    const retry = node('button', 'Retry loading workspace'); retry.type = 'button'; retry.onclick = () => location.reload(); el('trade-result').append(retry);
  });
})();
