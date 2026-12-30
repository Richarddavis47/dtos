const destinations={home:'Home',team:'My Team',trade:'Trade',league:'League',market:'Market'};
const sections={home:'home',team:'team',picks:'team',pick:'team',depth:'team',lineup:'team',changes:'team',suggested:'team',bench:'team',matchup:'league',league:'league',market:'market',rankings:'market'};
const app=document.querySelector('#app'),dialog=document.querySelector('dialog'),live=document.querySelector('#status');
let stateNow={index:0,page:'home'}, stack={}, restoreTo=null, pickerSide=0;
const screen=()=>leagues[stateNow.index];
const savedPages=['replay','alternative','compare','archive','scenario'];
function body(l,page,id) {
  switch(page) {
    case 'home':return home(l);
    case 'team':return roster(l);
    case 'picks':return picks(l);
    case 'depth':return depth(l);
    case 'pick':return pick(l,l.assets[id]);
    case 'changes':return changes(l);
    case 'bench':case 'suggested':case 'lineup':return lineup(l,page);
    case 'games':case 'value':case 'player':return details(l,l.assets[id],page);
    case 'trade':return calc(l);
    case 'replay':return assessment(archiveLeague(),true);
    case 'archive':return archiveAsset(id);
    case 'result':return assessment(l);
    case 'league':case 'matchup':return league(l,page==='matchup');
    case 'market':case 'rankings':return market(l,page);
    default:return tradeCase(l,page);
  }
}
function photoReady(img) {if(img.naturalWidth)img.parentElement.classList.add('loaded');}
document.addEventListener('load',e=>{if(e.target.matches?.('.face img'))photoReady(e.target)},true);
document.addEventListener('error',e=>{if(e.target.matches?.('.face img'))e.target.remove()},true);
function subpage() {
  const {page}=stateNow;
  return !['home','team','market','league','trade'].includes(page);
}
function redraw(restore=false) {
  const l=screen(),{page,id}=stateNow;
  const historical=savedPages.includes(page);
  document.title='DTOS · '+(historical?'Historical example':l.name)+' · '+(destinations[page]||page);
  app.dataset.page=page;
  app.innerHTML=`<a class="sr skip" href="#main">Skip to content</a>
  <header><div class="bar">${go('home',logo,'brand')}
    ${btn('menu:league',esc(l.name)+icon('down',18),'switch','aria-haspopup="dialog"')}
    ${btn('menu:account',icon('person',23),'account','aria-label="Preview account and tools" aria-haspopup="dialog"')}
  </div></header>
  <main id="main"><div class="context">${subpage()?btn('back',icon('back',16)+' Back','link'):''}
    <span>Sample data · ${historical?'Separate replay · Tankers':l.club+' · '+l.format}</span></div>
    ${body(l,page,id)}
    <footer>${page==='home'?'':btn('menu:states','Preview states','link')}<span>Read-only · simulated league data</span>
    <span>${portraitsEnabled?'':'Offline edition · silhouettes · '}${historical?'Historical record':'Week 17 · '+et(observation)}</span></footer>
    </main>
    <nav aria-label="Primary"><div>${Object.entries(destinations).map(([key,label])=>btn('go:'+key,icon(key,24)+label,'',key===stateNow.nav?'aria-current="page"':'')).join('')}</div></nav>`;
  if(document.querySelector('#filter')) {
    document.querySelector('#filter').value=stateNow.term||'';
    updateResults();
  }
  if(restore) {
    for(const el of app.querySelectorAll('[data-proof]'))el.open=stateNow.opened?.includes(el.dataset.proof)||false;
  }
  for(const img of app.querySelectorAll('img'))if(img.complete)photoReady(img);
  const button=restore&&[...app.querySelectorAll('[data-do], [data-proof] summary,input')].find(el=>focusKey(el)===stateNow.focus);
  (button||app.querySelector('h1')).focus({preventScroll:true});
  window.scrollTo(0,restore?stateNow.scroll||0:0);
  live.textContent=app.querySelector('h1').textContent+' · '+l.name;
}
const focusKey=el=>el?.dataset?.do||el?.id||el?.parentElement?.dataset.proof;
function snapshot(el) {
  return {...stateNow,focus:focusKey(el||document.activeElement),scroll:scrollY,opened:[...app.querySelectorAll('details[open]')].map(e=>e.dataset.proof)};
}
function push(page,id,index=stateNow.index,origin=null) {
  stack[history.state?.slot||0]=snapshot(origin);
  const nav=sections[page]||(['player','games','value'].includes(page)?stateNow.nav:'trade');
  stateNow={page,id,index,nav};
  if(page==='result') {
    const d=drafts[index];
    stateNow.snapshot={mode:d.mode,ids:copies(d.ids)};
  }
  const slot=(history.state?.slot||0)+1;
  for(const index of Object.keys(stack))if(+index>=slot)delete stack[index];
  stack[slot]=stateNow;
  if(slot>64)delete stack[slot-64];
  currentSlot=slot;
  history.pushState({slot},'','#'+page);
  redraw();
}
window.addEventListener('popstate',ev=>{
  if(dialog.open)dialog.close();
  stack[currentSlot]=snapshot();
  const slot=ev.state?.slot;
  currentSlot=slot||0;
  stateNow=stack[slot]||stack[0];
  redraw(true);
});
function updateResults() {
  const root=document.querySelector('#matches');
  root.innerHTML=marketResults(screen(),stateNow.term||'',stateNow.filter||'All',stateNow.page==='rankings');
  live.textContent=root.querySelectorAll('button').length+' matching assets';
}
function showMenu(key,origin) {
  const l=screen(), s=settings[l.i];
  let title,html;
  if(key==='league'){
    title='Switch league';
    html=leagues.map(t=>btn('switch:'+t.i,`${crest(t.club)}<span><b>${t.name}</b><small>${t.club} · ${t.format} · ${t.size} teams</small></span>${t===l?icon('check',22):icon('next',17)}`,'choice '+(t===l?'green':''),t===l?'aria-current="true"':'')).join('');
  }else if(key==='account'){
    title='Preview account';
    html=`<p>${l.name} · ${l.club}. Disposable examples only. No updates to DTOS or Sleeper.</p>`+
      action('rankings','My DTOS','Custom pricing')+action('league','Season report')+action('saved','Historical trade examples')+
      btn('menu:states','Browse preview states','primary');
  }else if(key==='states') {
    title='Preview states';
    html=`<p>Sample data · changes last in this tab only.</p>${action('replay','Saved Burrow result','Even Market · seller objection')+action('alternative','Negotiation and high cost')+action('overpay','Severe overpayment')+action('empty','Empty search')+action('find','Deadline passed')}
      ${l.i?'':btn('quiet',s.quiet?'Show active decision':'Show quiet Home','secondary')+btn('missing','See missing Custom price','secondary')}
      ${btn('menu:badges','Availability key','secondary')}
      ${btn('review:off','Tracking off','secondary')+btn('review:stale','Stale review conflict','secondary')+btn('failure','Load error and recovery','secondary')}`;
  }else if(key==='badges'){
    title='Availability key';
    html=Object.entries({Active:'Listed active',Questionable:'May miss kickoff',Doubtful:'Unlikely to play',Out:'Unavailable',IR:'Injured reserve',Taxi:'Outside active roster',Suspended:'Unavailable',Bye:'No game',Locked:'Kickoff passed','No PROJ':'Missing forecast, not zero',Conditional:'Depends on availability',Submitted:'In your lineup',Suggested:'Preview only',BN:'Bench','Open spot':'No player selected','Limited evidence':'Incomplete support','Pending':'Awaiting data','—':'No supported value',Historical:'Recorded evidence'}).map(([name,meaning])=>`<div class="between rule">${badge(name)} ${meaning}</div>`).join('');
  }else if(key==='error'){
    title='Sample refresh failed';
    html=`<div role="alert">Your previous view is still available. No changes were saved.</div>${btn('retry','Retry sample load','primary')}`;
  }else{
    title='Add from '+(pickerSide?l.partner:l.club);
    html=`<label class="search">${icon('search')}<input id="query" autocomplete="off" aria-label="Search owned assets" type="search" placeholder="Search players or picks"></label>
      ${tabs([['Players','Players'],['Picks','Picks']],stateNow.kind||'Players','kind')}
      <small>${drafts[l.i].mode==='market'?'Neutral Market':'Your Custom values'} · Already selected assets excluded</small>
      <div id="options" aria-live="polite">${picker(l,pickerSide)}</div>`;
  }
  dialog.innerHTML=`<div class="between"><h2 id="sheet-name">${title}</h2>${btn('close',icon('x'),'close','aria-label="Close"')}</div>${html}`;
  if(!dialog.open){restoreTo=origin;dialog.showModal()}
  dialog.scrollTop=0;
  (dialog.querySelector('input')||dialog.querySelector('.close')).focus({preventScroll:true});
}
function closeMenu() {
  if(dialog.open){dialog.close();restoreTo?.focus({preventScroll:true})}
}
document.addEventListener('input',e=>{
  if(e.target.id==='query') {
    const root=dialog.querySelector('#options');
    root.innerHTML=picker(screen(),pickerSide,e.target.value);
    root.setAttribute('aria-label',root.querySelectorAll('button').length+' matches');
  }
  if(e.target.id==='filter'){stateNow.term=e.target.value;updateResults()}
});
document.addEventListener('click',e=>{
  if(e.target.closest('.skip')){e.preventDefault();app.querySelector('h1').focus();return}
  const el=e.target.closest('[data-do]');
  if(!el)return;
  const [command,key,id]=el.dataset.do.split(':');
  const l=screen(),d=drafts[l.i],s=settings[l.i];
  if(command==='menu')return showMenu(key,el);
  if(command==='add'){pickerSide=Number(key);stateNow.kind='Players';return showMenu('add',el)}
  if(command==='kind'){stateNow.kind=key;showMenu('add',el);dialog.querySelector('[data-do="kind:'+key+'"]').focus();return}
  if(command==='failure')return showMenu('error',el);
  if(command==='retry'){
    dialog.innerHTML='<h2 id="sheet-name" role="status">Loading sample…</h2>';
    setTimeout(()=>{if(dialog.open&&dialog.textContent.includes('Loading sample')){closeMenu();live.textContent='Sample restored'}},500);
    return;
  }
  const origin=dialog.open?restoreTo:el;
  closeMenu();
  if(command==='close')return;
  if(command==='back')return currentSlot?history.back():push(stateNow.nav);
  if(command==='go')return push(key,id,l.i,origin);
  if(command==='view')return push(key,stateNow.id);
  if(command==='switch'){
    if(+key!==l.i)push('home',null,+key,origin);
    return;
  }
  if(command==='quiet'){s.quiet=!s.quiet;return push('home',null,l.i,origin)}
  if(command==='review'){s.review=key;return push('home',null,l.i,origin)}
  if(command==='missing'){drafts[0]={...initialDraft(l),mode:'custom'};return push('trade',null,0,origin)}
  stateNow=snapshot(origin);
  const focus=key=>{stateNow.focus=key};
  if(command==='filter')stateNow.filter=key;
  if(command==='mode')d.mode=key;
  if(command==='reset'){drafts[l.i]=initialDraft(l);focus('mode:market')}
  if(command==='choose'||command==='remove'){
    const ids=d.ids[+key];
    if(command==='choose'&&!d.ids.flat().includes(id)&&(key==='1'?l.other:l.own).includes(id))ids.push(id);
    if(command==='remove'&&ids.includes(id))ids.splice(ids.indexOf(id),1);
    focus('add:'+key);
  }
  redraw(true);
  if(command==='choose'||command==='remove')live.textContent=l.assets[id].name+(command==='choose'?' added':' removed');
});
let currentSlot=0;
history.scrollRestoration='manual';
// Only public fixture destinations may seed a preview. Never accept arbitrary asset IDs or markup.
const start=location.hash.slice(1);
const landing=['home','team','lineup','changes','player','trade','replay','league','picks','market','empty','depth','alternative','saved','rankings'].includes(start)?start:'home';
stateNow.page=landing;
if(landing==='player')stateNow.id='brown';
stateNow.nav=landing==='player'?'team':sections[landing]||'trade';
stack[0]=stateNow;
history.replaceState({slot:0},'','#'+landing);
redraw();
