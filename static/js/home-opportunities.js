/* Read completed, scoped canonical searches. Discovery is an explicit action. */
(() => {
  'use strict';
  const root = document.getElementById('home-opportunities');
  if (!root) return;
  const status = document.getElementById('home-opportunity-status'), cards = document.getElementById('home-opportunity-cards');
  const find = document.getElementById('home-find-ideas'), rid = Number(root.dataset.frontOffice);
  const reload = document.getElementById('home-reload-opportunities');
  const priority = document.getElementById('home-priority');
  const teamUrl = '/teams/' + rid;
  const priorityMessages = {
    ready: ['No clear priority right now', 'No urgent move in the latest brief. Check My Team for comparisons outside the 48-hour lock window.'],
    insufficient_evidence: ['Not enough team data yet', 'Open My Team to see which details are available.'],
    error: ['Team brief couldn’t load', 'Review My Team or reload Home to try again.'],
    source_changed: ['Team data changed', 'Review My Team or reload Home to see the latest brief.'],
    loading: ['Checking your next step', 'Your team brief is being refreshed.'],
    context_changed: ['Your team selection changed', 'Reload Home to review the selected franchise.'],
    expired: ['Lineup advice needs a recheck', 'The lineup check expired. Open My Team to recheck it.'],
  };
  let priorityExpiry, displayedPriority;
  // The checklist and the brief have different preparation lifecycles.
  // Never let a later inventory suggestion erase an open lineup concern.
  const watch = priority?.querySelector('[data-checklist-until],[data-needs-recheck]');
  // Keep the risk separate from its expiring DOM and from async brief markup.
  // Only a newly rendered Home, a changed scope or the last known lock clears it.
  let recheck = watch?.hasAttribute('data-needs-recheck') || false;
  let endOfWatch = Date.parse(watch?.dataset.watchUntil) - Date.parse(watch?.dataset.verified);
  let scopeChanged = false;
  const duration = Date.parse(watch?.dataset.checklistUntil) - Date.parse(watch?.dataset.verified);
  const elapsed = () => Math.max(performance.now(), Date.now() - performance.timeOrigin);
  function expireWatch() {
    if (!watch?.isConnected || elapsed() < duration) return;
    showPriority(null, 'expired');
    document.querySelectorAll('.home-playoff [data-live-watch]').forEach(e => e.hidden = true);
  }
  if (recheck && Number.isFinite(endOfWatch)) {
    priorityExpiry = setTimeout(() => showPriority(null, 'ready'), Math.max(0, endOfWatch - elapsed() + 5));
  }
  if (watch && !recheck) {
    setTimeout(expireWatch, Math.max(0, duration - elapsed()));
    addEventListener('pageshow', expireWatch);
    document.addEventListener('visibilitychange', expireWatch);
  }
  function showPriority(item, state, requestStartedAt, gap) {
    if (!priority) return;
    if (state === 'context_changed' || state === 'source_changed') {
      scopeChanged = true;
      recheck = false;
    }
    if (!scopeChanged && watch?.isConnected && state !== 'expired') {
      if (!recheck && elapsed() < duration) return;
      if (recheck && (!Number.isFinite(endOfWatch) || elapsed() < endOfWatch)) return;
      state = 'expired';
      item = null;
    }
    if (state === 'context_changed' || state === 'source_changed') {
      document.querySelectorAll('.home-playoff [data-live-watch]').forEach(e => e.hidden = true);
    }
    const remaining = item?.valid_until
      ? Date.parse(item.valid_until) - Date.parse(item.verified_at) - (performance.now() - requestStartedAt)
      : null;
    if (remaining !== null && (!Number.isFinite(remaining) || remaining <= 0)) {
      item = null;
      state = 'expired';
    }
    if (!scopeChanged && (state === 'expired' || item?.recheck)) {
      recheck = true;
      if (item?.recheck) endOfWatch = Date.parse(item.watch_until) - Date.parse(item.verified_at) + requestStartedAt;
    }
    if (recheck && Number.isFinite(endOfWatch) && elapsed() >= endOfWatch) {
      recheck = false;
      if (item?.recheck || state === 'expired') {item = null; state = 'ready';}
    } else if (recheck && !item?.recheck) {
      item = null;
      state = 'expired';
    }
    if (recheck) document.querySelectorAll('.home-playoff [data-live-watch]').forEach(e => e.hidden = true);
    clearTimeout(priorityExpiry);
    if (item && remaining !== null) priorityExpiry = setTimeout(
      () => showPriority(null, 'expired'), remaining);
    if (recheck && Number.isFinite(endOfWatch) && endOfWatch > elapsed()) {
      priorityExpiry = setTimeout(() => showPriority(null, 'ready'), endOfWatch - elapsed() + 5);
    }
    const nextPriority = JSON.stringify([item?.title, item?.lineup_pair, item?.reason, item?.action, item?.href, item?.context, item?.kickoff_at, state, gap]);
    if (nextPriority === displayedPriority) return;
    displayedPriority = nextPriority;
    const heading = document.createElement('h3'), reason = document.createElement('p');
    const link = document.createElement('a');
    const [title, explanation] = priorityMessages[state] || priorityMessages.ready;
    const section = priority.closest('.home-first');
    section?.classList.toggle('hq-routine', !item?.kickoff_at && !recheck && state !== 'expired');
    const label = document.getElementById('home-first-heading');
    if (label) label.textContent = item ? 'Do this first' : 'Team brief';
    heading.textContent = item?.title || title;
    reason.textContent = item?.reason || (state === 'insufficient_evidence' && gap) || explanation;
    link.textContent = item?.action || 'Open My Team';
    link.href = item?.href || teamUrl + (state === 'expired' ? '#team-lineup' : '');
    link.className = 'ux-primary-action';
    link.dataset.dtosAction = 'primary';
    const focused = priority.contains(document.activeElement);
    priority.replaceChildren(heading, reason, link);
    if (item?.lineup_pair?.length === 2 && priority.closest('.dt8')) {
      const pair = document.createElement('div');
      pair.className = 'club-pair';
      item.lineup_pair.forEach(({name, player_id: id}, index) => {
        const player = document.createElement('div');
        const photo = document.createElement('span');
        photo.className = 'club-photo';
        const fallback = document.createElement('span');
        fallback.className = 'player-headshot-fallback';
        photo.append(fallback);
        if (/^[1-9][0-9]*$/.test(id)) {
          const headshot = new Image(44, 44);
          headshot.alt = '';
          headshot.addEventListener('error', () => { headshot.hidden = true; });
          headshot.src = 'https://sleepercdn.com/content/nfl/players/' + id + '.jpg';
          photo.append(headshot);
        }
        const copy = document.createElement('span');
        const label = document.createElement('small');
        label.textContent = index ? 'Suggested' : 'Submitted';
        copy.append(label, name);
        player.append(photo, copy);
        if (index) pair.append('→');
        pair.append(player);
      });
      heading.after(pair);
    }
    const deadline = new Date(item?.kickoff_at);
    if (/(Z|[+-]\d{2}:\d{2})$/.test(item?.kickoff_at) && Number.isFinite(deadline.getTime())) {
      const time = document.createElement('time');
      time.dateTime = item.kickoff_at;
      time.textContent = new Intl.DateTimeFormat('en-US', {timeZone: 'America/New_York', weekday:'short', hour:'numeric', minute:'2-digit', timeZoneName:'short'}).format(deadline);
      reason.append(' First affected game locks ', time, '.');
    }
    if (item?.context) {
      const note = document.createElement('p');
      note.textContent = item.context;
      priority.append(note);
    }
    if (focused) link.focus({preventScroll:true});
  }
  let context, metadata, displayedIdentity, revision = 0, request, departed = false, invalidated = false;
  const locks = () => {
    try { const saved = JSON.parse(sessionStorage.getItem('dtos-trade-workspace:' + context.binding) || '{}');
      if (saved.endedAtHome) return {protected_assets: [], excluded_assets: []};
      return {protected_assets: saved.protectedAssets || [], excluded_assets: saved.excludedAssets || []};
    } catch (_) { return {protected_assets: [], excluded_assets: []}; }
  };
  const identity = () => JSON.stringify([context?.binding, context && window.dtosStrategy.get(context), context && locks()]);
  const query = () => { const c = context ? locks() : {protected_assets: [], excluded_assets: []};
    return new URLSearchParams({front_office: rid, protected: JSON.stringify(c.protected_assets), excluded: JSON.stringify(c.excluded_assets)}); };
  async function load() {
    if (departed || invalidated) return;
    const run = ++revision; request?.abort(); request = new AbortController(); find.disabled = Boolean(root.dataset.closedWindow);
    if (displayedIdentity && displayedIdentity !== identity()) {
      cards.replaceChildren();
      showPriority(null, 'loading');
    }
    const before = context && identity(), requestStartedAt = performance.now();
    try {
      const response = await fetch('/api/trades/home-opportunities?' + query(), {credentials:'same-origin', signal:request.signal});
      if (response.status === 409) {
        const detail = (await response.json().catch(() => null))?.detail;
        if (run !== revision || departed || (before && before !== identity())) return;
        cards.replaceChildren(); metadata = null; displayedIdentity = null;
        if (detail?.code === 'league_week_outdated') {
          find.disabled = true;
          showPriority({title:'Update your league',reason:detail.message,href:'/',action:'Open league update'}, 'source_changed');
        } else {
          showPriority(null, 'source_changed');
        }
        root.dataset.state = 'source_changed';
        root.dataset.presentation = 'empty';
        status.textContent = 'Team data changed while the brief was loading. Reload Home to check again.';
        return;
      }
      if (!response.ok) throw new Error('Your team brief could not be loaded. Open Trade or try again.');
      const body = await response.json();
      if (run !== revision || departed || (before && before !== identity())) return;
      if (body.workspace_context.roster_id !== rid || (context && body.workspace_context.binding !== context.binding)) {
        cards.replaceChildren(); find.disabled = true; metadata = null;
        showPriority(null, 'context_changed');
        invalidated = true; displayedIdentity = null; reload.hidden = false;
        status.textContent = 'Your active league or franchise changed. Reload Home to see its opportunities.';
        root.dataset.presentation = 'empty'; root.dataset.state = 'context_changed'; return;
      }
      const initial = !context; context = body.workspace_context; metadata = body;
      if (body.strategy !== (window.dtosStrategy.get(context) || '')) { cards.replaceChildren(); return load(); }
      if (initial && (locks().protected_assets.length || locks().excluded_assets.length)) return load();
      const html = body.brief_html ?? body.html;
      if (cards.innerHTML !== html) {
        cards.innerHTML = html;
        document.dispatchEvent(new Event('dtos:home-brief'));
      }
      showPriority(body.priority, body.priority_state, requestStartedAt, body.priority_limit);
      if (recheck || watch?.isConnected) {
        const caption = cards.querySelector('.home-brief-insight .identity-kicker');
        if (caption?.textContent === 'Next action') caption.textContent = 'Also worth reviewing';
      }
      // Keep the pick evidence in the brief, with a single route to the picks
      // when that exact action has already been promoted to the top of Home.
      const primary = priority?.querySelector('a');
      if (primary?.getAttribute('href') === teamUrl + '#draft-capital') {
        for (const action of cards.querySelectorAll('a.ds-action')) {
          if (action.href === primary.href && action.textContent.replace(/→$/, '').trim() === primary.textContent.trim()) {
            action.remove();
          }
        }
      }
      displayedIdentity = identity(); // Escaped same-origin canonical presentation, no scoring here.
      status.textContent = body.count ? 'Recently completed search · matches the current team and data. These offers have not been submitted.' : body.retained ? (body.reason || 'No supported opportunities in this bounded search.') : 'No current matching search has been completed. Find Trade Ideas when ready.';
      if (!body.source_identity) status.textContent = 'Trade prices are unavailable or changing. Your roster facts are still shown separately. Review My Team or try again shortly.';
      else if (!body.brief_count && 'brief_count' in body) status.textContent = 'No clear move stands out in the team information available. Review My Team or choose Find Trade Ideas. Other trades may still help.';
      if (root.dataset.closedWindow) status.textContent = root.dataset.closedWindow;
      root.dataset.state = body.state;
      root.dataset.presentation = body.brief_count ? 'prepared' : 'empty';
    } catch (error) { if (run === revision && !departed && error.name !== 'AbortError') {
      cards.replaceChildren(); metadata = null; displayedIdentity = null;
      showPriority(null, 'error');
      root.dataset.presentation = 'error'; status.textContent = error.message;
    } }
  }
  find.onclick = async () => {
    if (invalidated || root.dataset.closedWindow) return;
    if (!context || !metadata?.source_identity) return load();
    const run = ++revision, before = identity(), frozen = {...locks()};
    request?.abort(); request = new AbortController(); find.disabled = true;
    status.textContent = 'Searching trade ideas… Home and your draft stay available.'; root.dataset.state = 'loading'; root.dataset.presentation = 'loading';
    const controller = request;
    const timeout = setTimeout(() => controller.abort(), 120000);
    try {
      const response = await fetch('/api/trades/generate', {method:'POST', credentials:'same-origin', signal:request.signal,
        headers:{'Content-Type':'application/json','X-CSRF-Token':metadata.csrf_token},
        body:JSON.stringify({workflow:'recommended', active_roster_id:rid, partner_roster_id:0, strategy:window.dtosStrategy.get(context) || null,
          workspace_context:context, home_source_identity:metadata.source_identity, ...frozen})});
      if (!response.ok) {
        const failure = await response.json().catch(() => ({}));
        const detail = failure.detail || failure;
        const deferred = detail.code === 'trade_capacity_deferred';
        const error = new Error(deferred
          ? 'Trade search is waiting for capacity. Your draft is intact. Try Find Trade Ideas later.'
          : 'Trade search did not finish. Your draft is intact. Try again or open Recommended Trades.');
        error.presentation = deferred ? 'capacity_deferred' : 'failed';
        throw error;
      }
      if (run !== revision || departed || before !== identity()) return;
      await load();
    } catch (error) { if (run === revision && !departed) {
      root.dataset.state = error.name === 'AbortError' ? 'interrupted' : (error.presentation || 'failed');
      root.dataset.presentation = error.presentation === 'capacity_deferred' ? 'deferred' : 'error';
      status.textContent = (error.name === 'AbortError' ? 'Search interrupted or timed out. Your draft is intact; retry explicitly when ready.' : error.message)
        + (cards.children.length ? ' Earlier results remain below; this search did not update them.' : ' No new search result is available.');
    } }
    finally { clearTimeout(timeout); if (run === revision && !invalidated) find.disabled = Boolean(root.dataset.closedWindow); }
  };
  reload.onclick = () => location.reload();
  addEventListener('pagehide', () => { departed = true; revision++; request?.abort(); });
  addEventListener('pageshow', () => { if (departed) { departed = false; load(); } });
  addEventListener('focus', () => { if (!invalidated && context && (!find.disabled || metadata?.strategy !== window.dtosStrategy.get(context))) load(); });
  document.addEventListener('visibilitychange', () => { if (!document.hidden && context && !invalidated) load(); });
  load();
})();
