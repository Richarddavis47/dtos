'use strict';
// Independent arithmetic over the historical CSV exports alongside this script.
// Does not invoke either DTOS build. Run with node sensitivity.cjs.
const fs=require("node:fs"),path=require("node:path");
const read=name=>fs.readFileSync(path.join(__dirname,name),"utf8");
const csv=s=>{let [head,...rows]=s.trimEnd().split(/\r?\n/),keys=head.split(',');return rows.map((row,n)=>{let fields=[''],q=false;for(let i=0;i<row.length;i++){let c=row[i];if(c=='"'){if(q&&row[i+1]=='"'){fields[fields.length-1]+=c;i++}else q=!q}else if(c==','&&!q)fields.push('');else fields[fields.length-1]+=c}if(fields.length!==keys.length)throw Error(n+':'+fields.length+'/'+keys.length);return Object.fromEntries(keys.map((k,i)=>[k,fields[i]]))})};
const compare=(visible,searches,origins)=>{
let rows=visible.map(r=>{
 const lookup=searches.find(q=>q.search===r.search);
 if(!lookup||['owner_week','partner_week','owner_mean','partner_mean'].some(k=>r[k]===''||!Number.isFinite(+r[k])))throw Error('missing');
 const pick=Array.from(r.take.matchAll(/(20\d{2})-R(\d+)-(\d+)/g),m=>m[0]);
 return {search:r.search,package:r.id,league:lookup.league,goal:lookup.strategy,primary:r.first,reason:r.reason,received_picks:pick.join(' '),current_delta:(+r.owner_week).toFixed(5),partner_delta:(+r.partner_week).toFixed(5),mean:(+r.owner_mean).toFixed(5),partner_mean:(+r.partner_mean).toFixed(5),customer_cost:+r.owner_mean<0,partner_cost:+r.partner_mean<0,opponent_swing_if_matched:(+r.owner_week-r.partner_week).toFixed(5),actual_pairing:'not established by this ledger',loss_for_draft_value:r.reason==='REBUILD_CAPITAL_FIT'&&+r.owner_mean<0,review:r.nonbinding_review}
});
let unique=[...new Set(rows.map(r=>r.goal))];
function summary(x){return {total:x.length,cost:x.filter(r=>r.customer_cost).length,partner_cost:x.filter(r=>r.partner_cost).length,loss_for_draft_value:x.filter(r=>r.loss_for_draft_value).length,negative_conditional_swing:x.filter(r=>+r.opponent_swing_if_matched<0).length}}
let ties=[];
for(let [capture,offers] of Object.entries(origins)){
 for(let order of [offers,[...offers].reverse()]){
  const exact=o=>o.offer.assets_received.find(p=>p.includes('-R'));
  let old=[...order].sort((a,b)=>a.id.localeCompare(b.id)),revised=[...order].sort((a,b)=>+exact(a).split('-')[2]-exact(b).split('-')[2]);
  ties.push({capture,input:order.map(exact).join(' '),old_if_tied:old.map(exact).join(' '),revised_if_tied:revised.map(exact).join(' ')})
 }
}
return {rows,ties,by_goal:Object.fromEntries(unique.map(g=>[g,summary(rows.filter(x=>x.goal===g))])),all:summary(rows)}
};
console.log(JSON.stringify(compare(csv(read('historical-visible.csv')),csv(read('historical-searches.csv')),JSON.parse(read('origin-proof.json'))),null,2));
