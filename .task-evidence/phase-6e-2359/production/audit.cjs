'use strict';
// Run with node audit.cjs /path/to/phase-6d-2357/production in a disposable folder.
// Uses only SHA-verified historical evidence. No credentials, DTOS or remote access.
const fs=require('node:fs'),path=require('node:path'),z=require('node:zlib'),crypto=require('node:crypto');
const dir=process.argv[2];
const manifest=fs.readFileSync(path.join(dir,'SHA256SUMS'),'utf8');
function source(file){
  let raw=fs.readFileSync(path.join(dir,file)),hash=crypto.createHash('sha256').update(raw).digest('hex');
  if(!manifest.split(/\r?\n/).includes(hash+'  '+file))throw Error('bad source '+file);
  return (file.endsWith('.gz')?z.gunzipSync(raw):raw).toString('utf8');
}
const csv=s=>{let [head,...rows]=s.trimEnd().split(/\r?\n/),keys=head.split(',');return rows.map((row,n)=>{let fields=[''],q=false;for(let i=0;i<row.length;i++){let c=row[i];if(c=='"'){if(q&&row[i+1]=='"'){fields[fields.length-1]+=c;i++}else q=!q}else if(c==','&&!q)fields.push('');else fields[fields.length-1]+=c}if(fields.length!==keys.length)throw Error(n+':'+fields.length+'/'+keys.length);return Object.fromEntries(keys.map((k,i)=>[k,fields[i]]))})};
const solve=(records)=>{
  const flex={FLEX:['WR','RB','TE'],SUPER_FLEX:['QB','RB','WR','TE'],WRRB_FLEX:['WR','RB'],REC_FLEX:['WR','TE']}, checks=[];
  for(const [id,{ctx:c,sides}] of Object.entries(records)){
    const kinds=[...new Set(c.required_slots)],limit=kinds.map(k=>c.required_slots.filter(x=>x===k).length);
    let size=1; const step=limit.map(m=>{let i=size;size*=m+1;return i});
    for(const [side,group] of Object.entries(sides))for(const [week,phases] of Object.entries(group.weeks)){
      const pool=c.weeks[week];
      function best(ids){
        const score=new Float64Array(size).fill(-Infinity);score[0]=0;
        for(const pid of new Set(ids)){
          const p=pool[pid],pos=p.fantasy_positions?.length?p.fantasy_positions:[p.position];
          const legal=kinds.map((k,i)=>pos.some(v=>(flex[k]||[k]).includes(v))?i:-1).filter(i=>i>=0);
          const points=Math.round(p.canonical_projection*1e6);
          for(let m=size-2;m>=0;m--)if(score[m]!==-Infinity)for(const i of legal){
            if(Math.floor(m/step[i])%(limit[i]+1)===limit[i])continue;
            const next=m+step[i];score[next]=Math.max(score[next],score[m]+points);
          }
        }
        return Number.isFinite(score[size-1])?score[size-1]/1e6:null
      }
      for(const [phase,row]of Object.entries(phases)){
        const skip=new Set([...row.byes,...row.excluded]);
        const available=c.rosters[side][phase].filter(pid=>!skip.has(pid)&&pool[pid]?.compatible&&Number.isFinite(pool[pid].canonical_projection));
        const eligible=available.filter(pid=>row.starters.includes(pid)||pool[pid].availability==='active');
        let sum=best(available);
        if(sum===null||Math.abs(sum-row.optimal)>.0001||Math.abs(best(row.starters)-sum)>.0001)throw Error('lineup '+id);
        let absence={};for(const pid of row.starters){let alt=best(eligible.filter(x=>x!==pid));absence[c.identities[pid]||pid]=alt===null?null:+(alt-sum).toFixed(6)}
        checks.push({id,side,week,phase,observed:row.optimal,independent:sum,backup_qbs:eligible.filter(pid=>pool[pid].position==="QB"&&!row.starters.includes(pid)).length,absence})
      }
    }
  }return checks;
};
const summarize=(rows)=>{
let per=[],suspect=[],unique=new Set(),tested=0,passed=0;
for(let search of rows){
  const seen=new Map(),keys=new Set();let tied=0;
  for(let e of search.records){
    if(keys.has(e.id))throw Error('Duplicate ID in search '+search.search);keys.add(e.id);unique.add(e.id);
    tested++;passed+=+e.passed;
    let normalize=ids=>ids.map(x=>String(x).replace(/^(\d{4}-R\d+)-\d+$/,'$1')).sort();
    const k=JSON.stringify([e.partner,normalize(e.give),normalize(e.take),e.status,e.why,e.grade,e.sides,e.market,e.partner_fit]);
    if(!seen.has(k))seen.set(k,[]);seen.get(k).push(e)
  }
  for(let family of seen.values())if(family.length>1){
    tied++;
    let ids=family.map(x=>x.id);
    suspect.push({search:search.search,count:family.length,ids:ids.join(' '),give:family.map(x=>x.give.join('+')).join(' | '),take:family.map(x=>x.take.join('+')).join(' | '),passed:family[0].passed,status:family[0].status});
  }
  let c=search.counts;
  if(c.evaluated!==search.records.length||search.records.filter(r=>r.passed).length!==c.eligible)throw Error(search.search);
  per.push({search:search.search,league:search.league,team:search.config.active_roster_id,workflow:search.config.workflow,strategy:search.config.strategy,generated:c.constructions_generated,pruned:c.constructions_pruned,evaluated:c.evaluated,hard:c.hard_invalid,missing:c.missing_evidence,partner:c.counterparty_limited,strategy_rejected:c.strategically_rejected,goal_required:c.analysis_goal_required,eligible:c.eligible,primary:search.returned.length,provider:search.provider,origin_groups:tied,runtime:search.sec,peak:search.peak,build2358:'not replayed',candidate:'not replayed'})
}
return {per,suspect,unique:unique.size,tested,passed}
};
const tests=cases=>cases.map(({profile,evidence,points,expected})=>{const [a,b,c,d]=points,valid=['scheduled','playoff'].includes(evidence)&&points.every(Number.isFinite);let before=valid?a-c:null,after=valid?b-d:null,signal=valid?(before>0&&after<=0?'reverse':before>0&&after>0?'keep edge':'other'):'withhold';if(signal!==expected)throw Error(profile);return {profile,evidence,inputs:JSON.stringify(points),expected,before,after,signal,delta:valid?after-before:null,basis:'Independent synthetic arithmetic only'}});
const cases=[{"profile":"Week 5, top seeds","evidence":"scheduled","points":[106,112,99,101],"expected":"keep edge"},{"profile":"Confirmed Week 16 playoff","evidence":"playoff","points":[121,123,119,126],"expected":"reverse"},{"profile":"Equal gains","evidence":"scheduled","points":[105,108,104,107],"expected":"keep edge"},{"profile":"Projected tie","evidence":"scheduled","points":[119,122,115,122],"expected":"reverse"},{"profile":"Two competitive rosters without schedule","evidence":"unknown","points":[132,133,126,138],"expected":"withhold"},{"profile":"No partner baseline","evidence":"scheduled","points":[120,126,null,128],"expected":"withhold"},{"profile":"Confirmed elimination","evidence":"eliminated","points":[113,114,110,125],"expected":"withhold"},{"profile":"Best Ball zero and negative","evidence":"scheduled","points":[0,1,-1,3],"expected":"reverse"},{"profile":"Offseason","evidence":"closed","points":[140,149,123,135],"expected":"withhold"}];
const raw=f=>source(f).trim().split('\n').map(x=>JSON.parse(x));
const rows=solve(JSON.parse(source('inputs/qualifiers.json')));
const archived=csv(source('results/lineups.csv'));
let n=0;
for(let r of rows){
  let s=archived.find(a=>['id','side','week','phase'].every(k=>r[k]===a[k]));
  const outcomes=JSON.parse(s.absent_player_to_delta_and_entrant);
  for(const [name,cost] of Object.entries(r.absence)){
    const reported=outcomes[name][0];n++;
    if((reported===null)!==(cost===null)||Math.abs(reported-cost)>.0001)throw Error(name);
  }
}
const {per,unique,tested,passed,suspect}=summarize(raw('inputs/after.jsonl.gz'));
const references=raw('inputs/reference.jsonl.gz');
console.log(JSON.stringify({weekly_totals:rows.length,absences:n,searches:per.length,unique,tested,passed,
  winNow:per.filter(r=>r.strategy==='WIN NOW').length,empty:per.filter(r=>r.primary===0).length,
  distinct_reference:new Set(references.map(r=>r.key)).size,reference_qualified:new Set(references.filter(r=>r.status==='CREDIBLE RECOMMENDATION').map(x=>x.key)).size,
  origin_groups:suspect.length,qualified_groups:suspect.filter(x=>x.passed).length,holdouts:tests(cases)},null,2));
