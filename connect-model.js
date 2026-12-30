/* Portfolio changes use starting weights, not simulated end values. */
const ConnectModel = (P => {
  'use strict';
  const stock = t => typeof t==='string' && P.permitted(t) && t!=='CASH';
  function sources(book,t){
    const entries=Object.entries(book.w).filter(([k])=>k!==t);
    const other=entries.filter(([k])=>k!=='CASH');
    return [
      ...entries.filter(([k])=>k==='CASH'),
      ...(other.length>1?[['spread',P.sum(other.map(([,v])=>v))]]:[]),
      ...other
    ];
  }
  function fund(book,t,from,add){
    if(!P.valid(book)||!stock(t))throw Error('Choose a supported holding and a valid portfolio.');
    const limit=sources(book,t).find(([k])=>k===from)?.[1];
    if(!limit)throw Error('There is no other holding or cash available to fund this change.');
    if(!Number.isFinite(add)||add<=0||add>limit+1e-9)throw Error('Choose an amount within the available balance.');
    const w={...book.w};
    for(const [k,v] of Object.entries(w)){
      if(k===from||(from==='spread'&&k!=='CASH'&&k!==t)){
        const left=v*(1-add/limit);
        if(left<1e-10)delete w[k];else w[k]=left;
      }
    }
    w[t]=(w[t]||0)+Math.min(add,limit);
    const next={name:book.name,amount:book.amount,w};
    if(!P.valid(next))throw Error('The allocation must total 100%.');
    return next;
  }
  function mix(book){
    const rows=Object.entries(book.w).filter(([k])=>k!=='CASH').sort((a,b)=>b[1]-a[1]);
    const invested=P.sum(rows.map(([,v])=>v)), groups={};
    for(const [k,v] of rows){
      const id=P.assets[k][1];
      groups[id]=(groups[id]||0)+v;
    }
    const effective=invested?1/P.sum(rows.map(([,v])=>(v/invested)**2)):0;
    return {groups,invested,effective,rows};
  }
  function compare(books,data,months=12){
    const days=P.align(data,months);
    if(days.some((d,i)=>i&&Date.parse(d)-Date.parse(days[i-1])>10*86400000))
      throw Error('The shared price history has gaps longer than ten days.');
    return {days,lines:books.map(book=>P.series(book,data,days))};
  }
  function lab(book){
    if(!P.valid(book))throw Error('Invalid portfolio.');
    const {rows,invested}=mix(book);
    const capital=Math.round(book.amount*invested)/100;
    if(rows.length<2||rows.length>50||capital<1)
      return {error:'The simulation needs 2–50 invested holdings and at least £1 invested.'};
    const weights=rows.map(([t,v])=>[t,Math.round(v/invested*1000000)]);
    weights[0][1]+=1000000-P.sum(weights.map(([,v])=>v));
    if(weights.some(([,v])=>v<1))return {error:'A holding is too small for the simulator’s weight precision.'};
    return {capital,weights:weights.map(([k,v])=>[k,v/10000])};
  }
  // Pass only a short-lived reference through this tab. Re-read the authorised
  // saved portfolio in Quant so a switched account never receives another mix.
  const key='sethiway:quant-link:v1';
  async function fingerprint(book){
    const raw=JSON.stringify([book.name,book.amount,Object.entries(book.w).sort(([a],[b])=>a.localeCompare(b))]);
    const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(raw));
    return Array.from(new Uint8Array(digest)).join('.');
  }
  async function send(owner,index,book){
    if(!Number.isInteger(index)||index<0)throw Error('Save a portfolio first.');
    const ticket=crypto.randomUUID();
    sessionStorage.setItem(key,JSON.stringify({owner,index,ticket,version:await fingerprint(book),at:Date.now()}));
    return 'sethiquant.html?mix='+encodeURIComponent(ticket);
  }
  function read(ticket,owner){
    const r=JSON.parse(sessionStorage.getItem(key));
    if(!ticket||r?.ticket!==ticket||r.owner!==owner||!Number.isInteger(r.index)||r.index<0||
       !Number.isFinite(r.at)||Date.now()-r.at>600000||Date.now()<r.at)
      throw Error('Open the portfolio again in the same tab and account.');
    return r;
  }
  return {stock,sources,fund,mix,compare,lab,send,read,key,fingerprint};
})(typeof module==='object'&&module.exports?require('./portfolio-series.js'):PortfolioSeries);
if(typeof module==='object'&&module.exports)module.exports=ConnectModel;
