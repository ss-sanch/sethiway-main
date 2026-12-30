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
    SPGI:['S&P Global','XLF'], UBER:['Uber Technologies','XLI'], CRM:['Salesforce','XLK'],
    'ASML.AS':['ASML','XLK','EUR'], 'VUAG.L':['S&P 500 (VUAG.L)','Broad market','GBP'],
    SPY:['S&P 500 (SPY)','Broad market'], QQQ:['Nasdaq-100 (QQQ)','Broad market'], 'ISF.L':['FTSE 100 (ISF.L)','Broad market','GBX'],
    'VWRP.L':['FTSE All-World (VWRP.L)','Broad market','GBP'], VT:['Total world','Broad market'],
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
  const currency=t=>assets[t][2]==='GBX'?'GBP':assets[t][2]||'USD';
  const pair=t=>currency(t)==='GBP'?null:currency(t)+'GBP=X';
  const sum=a=>a.reduce((v,n)=>v+n,0);
  const permitted=t=>Object.hasOwn(assets,t)&&t!=='founder';
  function valid(p){
    return !!p && typeof p.name==='string' && p.name.trim().length>0 && p.name.length<=40 &&
      p.amount>=1 && p.amount<=1e8 && Number.isFinite(p.amount) &&
      !!p.w && typeof p.w==='object' && !Array.isArray(p.w) &&
      Object.entries(p.w).every(([t,v])=>permitted(t)&&Number.isFinite(v)&&v>0) &&
      Math.abs(sum(Object.values(p.w))-100)<1e-7;
  }
  const cache=new Map();
  const iso=d=>d.toISOString().slice(0,10);
  const api='https://sethistock-api.onrender.com/api/';
  function endOfMonth(k){
    const [y,m]=k.split('-').map(Number);
    return iso(new Date(Date.UTC(y,m,0)));
  }
  function parseHistory(payload,t,monthly,today){
    const {dates}=payload;
    const founder=t==='founder';
    if(founder&&(monthly||payload.base_currency!=='GBP'||payload.valuation_version!==2))throw Error();
    const closes=founder?payload.portfolio:payload.closes;
    if(!Array.isArray(dates)||!Array.isArray(closes)||dates.length!==closes.length)throw Error();
    const map=new Map(), divisor=t==='ISF.L'||t==='AZN.L'?100:1;
    dates.forEach((value,i)=>{
      if(typeof value!=='string'||!/^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}:\d{2}Z?)?$/.test(value))throw Error();
      const date=value.slice(0,10);
      if(!Number.isFinite(Date.parse(date))||iso(new Date(date))!==date)throw Error();
      const d=monthly?endOfMonth(date.slice(0,7)):date;
      if(d>=today)return; // No partial daily or monthly bars.
      const v=closes[i]/divisor;
      if(!Number.isFinite(closes[i])||v<=0||map.has(d)&&map.get(d)!==v)throw Error();
      map.set(d,v);
    });
    if(map.size<2)throw Error();
    return new Map([...map].sort(([a],[b])=>a.localeCompare(b)));
  }
  async function history(t,monthly,force,signal){
    const today=iso(new Date()),key=t+(monthly?':m':':d');
    const prev=cache.get(key);
    if(!force&&prev?.today===today&&prev.expires>Date.now())return prev.rows;
    const storageKey='sw-history-v1:'+key;
    if(!force)try{
      const entry=JSON.parse(sessionStorage.getItem(storageKey));
      if(entry?.today===today&&entry.expires>Date.now()){
        const rows=parseHistory(entry.payload,t,monthly,today);
        cache.set(key,{today,rows,expires:entry.expires});
        return rows;
      }
    }catch{}
    const path=t==='founder'?'portfolio/fundamental/performance':
      'chart/'+encodeURIComponent(t)+(monthly?'?period=max&interval=1mo':'?period=1y&interval=1d');
    const res=await fetch(api+path,{signal:AbortSignal.any([signal,AbortSignal.timeout(60000)])});
    if(!res.ok)throw Error();
    const payload=await res.json(),rows=parseHistory(payload,t,monthly,today);
    if(!signal.aborted){
      const expires=Date.now()+(monthly?900000:300000);
      cache.set(key,{today,rows,expires});
      try{sessionStorage.setItem(storageKey,JSON.stringify({today,expires,payload}))}catch{}
    }
    return rows;
  }
  function symbols(tickers){
    const requested=new Set(tickers);
    requested.delete('CASH');
    for(const t of [...requested]){
      if(!Object.hasOwn(assets,t))throw Error('Unsupported symbol.');
      if(pair(t))requested.add(pair(t));
    }
    return requested;
  }
  // Show a complete matching set immediately. Do not substitute it for live import prices.
  function saved(tickers,group){
    const source=globalThis.PortfolioHistory;
    if(!source)return;
    const today=iso(new Date()),data={};
    try{
      for(const t of symbols(tickers)){
        const key=t+(group==='daily'?':d':':m');
        // Reuse a more recent validated series from this tab when available.
        let rows=cache.get(key)?.rows;
        if(!rows)try{
          const entry=JSON.parse(sessionStorage.getItem('sw-history-v1:'+key));
          if(entry)rows=parseHistory(entry.payload,t,group!=='daily',today);
        }catch{}
        if(rows&&(!source?.[group]?.[t]||[...rows.keys()].at(-1)>=source.dates[source[group][t][0]].at(-1))){
          data[t]=rows;continue;
        }
        const [i,closes]=source[group][t];
        data[t]=parseHistory({dates:source.dates[i],closes},t,group!=='daily',today);
      }
      return data;
    }catch{return}
  }
  async function prices(tickers,signal,isSector=false,force=false,longPeriod=false){
    const requested=symbols(tickers);
    const data={},missing=[];
    await Promise.all([...requested].map(async t=>{
      try{data[t]=await history(t,isSector||longPeriod,force,signal)}
      catch{missing.push(t)}
    }));
    if(signal.aborted)throw Error('Cancelled');
    if(missing.length&&(!isSector||missing.includes(fx)))throw Error('Missing history for '+missing.map(t=>assets[t]?.[0]||t.slice(0,3)+'/GBP').join(', ')+'. Try again or change the selection.');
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
      const quote=pair(t);
      const rate=d=>quote?data[quote].get(d)/data[quote].get(first):1;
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
    const complete=days.every((d,i)=>!i||(Date.parse(d)-Date.parse(days[i-1]))/86400000<=(frequency===12?31:5))
      &&(frequency===12||changes.length>=years*225);
    const vol=changes.length>=20&&complete?Math.sqrt(sum(changes.map(c=>(c-mean)**2))/(changes.length-1)*frequency):null;
    return {...p,parts,path,end,gain,r,dd,vol,annual:years>=.98?(1+r)**(1/years)-1:null,
      sharpe:vol>1e-9?mean*frequency/vol:null};
  }
  function heatmap(data,span){
    const maps={};
    for(const t of Object.keys(sectors)){
      const values=new Map();
      for(const [day,v] of data[t]||[]){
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
  return {assets,models,sectors,prices,saved,align,series,heatmap,valid,sum,currency,pair,fx,permitted,parseHistory};
})();
if(typeof module!=='undefined')module.exports=PortfolioSeries;
