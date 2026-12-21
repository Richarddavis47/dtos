'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');
function check(source) {
 const extract = name => {
  const start = source.indexOf('  function ' + name + '(')
  if (start < 0) throw Error(name)
  const end = source.indexOf('\n  }\n', start)
  if (end < 0) throw Error('Unterminated ' + name)
  return source.slice(start, end + 4)
 }
 const active = new Function([
  'const node = (tag, text, cls) => ({tag, text, cls, children: [], append(...children) { this.children.push(...children) }})',
  ...['marketParts', 'displayMarketUnits', 'displayMarket', 'finalVerdict', 'qualifiedOffer', 'pickChoice', 'pickTradeoff'].map(extract),
  'return {pickChoice, pickTradeoff}'
 ].join('\n'))()
 const row = (id, value, originKnown = true, eligible = true, send = ['cousins'], partner = 10) => {
  const [year, round, origin] = id.split('-')
  const label = year + ' Round ' + round.slice(1) + ' (original franchise ' + origin + ')'
  return {evaluation:{recommendation:'WORTH PURSUING', generated_trade_eligible:eligible},
   proposal:{active_roster_id:6, partner_roster_id:partner, assets_sent:send,assets_received:['higgins',id]},
   proposal_presentation:{receive:[{asset_id:id,label,kind:'pick',year:Number(year),round:Number(round.slice(1)),
      original_franchise:originKnown?Number(origin):null,market_value:value}]}}
 }
 const pick2029=row('2029-R1-10',325)
 const evaluate=(name,a,b)=>{
  const choice=active.pickChoice(a,b)
  return {name,choice:choice?[choice.first.asset_id,choice.second.asset_id]:null,
          copy:choice?active.pickTradeoff(choice).children.map(n=>n.text):[]}
 }
 return [
  evaluate('same price and round, different original franchises', row('2029-R1-1',350),row('2029-R1-8',350)),
  evaluate('second arrives sooner than first',pick2029,row('2027-R2-3',313)),
  evaluate('unqualified alternative',pick2029,row('2027-R2-3',313,true,false)),
  evaluate('unknown origin in equal-year alternative',row('2029-R1-1',350),row('2029-R1-8',350,false)),
  evaluate('different trade partner',pick2029,row('2027-R2-3',313,true,true,['cousins'],6)),
  evaluate('additional player change',pick2029,row('2027-R2-3',313,true,true,['other-player'])),
  evaluate('known zero pick quote',pick2029,row('2027-R2-3',0))
 ]
}
const [baselinePath,candidatePath] = process.argv.slice(2);
assert.ok(baselinePath && candidatePath, 'Pass the exact baseline and candidate trade_workspace.js paths.');
const baseline = check(fs.readFileSync(baselinePath, 'utf8'));
const candidate = check(fs.readFileSync(candidatePath, 'utf8'));
assert.deepEqual(baseline.map(row => !!row.choice), [false,true,false,false,false,false,true]);
assert.deepEqual(candidate.map(row => !!row.choice), [true,true,false,false,false,false,true]);
assert.deepEqual(candidate[0].choice, ['2029-R1-1','2029-R1-8']);
assert.ok(candidate[6].copy.some(text => text.includes('325 → 0')));
console.log(JSON.stringify({baseline, candidate},null,2));
