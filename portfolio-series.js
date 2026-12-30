/* Fixed starting allocations, held without rebalancing. All portfolio inputs in GBP. */
const PortfolioSeries = (() => {
  'use strict';
  const sectors = {
    XLK:'Technology', XLF:'Financials', XLV:'Health care', XLY:'Consumer discretionary',
    XLP:'Consumer staples', XLE:'Energy', XLI:'Industrials', XLU:'Utilities',
    XLB:'Materials', XLRE:'Real estate', XLC:'Communication services'
  };
  const assets = {
    MSFT:['Microsoft','XLK'], AAPL:['Apple','XLK'], NVDA:['NVIDIA','XLK'], AMZN:['Amazon','XLY'],
    META:['Meta Platforms','XLC'], GOOGL:['Alphabet','XLC'], TSLA:['Tesla','XLY'], AVGO:['Broadcom','XLK'],
    AMD:['Advanced Micro Devices','XLK'], ORCL:['Oracle','XLK'], TSM:['Taiwan Semiconductor','XLK'],
    JPM:['JPMorgan Chase','XLF'], V:['Visa','XLF'], MA:['Mastercard','XLF'], 'BRK-B':['Berkshire Hathaway','XLF'],
    LLY:['Eli Lilly','XLV'], JNJ:['Johnson & Johnson','XLV'], 'AZN.L':['AstraZeneca','XLV','GBP'],
    XOM:['Exxon Mobil','XLE'], CVX:['Chevron','XLE'], CAT:['Caterpillar','XLI'], GE:['GE Aerospace','XLI'],
    NEE:['NextEra Energy','XLU'], KO:['Coca-Cola','XLP'], PG:['Procter & Gamble','XLP'], COST:['Costco','XLP'],
    WMT:['Walmart','XLP'], NFLX:['Netflix','XLC'], PLD:['Prologis','XLRE'], LIN:['Linde','XLB'],
    SPY:['S&P 500','Broad market'], QQQ:['Nasdaq 100','Broad market'], 'ISF.L':['FTSE 100','Broad market','GBX'],
    'VWRP.L':['FTSE All-World','Broad market','GBP'], VT:['Total world','Broad market'],
    BND:['US bonds','Bonds'], GLD:['Gold','Commodities'], TLT:['Long US Treasuries','Bonds'],
    ...Object.fromEntries(Object.entries(sectors).map(([t,name])=>[t,[name,t]])),
    CASH:['Cash','Cash','GBP'], founder:['Sanchit’s portfolio','Published','GBP']
  };
  const models = [
    ['Global core','Diversified','Global equities with a bond allocation and a cash reserve.',{VT:65,BND:25,GLD:5,CASH:5}],
    ['The big seven','Growth','An equal starting stake in seven US mega-caps.',Object.fromEntries(['MSFT','NVDA','AAPL','GOOGL','META','AMZN','TSLA'].map(t=>[t,100/7]))],
    ['Dividend mix','Income','Established businesses across staples, energy, healthcare and finance.',{KO:20,PG:20,JNJ:20,JPM:20,CVX:20}],
    ['AI infrastructure','Growth','Chip design, manufacturing and cloud computing.',{NVDA:25,TSM:20,AVGO:20,MSFT:20,AMD:15}],
    ['Across the Atlantic','Diversified','A simple split between large US and UK companies.',{SPY:60,'ISF.L':40}],
    ['Four seasons','Diversified','An equal split between shares, gold, long bonds and cash.',{SPY:25,TLT:25,GLD:25,CASH:25}]
  ];
  const fx='USDGBP=X';
  const usd=t=>!assets[t]?.[2];
  const sum=a=>a.reduce((v,n)=>v+n,0);
  const permitted=t=>Object.hasOwn(assets,t)&&t!=='founder';
  function valid(p){
    return !!p && typeof p.name==='string' && p.name.trim().length>0 && p.name.length<=40 &&
      p.amount>=1 && p.amount<=1e8 && Number.isFinite(p.amount) &&
      !!p.w && typeof p.w==='object' && !Array.isArray(p.w) &&
      Object.entries(p.w).every(([t,v])=>permitted(t)&&Number.isFinite(v)&&v>0) &&
      Math.abs(sum(Object.values(p.w))-100)<1e-7;
  }
  // Deterministic fictional paths for the offline preview. No founder track record is synthesised.
  const demoCache=new Map();
  const iso=d=>d.toISOString().slice(0,10);
  function demo(t){
    if(t==='founder') throw Error('Choose market history to use Sanchit’s published series.');
    if(demoCache.has(t)) return demoCache.get(t);
    let seed=527;
    for(const c of t) seed=(seed*31+c.charCodeAt(0))>>>0;
    const rand=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296-.5)*3.464;
    let price=t===fx?.76:30+(seed%130), rows=[];
    const tech=['XLK','XLC','XLY'].includes(assets[t]?.[1]) || t==='QQQ';
    const beta=['BND','TLT','GLD'].includes(t)?.12:['SPY','VT','VWRP.L','ISF.L'].includes(t)?.76:tech?1.2:.85;
    const noise=['SPY','VT','VWRP.L','ISF.L','QQQ'].includes(t)?.0025:assets[t]?.[1]==='Bonds'?.004:.011;
    let market=9818,i=0;
    for(let d=new Date('2005-12-30');d<=new Date('2025-12-31');d.setUTCDate(d.getUTCDate()+1)){
      if([0,6].includes(d.getUTCDay()))continue;
      market=(Math.imul(market,1664525)+1013904223)>>>0;
      const m=(market/4294967296-.5)*.029+.00036+.0014*Math.cos(i/17)+.0006*Math.sin(i/57);
      price*=Math.exp(t===fx?rand()*.0025:beta*m+noise*rand()+(tech?.00017:.00004));
      rows.push([iso(d),price]);i++;
    }
    demoCache.set(t,rows);
    return rows;
  }
  const monthlyCache=new Map();
  // All monthly bars share the last calendar day as a period label.
  function endOfMonth(k){
    const [y,m]=k.split('-').map(Number);
    return iso(new Date(Date.UTC(y,m,0)));
  }
  async function monthly(t,signal,force){
    if(!force && monthlyCache.get(t)?.expires>Date.now())return monthlyCache.get(t).rows;
    const res=await fetch('https://sethistock-api.onrender.com/api/chart/'+encodeURIComponent(t)+'?period=max&interval=1mo',
      {signal:AbortSignal.any([signal,AbortSignal.timeout(20000)])});
    if(!res.ok)throw Error();
    const {dates,closes}=await res.json();
    if(!Array.isArray(dates)||!Array.isArray(closes)||dates.length!==closes.length)throw Error();
    const now=iso(new Date()).slice(0,7), map=new Map();
    dates.forEach((d,i)=>{
      const day=window.SethiWayDateUtils.parseIsoDay(d);
      if(day && day.slice(0,7)<now && Number.isFinite(closes[i])&&closes[i]>0)map.set(day.slice(0,7),closes[i]);
    });
    const rows=[...map].sort().map(([k,v])=>[endOfMonth(k),v]);
    if(rows.length<2)throw Error();
    monthlyCache.set(t,{rows,expires:Date.now()+900000});
    return rows;
  }
  async function prices(tickers,source,signal,isSector=false,force=false,longPeriod=false){
    const requested=new Set(tickers);
    requested.delete('CASH');
    if([...requested].some(usd))requested.add(fx);
    if(!requested.size)requested.add(fx); // dates for cash-only charts
    const data={},missing=[];
    await Promise.all([...requested].map(async t=>{
      try{
        let rows;
        if(source==='demo') rows=demo(t);
        else if(isSector||longPeriod)rows=await monthly(t,signal,force);
        else {
          rows=await window.homeCloses(t,signal,{force});
          if(assets[t]?.[2]==='GBX'&&rows)rows=rows.map(([date,v])=>[date,v/100]);
        }
        if(!rows?.length)throw Error();
        data[t]=new Map(rows);
      }catch{missing.push(t)}
    }));
    if(signal.aborted)throw Error('Cancelled');
    if(missing.length&&!isSector || missing.includes(fx)) throw Error('Missing history for '+missing.map(t=>assets[t]?.[0]||'GBP exchange rates').join(', ')+'. Try again or change the selection.');
    return {data,missing};
  }
  function align(data,months){
    const maps=Object.values(data);
    const shared=[...maps[0].keys()].filter(day=>maps.every(m=>m.has(day))).sort();
    if(shared.length<2)throw Error('No shared dates for this comparison.');
    const end=new Date(shared.at(-1)), cut=new Date(end);
    cut.setUTCDate(1);
    cut.setUTCMonth(cut.getUTCMonth()-months);
    cut.setUTCDate(Math.min(end.getUTCDate(),new Date(Date.UTC(cut.getUTCFullYear(),cut.getUTCMonth()+1,0)).getUTCDate()));
    const days=shared.filter(d=>d>=iso(cut));
    if(days.length<2)throw Error('Too few matching closes. Try a longer period.');
    return days;
  }
  function series(p,data,days,frequency=252){
    const first=days[0],last=days.at(-1);
    const parts=Object.entries(p.w).map(([t,w])=>{
      const start=w*p.amount/100;
      const local=d=>t==='CASH'?1:data[t].get(d)/data[t].get(first);
      const rate=d=>usd(t)?data[fx].get(d)/data[fx].get(first):1;
      const path=days.map(d=>start*local(d)*rate(d));
      if(path.some(v=>!Number.isFinite(v)||v<=0))throw Error('Incomplete prices. Choose another period.');
      const end=path.at(-1);
      // The currency effect includes the interaction between the two moves.
      return {t,w,start,end,path,gain:end-start,local:start*(local(last)-1),fx:start*local(last)*(rate(last)-1)};
    });
    const path=days.map((_,i)=>sum(parts.map(v=>v.path[i])));
    const end=path.at(-1),gain=end-p.amount,r=gain/p.amount;
    const years=(Date.parse(last)-Date.parse(first))/(365.2425*86400000);
    let peak=path[0],dd=0;
    const changes=[];
    path.forEach((v,i)=>{
      peak=Math.max(peak,v);dd=Math.min(dd,v/peak-1);
      if(i)changes.push(v/path[i-1]-1);
    });
    const mean=sum(changes)/changes.length;
    const complete=frequency!==12||days.every((d,i)=>!i||(Date.parse(d)-Date.parse(days[i-1]))/86400000<=31);
    const vol=changes.length>=20&&complete?Math.sqrt(sum(changes.map(c=>(c-mean)**2))/(changes.length-1)*frequency):null;
    return {...p,parts,path,end,gain,r,dd,vol,annual:years>=.98?(1+r)**(1/years)-1:null,
      sharpe:vol>1e-9?mean*frequency/vol:null};
  }
  function heatmap(data,span){
    const maps={};
    for(const t of Object.keys(sectors)){
      if(!data[t])continue;
      const values=new Map();
      for(const [day,v] of data[t]){
        const year=Number(day.slice(0,4));
        if(day.slice(5,7)==='12'&&data[fx].has(day))values.set(year,v*data[fx].get(day));
      }
      maps[t]=values;
    }
    const last=Math.max(...Object.values(maps).flatMap(m=>[...m.keys()]));
    if(!Number.isFinite(last))throw Error('No full December observations yet.');
    const years=Array.from({length:span},(_,i)=>last-span+1+i);
    const rows=Object.entries(maps).map(([t,v])=>{
      const returns=years.map(y=>v.has(y)&&v.has(y-1)?v.get(y)/v.get(y-1)-1:null);
      const total=returns.includes(null)?null:v.get(last)/v.get(last-span)-1;
      return {t,returns,total,annual:total===null?null:(1+total)**(1/span)-1};
    });
    return {rows,years};
  }
  return {assets,models,sectors,prices,align,series,heatmap,valid,sum,usd,fx,permitted};
})();
if(typeof module!=='undefined')module.exports=PortfolioSeries;
