(() => {
 const user = {id:'demo', email:'Alex · Sample account', user_metadata:{first_name:'Alex'}};
 const saved = {paper_portfolios:{selected:0,benchmark:'sp500',portfolios:[{name:'Global growth',cash:4750,positions:{MSFT:68,AAPL:40,NVDA:26,JPM:22,'VWRP.L':80}}]}};
 let tickers=['MSFT','AAPL','NVDA','JPM','GOOGL','VWRP.L','AZN.L'];
 const day = n => new Date(Date.now()+86400000*n).toISOString().slice(0,10);
 window.SethiWayMembers = {
  session:{user},connect:async()=>({rpc:async()=>({data:false})}),
  openWorkspaceStorage:async()=>({get:key=>saved[key], save:async(key,val)=>{saved[key]=val}}),
  readWatchlist:()=>tickers.slice(),guestTickers:()=>[],setTicker:async(t,save)=>{tickers=tickers.filter(x=>x!==t);if(save)tickers.unshift(t)},
  readMarketSnapshots:async()=>new Map([...window.SethiWayPreviewQuotes].map(([k,v])=>[k,{...v,updatedAt:day(-1)+'T16:00Z'}]))
 };
 window.fetch = async url => {
    if(url.includes('calendar-timeline'))return {ok:true,json:async()=>({future:[10,50,295].map((release_id,i)=>({release_id,date:day(2+3*i)}))})};
    const symbol=decodeURIComponent(url.split('?')[0].split('/').pop());
    let seed=[...symbol].reduce((n,c)=>(n*31+c.charCodeAt())%100000,1);
    const scale={'^GSPC':6125.21,'^IXIC':19860.18,'^FTSE':8450.28,'^DJI':44218.24,'USDGBP=X':0.78,'AZN.L':11842,SPY:614};
    const price=scale[symbol]||window.SethiWayPreviewQuotes.get(symbol)?.price||100;
    let v=1;
    const dates=Array.from({length:190},(_,i)=>day(i-190)).filter(d=>![6,0].includes(new Date(d).getDay()));
    let closes=dates.map((_,i)=>{
        seed=seed*16807%2147483647;
        return v*=1+(symbol==='USDGBP=X'?0:0.001)+(seed/2147483647-.5)*(symbol==='USDGBP=X'?.004:.039)+.0035*Math.sin(i/6);
    });
    closes=closes.map(x=>x/ closes.at(-1)*price);
    return {ok:true,json:async()=>({dates,closes,portfolio:closes,base_currency:'GBP'})};
 };
 addEventListener('DOMContentLoaded',()=>{
   if (!window.homeHistory) return;
   const btn=document.getElementById('sign-out');document.getElementById('profile-email').textContent='Sample account';
   btn.textContent='Reset demo';btn.hidden=false;
   btn.addEventListener('click',e=>{e.stopImmediatePropagation();location.reload()},true);
 });
})();
