function gauge(totals,mode='market',raw=false) {
  const label=mode==='market'?'Neutral Market':'Custom · your view';
  const [give,get]=totals;
  const numbers=`<div class="between gauge-head"><b>${num(give)}</b><span>${label}</span><b>${num(get)}</b></div>`;
  if(totals.some(v=>v===null))return numbers+note('Comparison incomplete',mode==='market'?'A selected asset has no verified price.':'A personal price is missing. Neutral prices stay separate.');
  const diff=get-give;
  const {state,offset}=gaugePosition(BigInt(diff),totals.map(v=>BigInt(v)));
  const title=state==='even'?'Even':state==='receive'?'Favors you':'Favors them';
  return `<div class="gauge" data-balance="${state}">${numbers}
    <div class="track" role="img" aria-label="${title}, ${signed(diff,0)} ${label} points"><i style="left:${50+offset}%"></i></div>
    <div class="scale"><span>Favors them</span><span>Even</span><span>Favors you</span></div>
    ${raw?'':`<b class="gap">${diff?'You '+(diff>0?'receive':'send')+' '+num(Math.abs(diff))+' more '+(mode==='market'?'Market':'Custom')+' points':'Even · equal raw totals'}</b>`}</div>`;
}
function packages(l,ids,mode) {
  const sides=ids.map(keys=>keys.map(k=>l.assets[k]));
  return {sides,totals:sides.map(side=>!side.length||side.some(a=>a[mode]==null)?null:side.reduce((sum,a)=>sum+a[mode],0))};
}
function tradeHeader(tab) {
  return head('Trade Center',btn('menu:states','Examples '+icon('down',16),'chip'))+
    tabs([['trade','Calculator'],['find','Find trades'],['saved','Saved']],tab);
}
function assetList(side,index,mode,editable=false,frozen=false) {
  return side.map(a=>{
    const title=`${avatar(a)}<span class="identity"><b>${esc(a.name)}</b><small>${a.pos==='Pick'?esc(a.origin):a.pos+(editable?'':' · '+a.team)}</small></span><b>${num(a[mode])}</b>`;
    return `<div class="asset">${go((frozen?'archive':a.pos==='Pick'?'pick':'player')+':'+a.id,title+(editable?'':icon('next',16)),'open-asset')}
    ${editable?btn('remove:'+index+':'+a.id,icon('x',18),'remove',`aria-label="Remove ${esc(a.name)}"`):''}</div>`;
  }).join('');
}
function calc(l) {
  const draft=drafts[l.i], {ids,mode}=draft;
  const {sides,totals}=packages(l,ids,mode);
  const missing=sides.flat().filter(a=>a[mode]==null);
  const complete=ids.every(s=>s.length>0);
  return tradeHeader('trade')+`<div class="between pair"><b>${l.club}</b>${icon('trade')}<b>${l.partner}</b><small>Week 17 · ${settings[l.i].closed?'Deadline passed':'Model only'}</small></div>`+
    grid(`<div class="draft">${sides.map((side,i)=>card(`<div class="between"><h2>${i?'You get':'You send'}</h2><b>${num(totals[i])}</b></div>
        ${assetList(side,i,mode,true)}${btn('add:'+i,icon('plus',16)+' Add asset','add')}`)).join('')}</div>
      ${card(tabs([['market','Neutral Market'],['custom','Custom']],mode,'mode','segments')+
        (complete?gauge(totals,mode):'<p>Select assets on both sides to compare.</p>')+
        (missing.length?`<p class="gold">${missing.map(a=>a.name).join(', ')} · No ${mode==='market'?'Market':'Custom'} price.</p>`:'')+
        (mode==='custom'?fold('neutral','Show raw Market comparison',gauge(packages(l,ids,'market').totals)):'')+
        btn('go:result','Review comparison','primary',complete?'':'disabled'))}`,
    card(`<h2>Saved example</h2><p>What if both sides total 1,166 but one lineup loses 20.05 points?</p>
      ${go('replay','View Burrow result '+icon('next'),'secondary')}
      ${fold('scope','How this preview works',`<p>Local arithmetic on sample prices only. No offers, provider requests or new lineup evaluations. Week ${l.deadline} is the sample deadline.</p>${btn('reset','Restore starting draft','secondary')}`)}`));
}
function picker(l,index,term='') {
  const d=drafts[l.i];
  const used=new Set(d.ids.flat());
  const pool=(index?l.other:l.own).filter(id=>!used.has(id)).map(id=>l.assets[id]);
  const selected=stateNow.kind||'Players';
  const ranked=search(pool,term);
  const found=term?ranked:ranked.filter(a=>(a.pos==='Pick')===(selected==='Picks'));
  const render=a=>btn('choose:'+index+':'+a.id,`${avatar(a)}<span class="identity"><b>${a.name}</b><small>${a.pos==='Pick'?a.origin+' · Held by '+a.owner:a.team+' · '+a.pos} ${state(a)}</small></span><b>${num(a[d.mode])}</b>${icon('plus',24)}`,'row add-row');
  return (term?found.map(render).join(''):groups.map(pos=>{
    const items=found.filter(a=>a.pos===pos).sort((a,b)=>(b.market??-1)-(a.market??-1));
    return items.length?`<h3>${pos==='Pick'?'Draft picks':pos}</h3>${items.map(render).join('')}`:'';
  }).join(''))||'<p>No more matching assets on this side.</p>';
}
function impact(you,them,title) {
  return `<div class="impacts"><div>Your lineup<b class="green">${signed(you,2)}</b></div><div>Their lineup<b class="${them<0?'gold':'green'}">${signed(them,2)}</b></div></div><small class="middle">${title}</small>`;
}
function packageRows(l,ids,mode,frozen=false) {
  const {sides,totals}=packages(l,ids,mode);
  return card(sides.map((side,i)=>`<div class="between"><h2>${i?'You receive':'You send'}</h2><b>${num(totals[i])}</b></div>${assetList(side,i,mode,false,frozen)}`).join(`<div class="exchange">${icon('trade',19)}</div>`),'packages');
}
function assessment(l,frozen=false) {
  const {ids,mode='market'}=frozen?replay:stateNow.snapshot;
  const {totals}=packages(l,ids,mode);
  const raw=packages(l,ids,'market').totals;
  const comparison=card(gauge(raw,'market',frozen)+
    (mode==='custom'?gauge(totals,mode):'')+
    (frozen?impact(...replay.impacts,'Week 12 · projected change')+
    note('Hold · expect pushback','Their lineup loses 20.05 projected points.')+
    go('alternative','Compare alternatives','primary')+
    fold('partner','Partner consequences',`<p>Burrow is the highest-priced asset at 776. Their replacement plan costs 20.05 now and 14.26 per week on average. A third adds flexibility, with no immediate scoring.</p>
      ${go('alternative','Review alternative construction','secondary')}`):
    note('Price comparison only','No lineup or partner verdict for this draft.'))+
    fold('method','What Even means','Raw prices within 5% of the larger package count as Even. The bar says nothing about starter quality, willingness to accept or lineup fit.'));
  return head(frozen?'Saved trade':'Trade comparison',badge(frozen?'Historical · Hold':'Preview',frozen?'gold':''))+
    `${frozen?'<div class="early-risk gold">Even prices · Seller loses 20.05 projected points</div>':''}
    <div class="pair between"><b>${l.club}</b>${icon('trade')}<b>${frozen?replay.partner:l.partner}</b><small>${frozen?'W12 · Best Ball · Closed':'W17 · Deadline passed'}</small></div>`+
    grid(packageRows(l,ids,mode,frozen)+ (frozen?'<div class="decision-result">'+comparison+'</div>':comparison), frozen?
    card(`<h2>Counterparty limited</h2><p>Weekly projections · Weeks 12–15</p>${impact(...replay.weekly,'Average across four unique weeks')}
    ${fold('moves','See who moves',`<p><b>Tankers · 43.00 to 58.10</b><br>Nix 18 and Young 15 give way to Burrow 35.10 and the reserve QB 13. The RB slot stays at 10.</p><p><b>Crayon Eaters · 64.10 to 44.05</b><br>Burrow 35.10, QB 19 and Skattebo 10 become QB 19, Nix 18 and RB 7.05. Young stays on the bench.</p>`)}
    ${fold('origin','Original evidence and limits',`<p>Controlled Week 12 replay · Best Ball, QB, Superflex and RB. Sample date ${et(recorded)}. The pick belongs to original club 1, Tankers. Package quality limits the return even at equal prices. No additional active spots required.</p><p>Original Neutral assessment. Custom values and actual outcomes were not recorded. No new evaluation.</p>`)}`):
    card(`<h2>Keep exploring</h2>${action('trade','Edit the draft')+action('replay','Open the separate saved example')}`));
}
// A dedicated adapter avoids borrowing current player statistics in retained evidence.
function archiveLeague() {
  const assets={};
  for(const [id,market] of Object.entries({nix:480,young:475,'2028-R3-1':211,burrow:776,cam:390})) {
    const [name,pos,team,photo]=base[id]||['2028 3rd','Pick','Tankers',null];
    assets[id]={id,name,pos,photo,market,team:pos==='Pick'?'Tankers':'W12',origin:'Tankers',owner:replay.ids[0].includes(id)?replay.club:replay.partner};
  }
  return {...replay,assets};
}
function archiveAsset(id) {
  const a=archiveLeague().assets[id];
  return head('Recorded asset',badge('Week 12'))+
    card(`<div class="profile">${avatar(a,'portrait')}<div><h2>${a.name}</h2>${a.owner} · ${a.pos}</div></div>
    <div class="between"><b>Neutral Market</b><h2>${a.market}</h2></div>
    <p>${a.pos==='Pick'?'2028-R3-1 · Tankers own their original third. Slot unknown.':'Recorded price in the Burrow example. No current information added.'}</p>
    ${btn('back','Back to saved trade','primary')}`);
}
function tradeCase(l,key) {
  if(key==='saved')return tradeHeader('saved')+card(`<h2>Historical examples</h2><p>Separate from ${l.club}’s active draft. No new evaluation.</p>${action('replay','Burrow · 1,166 each','Week 12 · Counterparty limited')+action('compare','Compare constructions')+action('scenario','Scenario preview')}`);
  if(key==='find')return tradeHeader('find')+card(`<h2>Win Now</h2>
    <p>${l.name} · Week 17 · Deadline passed after Week ${l.deadline}.</p>
    ${btn('search-off','Find trades','secondary','disabled')}
    ${action('empty','Review an empty search','Archived example · separate clubs')+action('overpay','Why an offer was rejected')+action('trade','Open calculator')}`);
  if(key==='empty')return head('No recommended offers',badge('Archive'))+card(`<h2>Protect the other lineup</h2><p>In this bounded Win Now example, a tested deal costs the other lineup 11.37 points per week. Try replacing that production or choosing another partner.</p>
    ${fold('rejected','See rejected example',`<p>Club 2 sends C.J. Stroud and its 2028 and 2029 fourths for Club 6’s Jaxon Smith-Njigba. Weekly change +13.07 for you, −11.37 for them. Rejected · historical sample only.</p>${gauge([931,919])}`)}
    ${go('trade','Try a different draft','primary')}`);
  if(key==='overpay')return head('Rejected offer')+card(`<h2>Hold your starter</h2><p>Example · A 995-point asset for 75 in return.</p>${gauge([995,75])}${note('Severe overpayment','Do not send. Start again with a comparable asset.')+go('trade','Build a new comparison','primary')}`);
  if(key==='scenario')return head('Scenario preview')+card(`<h2>Tankers · After the trade</h2><p>Week 12 · Automatic lineup. Burrow and the reserve QB project for 48.10 together. With RB production the total is 58.10. One fewer future third.</p>${note('Read-only example','No roster change or reevaluation.')+go('replay','View original trade','primary')}`);
  return head(key==='compare'?'Compare packages':'Negotiation options')+grid(card(`<h2>Keep your third</h2><p>Negotiation only · Nix and Young for Burrow and Skattebo</p>${gauge([955,1166])}
    <p>You retain the 2028 third worth 211. This reduces the seller’s return. Ask about a starter they can use before adding picks.</p>
    ${fold('extra','What does the extra 211 buy?',`<p>The original third restores Market parity. It leaves the seller’s Week 12 loss intact. Walk away if a production replacement is unavailable.</p>`)}
    ${go('replay','Review original offer','primary')}`),
    card(`<h2>Expensive · exploratory</h2><p>Illustrative price test only. Adding a 454-point first on top of the original offer would put 1,620 against 1,166.</p>
      ${gauge([1620,1166])}${note('Do not send','A first costs future flexibility. Ownership and lineup fit are unverified for this variation.')}
      ${action('scenario','See original roster scenario')}`));
}
