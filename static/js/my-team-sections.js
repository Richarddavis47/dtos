/* Keep section links usable as ordinary anchors without scripting. */
(() => {
  const team = document.querySelector('[data-my-team-sections]');
  if (!team) return;
  const panels = Array.from(team.querySelectorAll('[data-team-section]'));
  const links = team.querySelectorAll('.thq-tabs a');

  let shownHash;

  const filter = team.querySelector('.club-search');
  if (filter) {
    const field = filter.querySelector('input');
    const rooms = [...team.querySelectorAll('#full-roster .thq-room')].map(room => ({
      room, players: [...room.querySelectorAll('.thq-player')].map(node => {
        const copy = node.querySelector('.player-summary-copy');
        const chip = copy.querySelector('.ds-position');
        // Search fields independently. WR next to BUF must never match RB.
        const position = (chip?.dataset.position || chip?.textContent || '').toLowerCase();
        const walker = document.createTreeWalker(copy, NodeFilter.SHOW_TEXT);
        const fields = [];
        while (walker.nextNode()) fields.push(walker.currentNode.data);
        return {node, position, terms: fields.join(' ').toLowerCase()};
      })
    }));
    const applyFilter = () => {
      const query = field.value.trim().toLowerCase();
      const byPosition = ['qb', 'rb', 'wr', 'te', 'def'].includes(query);
      let count = 0;
      for (const {room, players} of rooms) {
        const before = count;
        for (const {node, terms, position} of players) {
          node.hidden = byPosition ? position !== query : !terms.includes(query);
          if (!node.hidden) count++;
        }
        room.hidden = Boolean(query && count === before);
      }
      team.querySelector('.club-count').textContent = query
        ? count ? String(count) + ' matching ' + (count === 1 ? 'player' : 'players') : 'No players match. Clear the search to see your roster.'
        : '';
    };
    filter.hidden = false;
    field.addEventListener('input', applyFilter);
    addEventListener('pageshow', applyFilter);
    applyFilter();
  }

  function showSection() {
    shownHash = location.hash;
    const target = document.getElementById(location.hash.slice(1));
    const section = target && team.contains(target) && target.closest('[data-team-section]');
    const missingWeek = !target && /^#bye-week-(?:[1-9]|1[0-8])$/.test(location.hash);
    const selected = section || (missingWeek && document.getElementById('team-byes')) || panels[0];
    if (section && target !== section) {
      // Deep links also expose evidence nested inside a closed disclosure.
      for (let node = target; node !== section; node = node.parentElement) {
        if (node.tagName === 'DETAILS') node.open = true;
      }
      if (target.id === 'my-team-submitted') document.getElementById('my-team-submitted-details').open = true;
      if (target.id === 'full-roster') document.getElementById('my-team-roster').open = true;
    }
    for (const panel of panels) panel.hidden = panel !== selected;
    for (const link of links) {
      if (link.hash === '#' + selected.id) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    }

    if (section && target !== section) {
      // Finish the jump during selection so a later keyboard focus can scroll
      // to its own control without a pending jump pulling it off screen.
      target.scrollIntoView({block: 'start', behavior: 'instant'});
    }
  }

  showSection();
  addEventListener('hashchange', () => {
    if (location.hash !== shownHash) showSection();
  });
  addEventListener('click', event => {
    if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest?.('a[href^="#"]');
    const target = link && document.getElementById(link.hash.slice(1));
    if (!target || !team.contains(link) || !team.contains(target) || !target.closest('[data-team-section]')) return;
    // The normal document click handler has recorded the prior view. Finish
    // this fragment jump now so hashchange cannot interrupt the next focus.
    event.preventDefault();
    location.hash = link.hash;
    showSection();
  });
})();
