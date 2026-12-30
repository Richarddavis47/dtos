// Sanitized view models. The replay is a different dated context, never the open roster.
const base = {
  nix:['Bo Nix','QB','DEN',11563,480,18, [19,14,20,23]],
  young:['Bryce Young','QB','CAR',9228,475,15,[12,19,17,10]],
  burrow:['Joe Burrow','QB','CIN',6770,776,24.1,[15,21,19,26]],
  cam:['Cam Skattebo','RB','NYG',12481,390,10,[7,11,12,8]],
  herbert:['Justin Herbert','QB','LAC',6797,584,22.4,[13,19,25,23]],
  jeff:['Justin Jefferson','WR','MIN',6794,840,19.4,[12,18,17,20]],
  london:['Drake London','WR','ATL',8112,719,18.4,[24.2,20.1,17.6,12.4]],
  hurts:['Jalen Hurts','QB','PHI',6904,621,null,[18,24,null,null]],
  rico:['Rico Dowdle','RB','CAR',7021,215,10.2,[12.8,8,6.7,9.1]],
  brown:['Amon-Ra St. Brown','WR','DET',7547,765,12.6,[6,19,18,15]],
  bijan:['Bijan Robinson','RB','ATL',9509,790,19.8,[18,11,17,25]],
  breece:['Breece Hall','RB','NYJ',8155,482,15,[18,16,0,12]],
  mcbride:['Trey McBride','TE','ARI',8130,695,14.5,[17,14,13,18]],
  tet:['Tetairoa McMillan','WR','CAR',12526,704,17.9,[10,14,18,24]],
  olave:['Chris Olave','WR','NO',8144,451,11,[10,13,19,11]],
  addison:['Jordan Addison','WR','MIN',9756,301,10.5,[11,10,12,8]],
  warren:['Jaylen Warren','RB','PIT',8228,254,11.5,[11,7,9,15]],
  tyler:['Tyler Allgeier','RB','ATL',8132,173,11.1,[12,7,6,13]],
  kyle:['Kyle Pitts','TE','ATL',7553,361,12.3,[10,12,15,7]],
  fields:['Justin Fields','QB','NYJ',7591,130,0,[0,1.2,0,-0.6]],
  tlaw:['Trevor Lawrence','QB','JAX',7523,522,17.7,[20,19,23,21]],
  tee:['Tee Higgins','WR','CIN',6801,501,13.6,[9,22,15,18]],
  goff:['Jared Goff','QB','DET',3163,508,18.2,[21,13,13,22]],
  conner:['James Conner','RB','ARI',4137,400,14,[14,11,5,14]],
  terry:['Terry McLaurin','WR','WAS',5927,400,13,[7,8,14,5]],
  brock:['Brock Bowers','TE','LV',11604,782,19.3,[11,14,21,14]],
  chase:['Jaxon Smith-Njigba','WR','SEA',9488,897,21.3,[16,20,13,19]],
  jayden:['Jayden Daniels','QB','WAS',11566,568,20,[21,26,12,19]],
  henry:['Derrick Henry','RB','BAL',3198,454,16,[15,16,12,17]],
  allen:['Josh Allen','QB','BUF',4984,995,25.7,[21,32,23,23]],
  kicker:['Jake Elliott','K','PHI',4195,75,8,[5,9,7,5]],
  def:['Buffalo defense','DEF','BUF',null,null,-1,[4,-3,9,0]],
  rookie:['Rookie WR','WR','—',null,null,null,null],
  taxi:['Developmental TE','TE','—',null,92,null,null],
  reserve:['Reserve QB','QB','—',null,75,7.4,[6,3,0,4]],
  depth:['Depth WR','WR','—',null,128,11.8,[8,14,10,6]],
  deep:['Reserve RB','RB','—',null,91,8.3,[9,4,11,5]],
  teamqb:['Reserve passer','QB','—',null,150,10.9,[9,11,9,10]]
};
const groups = ['QB','RB','WR','TE','K','DEF','Pick'];
const schedules = [
  ['Day Traders','Tankers','Falcons','Superflex',10,13,'QB RB RB WR WR WR TE FLEX FLEX FLEX SF','nix bijan breece london tet olave mcbride rico addison warren young','brown tyler depth herbert fields rookie hurts taxi teamqb','burrow cam jeff tee reserve','10–4','W3',152.4,122.4],
  ['Granite Gridiron','Granite City','Sharks','1 QB · K + DEF',12,11,'QB RB RB WR WR TE FLEX FLEX K DEF','goff henry conner jeff terry brock tee rico kicker def','tlaw rookie fields taxi','allen brown london cam','8–6','L1',126,124],
  ['Arkham Asylum','Knights','Titans','Superflex · WR/RB flex',10,12,'QB RB RB WR WR FLEX FLEX RB/WR REC SF','jayden henry bijan jeff brown cam tee terry brock tlaw','goff rookie rico fields hurts','allen herbert tet deep','7–7','W1',121,126],
  ['Dynasty Best Ball','Comets','Bears','Best Ball · SF',10,13,'QB RB RB WR WR WR TE FLEX FLEX FLEX SF','allen henry conner chase brown terry brock tee tet olave jayden','tlaw fields rookie deep','nix london cam jeff','9–5','W2',149,135]
];
const signals = {london:[704,710,707,719],brown:[771,782,761,765],tet:[680,695,699,704],jeff:[828,824,833,840],burrow:[754,759,752,776],chase:[875,888,881,897],nix:[480,474,478,480]};
const swap = {olave:'brown',rico:'tyler',addison:'depth'};
const observation = '2026-12-27T15:30:00Z';
const recorded = '2026-11-29T15:00:00Z';
function createLeague(i) {
  const [name,club,partner,format,size,deadline,slots,starters,reserves,theirs,record,streak,pf,avg] = schedules[i];
  const list = str => str.split(' ');
  const lineup = list(starters);
  const bench = list(reserves);
  const assets = {};
  const picks = i===0 ? ['2028-R3-1','2029-R1-1','2029-R3-2'] : ['2027-R1-2','2028-R2-1'];
  const own = lineup.concat(bench,picks);
  const other = list(theirs).concat('2027-R2-2');
  const l = {i,name,club,partner,format,size,deadline,slots:list(slots),lineup,bench,own,other,picks,assets,record,streak,pf,avg,automatic:i===3};
  for (const id of [...own,...other]) {
    const owner = own.includes(id)?club:partner;
    if (id.includes('-R')) {
      const [year,r,original] = id.split('-');
      const origin = original==='1'?club:partner;
      const round = ['','1st','2nd','3rd'][+r[1]];
      const market = {'2028-R3-1':211,'2029-R1-1':454,'2029-R3-2':167,'2027-R1-2':512,'2028-R2-1':288,'2027-R2-2':322}[id];
      assets[id]={id,name:year+' '+round,origin,owner,market,custom:market,pos:'Pick',team:origin};
      continue;
    }
    const [player,pos,team,photo,market,projection,sample] = base[id];
    const games = sample?.map(v=>v==null?null:i===2&&pos==='WR'?v+2:v);
    const scored = games?.filter(v=>v!==null);
    const ppg = scored?.length?scored.reduce((a,b)=>a+b,0)/scored.length:null;
    const proj = i===2&&pos==='WR'&&projection!=null?projection+1:projection;
    const status = ({taxi:'Taxi',herbert:i===0?'Bye':'Active',hurts:i===2?'IR':'Out',brown:i===0?'Questionable':'Active'})[id]||'Active';
    const custom = i===0?({nix:584,herbert:480,cam:null}[id]===undefined?market:{nix:584,herbert:480,cam:null}[id]):market;
    assets[id]={id,name:player,pos,team,photo,market,custom,proj:status==='Bye'?null:proj,games,ppg,status,owner,history:signals[id],locked:id==='bijan',slot:l.slots[lineup.indexOf(id)]};
  }
  l.submitted = lineup.reduce((sum,id)=>sum+assets[id].proj,0);
  l.opponent = [159.7,137.5,162.3,176.9][i];
  l.total = i===0?l.submitted+3.8:l.submitted;
  return l;
}
const leagues = schedules.map((_,i)=>createLeague(i));
const replay = {
  club:'Tankers',partner:'Crayon Eaters',week:12,format:'Best Ball · Superflex',
  ids:[['nix','young','2028-R3-1'],['burrow','cam']],impacts:[15.10,-20.05],weekly:[9.31,-14.26]
};
const copies = ids=>ids.map(side=>[...side]);
function initialDraft(l) {
  return {ids:l.i?[[l.lineup[0]],[l.other[0]]]:[['nix','young'],['burrow','cam']],mode:'market'};
}
const drafts = leagues.map(initialDraft);
const settings = leagues.map(()=>({quiet:false,closed:true,review:'normal'}));
