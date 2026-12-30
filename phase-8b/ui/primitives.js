const paths = {
  home:'M3 10 12 3l9 7v11h-6v-7H9v7H3Z',
  team:'M13 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2 M11.5 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M15 3a4 4 0 0 1 0 8m2 3a5 5 0 0 1 5 5v2',
  trade:'M3 7h17l-4-4m5 14H4l4 4m8-10 4-4M8 13l-4 4',
  league:'M6 3h12v5a6 7 0 0 1-12 0ZM6 5H2v2q0 5 5 5m11-7h4v2q0 5-5 5M12 15v5m-4 1h8',
  market:'M5 10v11h14V10M2 8l2-5h16l2 5a3.3 3.3 0 0 1-6.6 0 3.4 3.4 0 0 1-6.8 0A3.3 3.3 0 0 1 2 8M9 21v-5h6v5',
  next:'M9 6l6 6-6 6',back:'M15 6l-6 6 6 6',down:'M6 9l6 6 6-6',
  clock:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 6v6l4 2',
  person:'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2Z',
  warn:'M10 4 2 19q-1 2 2 2h16q3 0 2-2L14 4q-2-3-4 0ZM12 9v4m0 4h.01',
  pick:'M2 5h20v5a2 2 0 0 0 0 4v5H2v-5a2 2 0 0 0 0-4ZM7 5v2m0 4v2m0 4v2m4-9h7m-7 4h7',
  swap:'M2 12h19m-6-6 6 6-6 6',check:'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 0 1 19 0M7 12l3 3 7-7',
  plus:'M5 12h14M12 5v14',x:'M6 6l12 12M6 18 18 6',search:'M17 10A7 7 0 1 1 3 10a7 7 0 1 1 14 0Zm-1 5 6 6',
  ball:'M2 19C2 8 8 2 20 2q2 0 2 2 0 18-18 18-2 0-2-3Zm7-4 6-6m-4 0 4 4m-6-2 4 4',
  list:'M5 5h15M5 12h15M5 19h15', chart:'M4 20v-5m5 5V9m5 11V4m5 16V7',
  bolt:'M14 2 3 14h8l-1 8 11-13h-9Z'
};
function icon(id,size=20) {
  return `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[id]}"/></svg>`;
}
const logo = `<svg class="mark" viewBox="0 0 141 26" aria-label="DTOS" role="img"><g transform="skewX(-22) translate(11 1)"><path fill="#29ff55" d="M11 2h10v3H10ZM5 10h16v3H4ZM0 18h21v3H-1Z"/><path fill="#fff" fill-rule="evenodd" d="M24 1h17q9 0 9 10v2q0 10-9 10H24Zm8 6v10h7q3 0 3-5t-3-5ZM51 1h25v6h-8v16h-8V7h-9ZM87 1h9q8 0 8 10v2q0 10-9 10h-9q-9 0-9-10v-2Q77 1 87 1Zm2 6q-4 0-4 5t4 5h3q4 0 4-5t-4-5ZM131 1h-17q-8 0-8 7t7 7h8q3 0 1 2h-16v6h17q8 0 8-7t-7-7h-8q-3 0-1-2h16Z"/></g></svg>`;
function crest(name,alt=false) {
  const initials=name.split(' ').map(x=>x[0]).join('');
  return `<svg class="crest" aria-hidden="true" viewBox="0 0 54 59">
    <path fill="#03120c" stroke="currentColor" stroke-width="3" d="M3 11 27 2 51 11v19Q49 45 27 56 5 45 3 30Z"/>
    <path fill="none" stroke="currentColor" d="M8 15 27 8l19 7v15q-2 13-19 21Q10 43 8 30ZM13 40q14-8 28 0M27 35v6m-5-6v5m10-5v5"/>
    <text x="27" y="32" text-anchor="middle" transform="translate(5) skewX(-10)" font-weight="900" font-size="20" fill="white">${esc(initials.length===1?name.slice(0,2).toUpperCase():initials)}</text></svg>`;
}
function esc(v) {return String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;")}
const num=(v,d=0)=>v==null?'—':v.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d}).replace('-','−');
const signed=(v,d=1)=>(v>0?'+':'')+num(v,d);
const et=t=>`<time datetime="${esc(t)}">${esc(window.dtosEasternTime(t))}</time>`;
const btn=(key,html,cls='',attrs='')=>`<button type="button" data-do="${esc(key)}" class="${cls}" ${attrs}>${html}</button>`;
const go=(key,label,cls='link')=>btn('go:'+key,label,cls);
const tabs=(items,active,prefix='go',variant='tabs')=>`<div class="${variant}">${items.map(([key,label])=>btn(prefix+':'+key,label,'',`aria-pressed="${key===active}"`)).join('')}</div>`;
const fold=(id,label,html,cls='')=>`<details data-proof="${id}" class="${cls}"><summary>${label}${icon('down',17)}</summary><div class="proof">${html}</div></details>`;
const note=(title,html,style='caution')=>`<div class="notice ${style}">${icon(style==='ok'?'check':'warn',23)}<div><strong>${title}</strong>${html?`<div>${html}</div>`:''}</div></div>`;
const badge=(label,tone='')=>`<span class="badge ${tone}">${esc(label)}</span>`;
function avatar(a,variant='') {
  if(a.pos==='Pick')return `<span class="ticket" aria-hidden="true">${icon('pick',32)}</span>`;
  const photo=portraitsEnabled && Number.isInteger(a.photo)?`<img alt="" width="96" height="96" loading="lazy" decoding="async" referrerpolicy="no-referrer" src="https://sleepercdn.com/content/nfl/players/${a.photo}.jpg">`:'';
  return `<span aria-hidden="true" class="face ${variant}"><svg viewBox="0 0 52 52"><path fill="#868b93" d="M4 52v-5q0-5 13-9l3-4v-3q-3-2-4-8-3 0-3-6l2-1Q13 3 26 3t11 13l2 1q0 6-3 6-1 6-4 8v3l3 4q13 4 13 9v5Z"/></svg>${photo}</span>`;
}
function state(a) {
  if(a.pos==='Pick')return '';
  return (a.locked?badge('Locked'):'')+(a.status==='Active'?'':badge(a.status,['Out','IR','Suspended'].includes(a.status)?'red':'gold'))+(a.proj==null && a.status==='Active'?badge('No PROJ','gold'):'');
}
function line(a,title,end,extra='',label='') {
  return btn('go:'+ (a.pos==='Pick'?'pick':'player')+':'+a.id,`${avatar(a)}<span class="identity"><b>${title||esc(a.name)}</b><small>${label||esc(a.pos==='Pick'?a.origin:a.pos+' · '+a.team)} ${state(a)}</small></span>${end}${icon('next',16)}`,'row '+extra);
}
const action=(key,label,small='')=>go(key,`<span>${label}${small?`<small>${small}</small>`:''}</span>${icon('next')}`,'action');
function spark(series,large=false) {
  if(!series||series.some(v=>v==null))return '';
  const min=Math.min(...series), delta=series.at(-1)-series[0], range=Math.max(1,Math.max(...series)-min);
  const points=series.map((v,i)=>[4+i*112/(series.length-1),34-(v-min)*29/range]);
  return `<svg role="img" aria-label="Market history ${series.join(', ')}" class="spark ${large?'wide':''} ${delta<0?'gold':delta===0?'':'green'}" viewBox="0 0 120 40"><path fill="currentColor" opacity=".09" d="M4 38 L${points.join(' ')} V38Z"/><polyline points="${points.join(' ')}" fill="none" stroke="currentColor" stroke-width="${large?1.4:3.6}" stroke-linejoin="round" stroke-linecap="round"/>${points.map(([x,y])=>`<circle cx="${x}" cy="${y}" r="2" fill="currentColor"/>`).join('')}</svg>`;
}
function meter(label,value,max,unit='') {
  return `<div class="meter"><b>${label}</b><i><span style="width:${100*value/max}%"></span></i><b>${unit||value+'/'+max}</b></div>`;
}
function matchup(l) {
  const left = l.submitted, right = l.opponent;
  return go(stateNow.page==='matchup'?'league':'matchup',`<span class="lights"></span><em>Weekly matchup</em>
  <span class="score">${crest(l.club)}<span>${l.club}<b>${num(left,1)}</b></span><small>vs</small><span>${l.partner}<b>${num(right,1)}</b></span><span class="gold">${crest(l.partner)}</span></span>
  <strong>Projected ${left>=right?'lead':'deficit'} · ${signed(left-right)} ${icon('next',15)}</strong>`,'stadium');
}
function grid(a,b){return `<div class="layout"><div>${a}</div><div>${b}</div></div>`;}
function card(body,extra=''){return `<section class="card ${extra}">${body}</section>`;}
const head=(label,end='')=>`<div class="heading"><h1 tabindex="-1">${label}</h1>${end}</div>`;
function duo(a,b,left,right) {
  return `<div class="duo">${[a,b].map((p,i)=>go('player:'+p.id,`${avatar(p,'big')}<span><b>${esc(p.name)}</b><strong>${num(p.proj,1)}</strong><small>${i?right:left}</small></span>`,'mini')).join(icon('swap',18))}</div>`;
}
