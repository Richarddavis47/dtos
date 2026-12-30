function home(l) {
  const {quiet,review}=settings[l.i], urgent=!quiet&&!l.i, a=l.assets;
  const first=urgent?card(`<div class="between"><h2>Before kickoff</h2><b class="gold inline">${icon('clock',17)} Sun · 1 PM EST</b></div>
    <h2 class="hero">Check your receiver</h2>${duo(a.olave,a.brown,'Submitted','If active')}
    <div class="gain">+3.80 projected · 3 linked changes</div>
    <p class="gold"><b>St. Brown is questionable.</b> Olave locks first.</p>
    ${go('changes','Review lineup '+icon('next'),'primary')}`,'decision'):
    card(`<div class="green inline">${icon('check')} Week 17</div><h2 class="hero">${l.automatic?'Best Ball sets your lineup':'Caught up'}</h2><p>${l.automatic?'Check who can cover an absence.':l.i?'No early decision flagged in this snapshot.':'Quiet Home example · review the lineup again if availability changes.'}</p>${go(l.automatic?'depth':'lineup',l.automatic?'Review coverage':'View lineup','primary')}`,'decision');
  const signal=l.own.find(id=>a[id].history && a[id].history.at(-1)!==a[id].history[0]), p=a[signal];
  const delta=p?p.history.at(-1)-p.history[0]:null;
  const changes=review==='off'?`<p>Tracking is off. Visiting won’t start it.</p>${btn('review:normal','Show sample review history','secondary')}`:
    `${review==='stale'?note('A newer review exists','Reload the sample before marking changes.'):''}
    ${review==='done'?'<p>Reviewed on this device for this preview.</p>':
    (p?line(p,null,spark(p.history),'',`Market ${signed(delta,0)}`):'')+
    line(a.rookie,'Rookie WR','','','Active')}
    ${fold('tracking','Review history',`<p>Sample baseline · ${et('2026-11-27T16:00:00Z')}. Current · ${et(observation)}. Opening Home never clears a review.</p>${review==='done'?'':btn('review:'+(review==='stale'?'normal':'done'),review==='stale'?'Reload example':'Mark reviewed in preview','secondary')}`)}`;
  return head('Home',btn('menu:states','Week 17 '+icon('down',16),'chip'))+
    grid(first+matchup(l),card(`<h2>Since your last review</h2>${changes}`)+
      card(action('team','My Team','Roster, depth and picks')+action('trade','Trade Calculator','Model an offer · deadline passed')+action('league',icon('league')+' League standings'))+
      btn('menu:states','Preview states '+icon('down',16),'secondary'));
}
function teamHeader(l,tab) {
  return `<div class="club">${crest(l.club)}<div><h1 tabindex="-1">${l.club}</h1><b>${l.record} · ${l.format}</b></div></div>`+
    tabs([['team','Overview'],['lineup','Lineup'],['picks','Picks'],['depth','Depth']],tab);
}
function trendPanel(l) {
  return `<div class="playbook"><svg viewBox="0 0 110 68" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 56q48 12 85-41l-12 4m12-4 3 13M24 12l8 8m0-8-8 8m26 1 8 8m0-8-8 8M63 6l8 8m0-8-8 8"/><circle cx="14" cy="40" r="4"/><circle cx="31" cy="34" r="4"/><circle cx="45" cy="40" r="4"/></svg>
  <div><h2>${l.pf>l.avg?'Contend now':'Protect your depth'}</h2><b>${signed(l.pf-l.avg,0)} pts/week vs league average</b>
  <div class="gold inline">${icon('pick',18)} ${l.i?'One 2027 first':'No firsts in 2027 or 2028'}</div></div></div>`;
}
function depthData(l) {
  const starter=l.assets[l.lineup[0]];
  const backup=l.assets[l.i?l.bench[0]:'teamqb'];
  return {starter,backup,loss:backup.proj-starter.proj};
}
function strength(l) {
  const {starter,backup,loss}=depthData(l);
  return card(`<h2>If ${starter.name.split(' ').at(-1)} sits</h2>${duo(starter,backup,'Starter','Reserve')}
  ${action('depth',`<span class="gold">${signed(loss)} pts</span> · See QB depth`)}`);
}
function columns() {
  return `<div class="player cols"><span>Slot</span><span></span><span>Player</span><abbr title="Fantasy points per game">PPG</abbr><abbr title="Week 17 projected points">PROJ</abbr></div>`;
}
function member(a,slot,change=false) {
  return go('player:'+a.id,`<span>${esc(slot)}</span>${avatar(a)}<span class="identity">${esc(a.name)}<small>${a.team} · ${a.pos} ${state(a)} ${change?badge('Change','gold'):''}</small></span><span>${num(a.ppg,1)}</span><b>${num(a.proj,1)}</b>`,'player item '+(change?'highlight':''));
}
function roster(l) {
  const all = groups.slice(0,-1).map(pos=>{
    const items=l.own.map(k=>l.assets[k]).filter(a=>a.pos===pos);
    return items.length?`<h3>${pos}</h3>${columns()}${items.map(a=>member(a,a.slot||(a.status==='Taxi'?'Taxi':'BN'))).join('')}`:'';
  });
  return teamHeader(l,'team')+grid(trendPanel(l)+strength(l)+card(`<h2>Roster alerts</h2>
    ${l.i===2?line(l.assets.hurts,null,'','','Reserve'):l.i?'':line(l.assets.hurts,null,'','','Reserve unavailable')+line(l.assets.herbert,null,'','','No game')}
    ${line(l.assets.rookie,null,'','','Active')}
    ${fold('space','Roster space',meter('Active',l.own.filter(id=>!['Taxi','IR'].includes(l.assets[id].status)&&l.assets[id].pos!=='Pick').length,26)+meter('Taxi',l.bench.filter(id=>l.assets[id].status==='Taxi').length,[6,6,4,3][l.i])+`<p>${l.i===2?'One IR player held separately. ':''}Illustrative 26-player cap. Open bench slots are available. Taxi slots are separate. A future pick takes no active spot today.</p>`)}
    ${action('picks','Draft picks',l.picks.length+' owned')}`),
    card(`<div class="between"><h2>Roster</h2>${go('lineup','View lineup')}</div>${all.join('')}${statKey(l)}`));
}
function statKey(l) {
  return fold('stats','PPG and projections',`<p>PPG averages the available fixture games from Weeks 13–16 in this scoring format. See each game on the player page. PROJ is a separate Week 17 estimate.</p><p>A dash means unavailable. Bench players are marked BN. ${l.automatic?'Automatic scoring uses results after games.':'A projection can change before kickoff.'}</p>`);
}
function lineup(l,tab) {
  const suggested=tab==='suggested',bench=tab==='bench', changed=!l.i;
  const ids=bench?l.bench:l.lineup;
  const controls=tabs(l.automatic?[['lineup','Projected'],['bench','Reserves']]:[['lineup','Submitted'],...(changed?[['suggested','Suggested']]:[]),['bench','Bench']],tab,'go','segments');
  const totals=`<div class="totals"><div>${l.automatic?'Projected':'Submitted'}<b>${num(l.submitted,2)}</b></div>${changed?`<div>Suggested<b>${num(l.total,2)}</b></div><strong>+3.80</strong>`:''}</div>`;
  return teamHeader(l,'lineup')+grid(card(totals+(changed?
    `<p class="gold"><b>St. Brown questionable</b> · 1 PM EST</p>${go('changes','Review 3 linked changes '+icon('next'),'primary')}`:
    `<p>${l.automatic?'Automatic scoring. Projected starters can differ from the final scoring lineup.':'No active change in this sample.'}</p>`))+
    controls+card(columns()+ids.map((id,i)=>member(l.assets[suggested&&changed&&swap[id]?swap[id]:id],bench?'BN':l.slots[i],changed&&!bench&&swap[id])).join('')+statKey(l),'sheet'),
    card(`<h2>Week 17</h2>${action('depth','Check replacement depth')+action('matchup','View matchup')+fold('lock','Locks and coverage',`<p>Sample snapshot · ${et(observation)}. Locked starters stay in place. Blank projections are unknown. No submission to Sleeper.</p>`)}`));
}
function changes(l) {
  return head('Lineup changes',badge('Preview'))+grid(card(`<h2>+3.80 projected points</h2>
    <p>One Week 17 plan · ${num(l.submitted,2)} to ${num(l.total,2)}</p>
    ${note('Decide by Sunday, 1 PM EST','St. Brown is questionable. Keep Olave if you can’t risk a late scratch.')}
    ${Object.entries(swap).map(([out,into],i)=>`<h3>${l.assets[out].slot} ${i?'· linked':badge('Only if active','gold')}</h3>${duo(l.assets[out],l.assets[into],'Submitted','Suggested')}`).join('')}
    ${fold('why','Why these moves?',`<p>St. Brown projects higher at WR if available. Allgeier and the reserve receiver fill the two flex spots. The +3.80 applies to all three moves together. A partial change needs a new check.</p><p>Olave locks at ${et('2026-12-27T18:00:00Z')}. St. Brown plays later at ${et('2026-12-27T21:25:00Z')}.</p>`)}
    ${go('suggested','See suggested lineup','primary')}`),
    card(`<h2>Decision evidence</h2><p>Illustrative players and deadlines reproduce the reported three-change total. The original player list is unverified.</p>
    ${fold('forecast','What the projection tells you',`<p>Projected advantage only. One close call could go either way. No pre-lock delivery or actual outcome is established. Your submitted lineup stays intact.</p>`)}`));
}
function depth(l) {
  const {starter,backup,loss}=depthData(l);
  return teamHeader(l,'depth')+grid(card(`<h2>Protect your QB depth</h2>${duo(starter,backup,'Starter','Backup')}
    <div class="gain gold">${signed(loss)} if ${starter.name} sits</div>
    <p>Only one reserve projects above zero at QB in this sample. Trading him would remove that coverage.</p>
    ${fold('cover','Why this replacement?',`<p>Week 17 · ${backup.name} is on the bench, eligible at QB and projected for ${num(backup.proj,1)}. Holding the other slots fixed costs ${num(-loss,1)} points. This assumes he is available.</p><p>${l.i?'Other slots stay occupied.':'Young already occupies Superflex. Herbert has a bye. Hurts is out. Fields projects for zero.'} A pick adds no immediate production.</p>`)}
    ${go('lineup','Check lineup','primary')}`),
    card(`<h2>Reserves</h2>${columns()}${l.bench.map(id=>member(l.assets[id],'BN')).join('')}${statKey(l)}`));
}
function picks(l) {
  return teamHeader(l,'picks')+grid(card(`<h2>Owned picks</h2><p>Original team · Neutral Market</p>${l.picks.map(id=>line(l.assets[id],null,`<b>${num(l.assets[id].market)}</b>`)).join('')}`),
    card(`<h2>First-round capital</h2><div class="stats">${[2027,2028,2029].map(y=>`<div>${y}<b>${l.picks.some(id=>id.startsWith(y+'-R1'))?'1 pick':'None'}</b></div>`).join('')}</div><p>Extra draft capital can help later. It won’t cover a missing starter this week.</p>`));
}
function pick(l,a) {
  return head(a.name+' round')+card(`<h2 class="inline green">${icon('pick',28)} ${a.origin}</h2><p>Original team · ${a.origin}<br>Current holder · ${a.owner}</p>
  <div class="stats"><div>MARKET<b>${num(a.market)}</b></div><div>CUSTOM<b>${num(a.custom)}</b></div></div>
  ${fold('pick','Exact selection and timing',`<p>${l.name} · ${a.id} · The original club determines this selection. Slot still unknown. Price is a round estimate.</p>`)}
  ${go('trade','Open calculator','primary')}`);
}
function league(l,match=false) {
  const teams=['Kings',l.partner,'Lightning','Tigers',l.club,'Raiders','Sharks','Phoenix','Outlaws','Foxes','River City','Wolves'];
  const ranks=[['12–2','W5'],['11–3','W2'],['11–3','W1'],['10–4','L1'],[l.record,l.streak],['7–7','L1'],['6–8','W2']];
  return head(match?'Matchup':'League',badge('Week 17'))+grid(matchup(l)+(match?
    card(`<h2>Projected starters</h2>${columns()}${l.lineup.map(id=>member(l.assets[id],l.assets[id].slot)).join('')}${statKey(l)}`):
    card(`<h2>Standings</h2><p>Regular season · Selected teams</p><div class="standing cols"><span>#</span><span>Team</span><span>Record</span><span>Streak</span></div>
    ${ranks.slice(0,5).map(([rec,s],i)=>`<div class="standing ${i===4?'mine':''}"><b>${i+1}</b><span>${crest(teams[i])} ${teams[i]}</span><b>${rec}</b><b>${s}</b></div>`).join('')}
    ${fold('standings','Season context',`<p>${l.size} clubs · ${l.format}. ${l.i===2?'Illustrative WR scoring bonus. Includes WR/RB and receiving flex.':l.i===1?'One QB plus kicker and defense scoring.':l.automatic?'Best Ball uses automatic scoring.':'Superflex allows a second QB.'} Six playoff spots. Regular-season order stays separate from this week’s projections.</p>`)}`)),
    trendPanel(l)+card(`<h2>Season report</h2>${meter(l.club,l.pf,180,num(l.pf,1))}${meter('League',l.avg,180,num(l.avg,1))}
    ${fold('average','Where this edge comes from',`<p>Sample regular-season points per week over 14 weeks, compared with all ${l.size} teams. Difference ${signed(l.pf-l.avg)}. A projected lead can change as players lock.</p>`)}
    ${action('depth','Protect your QB depth','See the projected replacement')+action('picks','Review draft capital')+action('lineup',l.automatic?'Automatic scoring':'Submitted lineup')}`));
}
