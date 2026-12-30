function details(l,a,tab,archived=false) {
  const profile=`<div class="profile">${avatar(a,'portrait')}<div><h1 tabindex="-1">${esc(a.name)}</h1><b>${a.pos} · ${a.team} · ${a.status==='Active'?'<span class="green">Active</span>':state(a)}</b><small>${esc(a.owner)} · ${l.name}</small></div></div>`;
  const stats=`<div class="stats"><div><b>${num(a.ppg,1)}</b>PPG</div><div><b>${num(a.proj,1)}</b>PROJ</div><div><b>${num(a.market)}</b>MARKET</div><div><b>${num(a.custom)}</b>CUSTOM</div></div>`;
  const nav=tabs([['player','Overview'],['games','Game log'],['value','Value']],tab,'view');
  const last=a.games?.at(-1),start=a.games?.[0],d=last!=null&&start!=null?last-start:null;
  const bars=a.games?.some(v=>v<0)?`<div class="negative-list">${a.games.map((v,i)=>`<div>W${i+13}<b class="${v<0?'red':''}">${num(v,1)}</b></div>`).join('')}</div>`:a.games?`<div class="bars">${a.games.map((v,i)=>`<div><b>${num(v,1)}</b><span style="height:${v==null?0:Math.abs(v)*78/Math.max(...a.games.map(Math.abs),1)}px" class="${v<0?'minus':(i===3&&d<0?'drop':'')}"></span><small>W${i+13}</small></div>`).join('')}</div>`:'';
  const facts=a.games?`<p>${a.games.filter(v=>v!==null).length} scored games · Weeks 13–16, 2026. PPG includes zero and negative scores. Unobserved games and byes are excluded.</p>`:'<p>No verified scored games.</p>';
  const scoring=card(`<div class="between"><h2>Scoring</h2><small>Weeks 13–16</small></div>${bars}
    ${d==null?'<p>Incomplete scoring history.</p>':`<div class="between"><b class="${d<0?'gold':'green'}">Scoring ${d<0?'down':d>0?'up':'flat'} · ${signed(d)}</b>${go('games:'+a.id,'Game log '+icon('next',16))}</div>`}
    ${fold('games','How is PPG calculated?',facts+`<p>No shared scoring rank is available for this sample. PROJ refers to Week 17.</p>`)}`);
  const m=a.history;
  const value=card(`<div class="between"><h2>Neutral Market</h2><b>${num(a.market)}</b></div>${m?
    `${spark(m,true)}<b class="inline">30 days · ${signed(m.at(-1)-m[0],0)} Market points</b>
      ${fold('market-history','Price history',m.map((v,i)=>`<div class="between">${et(['2026-11-27T16:00:00Z','2026-12-07T16:00:00Z','2026-12-17T16:00:00Z',observation][i])}<b>${v}</b></div>`).join(''))}`:
    '<p>No comparable price history.</p>'}
    ${fold('personal','My DTOS value',`<p>${a.custom==null?'No verified personal price.':num(a.custom)+' Custom · Sample Absolute Slot profile.'} Personal preferences affect only your comparison. Neutral Market stays independent.</p>`)}`);
  const log=card(`<h2>Scored games</h2>${facts}${(a.games||[]).map((v,i)=>`<div class="between rule">Week ${i+13}<b>${v==null?'Not recorded':num(v,1)+' pts'}</b></div>`).join('')}`);
  return profile+stats+nav+grid((a.proj==null?note(a.status==='Active'?'Active · projection missing':a.status+' · no projection','Keep this player separate from verified zero scores.'):a.status==='Questionable'?note('Questionable','Olave locks first at 1 PM EST.'+go('changes','Review linked moves '+icon('next',16),'link')): '')+
    (tab==='games'?log:tab==='value'?value:scoring), (tab==='player'?value:'')+
    go(a.owner===l.club?'lineup':'trade',a.owner===l.club?'View lineup':'Open calculator','primary'));
}
function market(l,tab) {
  const personal=tab==='rankings';
  return head(personal?'My DTOS':'Market',go(personal?'market':'rankings',personal?'Market':'My DTOS','chip'))+
   (personal?note('Custom · Absolute Slot','Read-only sample. Move only what you disagree with in the full editor.','ok'):'')+
   `<label class="search">${icon('search')}<input type="search" id="filter" aria-label="Search Market" placeholder="Search players or picks" autocomplete="off"></label>
    ${tabs(['All','QB','RB','WR','TE','Picks'].map(p=>[p,p]),stateNow.filter||'All','filter','segments filters')}
    <section class="card sheet"><div class="between cols">Sample assets<span>${personal?'CUSTOM · MARKET':'MARKET · 30 days'}</span></div><div id="matches"></div></section>`+
    fold('scope','Prices and coverage',`<p>Sample roster pool · ${et(observation)}. Neutral prices stay separate from your saved order. New eligible assets can enter at Market positions. Retained unsupported rows have no price.</p>`);
}
function marketResults(l,term,filter,personal) {
  const key=personal?'custom':'market';
  return search(Object.values(l.assets).sort((a,b)=>(b[key]??-1)-(a[key]??-1)),term)
    .filter(a=>filter==='All'||a.pos===(filter==='Picks'?'Pick':filter)).map(a=>{
    const m=a.history,change=m?m.at(-1)-m[0]:null;
    return line(a,null,`<b>${num(a[key])}</b>${personal?`<span class="delta">${num(a.market)}</span>`:spark(m)+`<span class="delta ${change>0?'green':change<0?'gold':''}">${signed(change,0)}</span>`}`);
  }).join('')||'<p>No matches in this sample.</p>';
}
function search(pool,term) {
  const key=term.trim().toLowerCase();
  return pool.filter(a=>[a.name,a.team,a.pos,a.id].join(' ').toLowerCase().includes(key)).sort((a,b)=>
    Number(b.name.toLowerCase().startsWith(key))-Number(a.name.toLowerCase().startsWith(key)));
}
