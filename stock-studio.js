// SethiStock | tools share a single ticker and an analysis generation.
(() => {
'use strict';
const $=selector=>document.querySelector(selector), all=selector=>[...document.querySelectorAll(selector)];
const C=window.StockCalculations, ok=Number.isFinite;
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=x=>typeof x==='number'&&ok(x)?x:/^[-+]?\d+(\.\d+)?[%x×]?$/.test(String(x).trim())?parseFloat(x):null;
const fmt=(n,d=1)=>ok(n)?n.toLocaleString('en-GB',{minimumFractionDigits:d,maximumFractionDigits:d}):'—';
const signed=(x,u='%')=>ok(x)?(x>0?'+':'')+fmt(x)+u:'—';
const money=x=>ok(x)?'$'+fmt(x,2):'—';
const compact=n=>ok(n)?Intl.NumberFormat('en-GB',{notation:'compact',maximumFractionDigits:2}).format(n):'—';
const message=s=>`<p class="ss-note" role="status">${esc(s)}</p>`;
const tone=x=>!ok(x)||x===0?'':x<0?'loss':'gain';
const heading=(title,side='')=>`<div class="ss-row">${title.startsWith('<div')?title:`<h3>${title}</h3>`}${side}</div>`;
const btn=(action,label,current=false,extra='')=>`<button type="button" data-ss="${action}" aria-pressed="${current}" ${extra}>${label}</button>`;
const group=(k,labels,selected)=>`<div class="ss-group">${Object.entries(labels).map(([v,t])=>btn(k+':'+v,t,v===selected)).join('')}</div>`;
const panel=s=>`<article class="ss-card">${s}</article>`;
const dataTable=(head,body)=>`<div class="ss-scroll" tabindex="0" role="region" aria-label="Scrollable data"><table><thead><tr>${head.map(h=>`<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>`;
const symbol=x=>/^[A-Z0-9][A-Z0-9.-]{0,18}$/.test(x);
const defaults=()=>({years:5,growth:10,rate:9,terminal:2.5,multiple:22,method:'exit'});
const fields={years:['Forecast years',1,15,1],growth:['FCF growth (%)',-40,80,0.5],rate:['Cost of equity (%)',1,30,0.25],multiple:['Exit P/FCF (×)',1,65,0.5],terminal:['Long-run growth (%)',-2,7,0.25]};
const pages={overview:'Overview','key-metrics':'Financials',valuation:'Valuation',competitors:'Competitors',ownership:'Ownership',research:'Research'};
const fromHash=()=>({financials:'key-metrics',comparisons:'key-metrics',extra:'ownership','price-chart':'overview','research-labs':'research'}[location.hash.slice(1)]||location.hash.slice(1));
let active=Object.hasOwn(pages,fromHash())?fromHash():'overview';
let ctx, initial=true;
const owner=()=>window.SethiWayMembers?.session?.user?.id||'guest';
const reset=ticker=>({
    ticker,data:null,source:'detailed',rows:{},pending:new Set(),errors:new Set(),sec:{},period:'annual',
    type:'income',key:'revenue',more:false,unit:'bn',mode:'values',model:defaults(),
    range:'max',studyMode:'revenue',compareTo:'',peers:null,custom:false,peerKey:'pe',peerRequest:0,year:0,saved:false,owner:owner()
});
ctx=reset('');
const view=()=>ctx.data||{};
const axis=()=>ctx.period==='annual'?'Year to':'Quarter to';
function publication(){
    const label=$('#market-data-status')?.textContent.trim();
    return ctx.snapshot?'Saved snapshot':label||'Stock analysis';
}
new MutationObserver(()=>{
    const price=$('#ss-title strong'),status=$('#ss-title small');
    if(price)price.textContent=$('#display-price').textContent;
    if(status)status.textContent=publication();
}).observe($('#market-data-status'),{childList:true,subtree:true,characterData:true});
function route(next,move=false){
    if(!Object.hasOwn(pages,next))return;
    active=next;
    all('[data-pane]').forEach(el=>el.hidden=el.dataset.pane!==active);
    all('[data-stock-page]').forEach(el=>{
        if(el.dataset.stockPage===active)el.setAttribute('aria-current','page');
        else el.removeAttribute('aria-current');
    });
    if(active==='overview')$('#ss-title').innerHTML='';
    else $('#ss-title').innerHTML=`<div><h2>${pages[active]}</h2><span class="ss-symbol">${esc(ctx.ticker)}</span><strong>${esc($('#display-price').textContent)}</strong></div><small>${esc(publication())}</small>`;
    draw();
    if(move)window.scrollTo({top:0,behavior:'instant'});
    requestAnimationFrame(()=> {
        all('[data-pane="'+active+'"]').forEach(resizePlots);
    });
}
function resizePlots(scope){
    if(!window.Plotly?.Plots)return;
    scope.querySelectorAll('.js-plotly-plot').forEach(plot=>{
        if(plot.offsetWidth)Plotly.Plots.resize(plot)?.catch?.(()=>{});
    });
}
function go(next){
    const url=new URL(location.href);
    if(symbol(ctx.ticker))url.searchParams.set('ticker',ctx.ticker);
    url.hash=next;
    if(location.href!==url.href){
        try {history.pushState(null,'',url);window.dispatchEvent(new Event('hashchange'));return}
        catch {location.hash=next}
    }
    route(next,true);
}
// Reuse the section links' routing so the ticker and Back button stay in sync.
// Leave native scrolling, edge gestures, chart panning and form controls alone.
const dashboard=$('#dashboard'), order=Object.keys(pages);
const blocked='a,button,input,textarea,select,label,summary,[contenteditable],[role="slider"],[role="button"],table,.ss-scroll,.ss-plot,.js-plotly-plot,svg,canvas';
let swipe=null;
function cancelSwipe(){ swipe=null }
dashboard.addEventListener('touchstart',e=>{
    cancelSwipe();
    if(!ctx.data||e.touches.length!==1||e.defaultPrevented||e.target.closest(blocked))return;
    if(document.body.classList.contains('modal-active')||$('.site-header [aria-expanded="true"]')||(window.CSS?.supports('selector(:popover-open)')&&$('.site-header :popover-open')))return;
    const t=e.touches[0];
    if(t.clientX<26||t.clientX>innerWidth-26)return;
    for(let el=e.target;el&&el!==dashboard;el=el.parentElement){
        if(el.scrollWidth>el.clientWidth+2&&/auto|scroll/.test(getComputedStyle(el).overflowX))return;
    }
    swipe={id:t.identifier,x:t.clientX,y:t.clientY,top:scrollY,time:e.timeStamp,page:active,stock:ctx};
},{passive:true});
dashboard.addEventListener('touchmove',e=>{
    if(!swipe)return;
    const t=e.touches[0];
    if(e.touches.length!==1||t.identifier!==swipe.id||
       Math.abs(t.clientY-swipe.y)>Math.max(12,Math.abs(t.clientX-swipe.x)*0.65))cancelSwipe();
},{passive:true});
dashboard.addEventListener('touchcancel',cancelSwipe,{passive:true});
dashboard.addEventListener('touchend',e=>{
    const s=swipe;
    cancelSwipe();
    if(!s||s.stock!==ctx||s.page!==active||e.touches.length||e.defaultPrevented||
       e.timeStamp-s.time>750||Math.abs(scrollY-s.top)>8||window.getSelection()?.isCollapsed===false)return;
    const t=e.changedTouches[0];
    if(!t||t.identifier!==s.id)return;
    const dx=t.clientX-s.x,dy=t.clientY-s.y;
    if(Math.abs(dx)<Math.max(60,Math.min(110,innerWidth*0.17))||Math.abs(dx)<2*Math.abs(dy))return;
    const next=order[order.indexOf(active)+(dx<0?1:-1)];
    if(next)go(next);
},{passive:true});
$('.site-header').addEventListener('click',e=>{
    const a=e.target.closest('[data-stock-page]');
    if(!a||e.defaultPrevented||e.button||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
    e.preventDefault();
    go(a.dataset.stockPage);
});
window.addEventListener('hashchange',()=>{
    route(fromHash()||'overview',true);
    if(location.hash==='#comparisons')requestAnimationFrame(()=>$('#comparisons')?.scrollIntoView());
});
window.addEventListener('popstate',()=>{
    const ticker=new URLSearchParams(location.search).get('ticker');
    if(ticker&&symbol(ticker)&&ticker!==ctx.ticker){
        initial=true;
        route(fromHash()||'overview');
        loadTicker(ticker);
    }
});
function receive(data,snapshot){
    if(!data||(!snapshot&&data.ticker&&data.ticker!==state.ticker))return;
    if(ctx.ticker!==state.ticker)ctx=reset(state.ticker);
    if(snapshot&&ctx.data&&!ctx.snapshot)return;
    ctx.data=data;
    ctx.snapshot=snapshot;
    if(data.annual_rows?.length)ctx.rows.annual=data.annual_rows;
    if(!ctx.custom){
        const suggestions=(data.peers||[]).filter(t=>symbol(t)&&t!==ctx.ticker&&!['SPY','QQQ','DIA'].includes(t));
        ctx.peers=[...new Set(suggestions)].slice(0,4);
        ctx.results=null;
        ctx.peerRequest++;
    }
    if(data.research&&!data.research.deferred)ctx.study=data.research;
    route(active);
}
window.StockStudio={
    receive,
    history(ticker,v){
        if(ticker!==ctx.ticker||v.sourceType!=='sec')return;
        ctx.sec[v.period]=v;
        if(active==='research'&&v.period==='annual'&&!ctx.rows.annual)research();
        if(active==='key-metrics'&&v.period===ctx.period)financials();
    },
    research(ticker,r){
        if(ticker!==ctx.ticker)return;
        ctx.study=r;
        if(active==='research')research();
    }
};
window.addEventListener('sethistock:analysis-start',e=>{
    ctx=reset(e.detail.ticker);
    if(!initial||!location.search){
        const u=new URL(location.href);
        u.searchParams.set('ticker',ctx.ticker);
        if(!initial)u.hash=active;
        try{history.replaceState(null,'',u)}catch{}
    }
    initial=false;
    $('#ss-advanced').hidden=true;
    for(const id of ['ss-fin','ss-val','competitors','ss-holders','ss-research'])$('#'+id).innerHTML=message('Waiting for company data…');
    route(active);
});
window.addEventListener('sethistock:analysis-partial',()=>{
    if(!ctx.data)for(const id of ['ss-fin','ss-val','competitors','ss-holders','ss-research'])$('#'+id).innerHTML=message('Detailed data is unavailable. Retry this stock from Overview.');
});
window.addEventListener('sethiway:member-change',()=>{
    if(ctx.owner!==owner()){
        ctx.owner=owner();ctx.model=defaults();ctx.saved=false;draw();
    }
});
async function request(url){
    const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),18000);
    try{
        const response=await fetch(url,{signal:controller.signal});
        if(!response.ok)throw Error('Unavailable');
        return await response.json();
    }finally{clearTimeout(timeout)}
}
async function details(kind){
    const c=ctx;
    if(c.rows[kind]||c.pending.has(kind)||c.errors.has(kind)||!symbol(c.ticker))return;
    c.pending.add(kind);
    try{
        const r=await request(`${API_URL}/api/details/${encodeURIComponent(c.ticker)}/${kind}`);
        if(r.kind!==kind||r.ticker!==c.ticker||!Array.isArray(r.rows)||!r.rows.length)throw Error();
        c.rows[kind]=r.rows;
        if(kind==='holders')c.retrieved=r.retrieved;
    }catch{c.errors.add(kind)}
    finally{
        c.pending.delete(kind);
        if(c===ctx&&((kind==='holders'&&active==='ownership')||(kind===c.period&&active==='key-metrics')||(kind==='annual'&&['valuation','research'].includes(active))))draw();
    }
}
function draw(){
    if(!ctx.data)return;
    if(active==='key-metrics'){details(ctx.period);financials()}
    if(active==='valuation'){details('annual');valuation();window.SethiStockValuationV2?.render()}
    if(active==='competitors'){if(!ctx.results)loadPeers();else peers()}
    if(active==='ownership'){details('holders');holders()}
    if(active==='research'){details('annual');research()}
}
const names={
    revenue:'Revenue',cost:'Cost of sales',gross:'Gross profit',gross_margin:'Gross margin',
    rd:'R&D',selling:'Selling and admin',opex:'Operating expenses',operating:'Operating income',op_margin:'Operating margin',
    ebitda:'EBITDA',interest:'Interest expense',pretax:'Pre-tax income',tax:'Income tax',net:'Net income',net_margin:'Net margin',eps:'Diluted EPS',
    cash:'Cash and equivalents',inventory:'Inventory',receivables:'Receivables',currentAssets:'Current assets',ppe:'Net property and equipment',goodwill:'Goodwill',assets:'Total assets',currentLiabilities:'Current liabilities',payables:'Accounts payable',longDebt:'Long-term debt',debt:'Total debt',liabilities:'Total liabilities',equity:'Shareholders’ equity',netDebt:'Net debt',shares:'Shares outstanding',
    ocf:'Operating cash flow',da:'D&A',sbc:'Share-based pay',wc:'Working capital change',investing:'Investing cash flow',capex:'Capital expenditure',acquisitions:'Net business purchases',financing:'Financing cash flow',buybacks:'Buybacks',dividends:'Dividends paid',issued:'Debt issued',repaid:'Debt repaid',netCash:'Change in cash',fcf:'Free cash flow',cashMargin:'FCF margin',fcfShare:'FCF per share',leverage:'Net debt / EBITDA',liquidity:'Current ratio',conversion:'Operating cash / profit',reinvest:'CapEx / operating cash',sbcRate:'Share-based pay / sales'
};
const groups={
    income:['revenue','cost','gross','gross_margin','rd','selling','opex','operating','op_margin','ebitda','interest','pretax','tax','net','net_margin','eps'],
    balance:['assets','currentAssets','cash','inventory','receivables','ppe','goodwill','liabilities','currentLiabilities','payables','longDebt','debt','netDebt','equity','shares'],
    cash:['ocf','da','sbc','wc','capex','fcf','cashMargin','fcfShare','investing','acquisitions','financing','buybacks','dividends','issued','repaid','netCash'],
    health:['gross_margin','op_margin','net_margin','cashMargin','liquidity','leverage','conversion','reinvest','sbcRate','fcfShare']
};
const secondary=new Set(['cost','selling','rd','opex','interest','pretax','tax','inventory','receivables','ppe','goodwill','payables','longDebt','da','sbc','wc','acquisitions','issued','repaid']);
const percent=k=>k.endsWith('_margin')||['cashMargin','reinvest','sbcRate'].includes(k);
function rowsFor(period, useHistory=false){
    const source=useHistory&&ctx.sec[period]?null:ctx.rows[period];
    if(source?.length)return source.map(C.metrics);
    const v=ctx.sec[period];
    if(!v)return [];
    return v.dates.map((end,i)=>C.metrics(Object.fromEntries([['end',end],...Object.keys(names).map(k=>[k,v[k]?.[i]])])));
}
function amount(k,x){
    if(!ok(x))return '—';
    if(percent(k))return fmt(x)+'%';
    if(['leverage','liquidity','conversion'].includes(k))return fmt(x,2)+'×';
    if(['eps','fcfShare'].includes(k))return fmt(x,2);
    const n=x/(ctx.unit==='bn'?1e9:1e6);
    return Math.abs(n)<0.005&&n!==0?compact(x)+' units':fmt(n,2);
}
function bars(values,labels,format){
    const hi=Math.max(0,...values.filter(ok)),lo=Math.min(0,...values.filter(ok)),span=hi-lo||1;
    const baseline=100*hi/span;
    return `<div class="ss-bars">${values.map((v,i)=>{
        const height=ok(v)?Math.abs(v)*100/span:0;
        const top=baseline-(v>0?height:0);
        return `<button type="button" title="${esc(labels[i])} · ${esc(format(v))}" aria-label="${esc(labels[i])} · ${esc(format(v))}"><i style="top:${top}%;height:${height}%" class="${v<0?'neg':''}"></i><span>${esc(labels[i])}</span><b>${esc(format(v))}</b></button>`;
    }).join('')}</div>`;
}
function statementPlot(rows,k,currency,yearChange,label){
    const annual=ctx.period==='annual',delta=ctx.mode==='change',margin=percent(k);
    const limit=ctx.range==='max'?rows.length:Number(ctx.range);
    const sample=rows.slice(-limit),last=sample.at(-1);
    const value=r=>delta?yearChange(r,k):r[k];
    const values=sample.map(value), series=values.filter(ok);
    const form=v=>delta?signed(v,margin?' pp':'%'):amount(k,v);
    const ranked=sample.filter(r=>ok(value(r))).sort((a,b)=>value(a)-value(b));
    const ratio=['leverage','liquidity','conversion'].includes(k);
    const unit=delta?(margin?'percentage points':'%'):margin?'%':ratio?'×':
        (currency||'local')+(['eps','fcfShare'].includes(k)?'':' '+ctx.unit);
    const change=yearChange(last,k);
    const positive=Math.max(0,...series),negative=Math.min(0,...series);
    const span=positive-negative||1,zero=100*positive/span;
    const mean=series.length?series.reduce((x,y)=>x+y,0)/series.length:null;
    const start=sample.find(r=>ok(r[k]));
    const rate=C.annualised(start?.[k],last[k],start?.end,last.end);
    const stat=(title,s)=>`<div><span>${title}</span><b>${s}</b></div>`;
    const hiLo=r=>r?`${esc(form(value(r)))} <small>${esc(label(r))}</small>`:'—';
    const ranges=annual?{5:'5Y',10:'10Y',max:'Max'}:{4:'4Q',8:'8Q',max:'Max'};
    const longest=rows.length;
    const visibleRanges=Object.fromEntries(Object.entries(ranges).filter(([n])=>n==='max'||Number(n)<longest));
    if(!(ctx.range in visibleRanges)&&ctx.range!=='max') {
        ctx.range='max';return statementPlot(rows,k,currency,yearChange,label);
    }
    const item=(r,i)=>{
        const v=values[i],h=ok(v)?100*Math.abs(v)/span:0;
        const caption=esc(form(v)),time=esc(label(r));
        return `<button class="ss-column" data-index="${i}" type="button" aria-label="${time} · ${caption}" aria-pressed="${i===values.length-1}">
          <i class="${v<0?'neg':''}" style="top:${zero-(v>0?h:0)}%;height:${h}%"></i>
          <b style="${v<0?'top:'+ (zero+h)+'%':'bottom:'+(100-zero+h)+'%'}">${caption}</b>
          <span>${time}</span></button>`;
    };
    const sub=change==null?'No prior-year comparison':signed(change,margin?' pp':'%')+' YoY';
    return `<div class="ss-trend ss-statement">
       <div class="ss-graph">
        <div class="ss-row"><h3>${esc(names[k])} <small>${delta?'YoY · ':''}${esc(unit)}</small></h3>
        ${Object.keys(visibleRanges).length>1?group('range',visibleRanges,ctx.range):''}</div>
        <div class="ss-plot" data-density="${values.length>10?'high':values.length>6?'mid':'low'}">
          <div class="ss-columns" style="--count:${values.length};--zero:${zero}%">${sample.map(item).join('')}</div>
        </div>
        <div class="ss-inspect" role="status">${esc(label(last))} · ${esc(form(value(last)))}</div>
       </div>
       <aside class="ss-summary">
        <span class="ss-label">${axis()} ${esc(last.end)}</span><h3 class="ss-big">${amount(k,last[k])}</h3>
        <p class="${tone(change)}">${sub}</p>
        <div>${stat('Average',form(mean))}
        ${stat('High',hiLo(ranked.at(-1)))}${stat('Low',hiLo(ranked[0]))}
        ${delta||margin||ratio||!annual?stat('Periods shown',series.length+' of '+sample.length):stat('CAGR',signed(rate))}</div>
       </aside>
    </div>`;
}
function inspectBar(e){
    const b=e.target.closest('.ss-column');
    if(!b)return;
    for(const item of b.parentElement.children)item.setAttribute('aria-pressed',String(item===b));
    b.closest('.ss-graph').querySelector('.ss-inspect').textContent=b.getAttribute('aria-label');
}
for(const ev of ['pointerover','focusin','click'])$('#ss-fin').addEventListener(ev,inspectBar);
// Fit whole periods beside the graph. Scrolling, keyboard access and exports keep every period.
let periodObserver;
function fitPeriods(offset){
    periodObserver?.disconnect();
    const area=$('#ss-fin .ss-scroll'),nav=$('#ss-fin .ss-period-nav');
    if(!area||!nav)return;
    const table=area.querySelector('table'), [newer,older]=nav.querySelectorAll('button');
    const [label,...periods]=table.tHead.rows[0].cells;
    let step=0,visible=0;
    function status(){
        const start=Math.max(0,Math.min(periods.length-visible,Math.round(area.scrollLeft/step)));
        newer.disabled=area.scrollLeft<1;
        older.disabled=area.scrollWidth-area.clientWidth-area.scrollLeft<1;
        nav.querySelector('span').textContent=(start+1)+'–'+(start+visible)+' of '+periods.length;
    }
    function size(){
        if(!area.clientWidth)return;
        let left=step?Math.round(area.scrollLeft/step):0;
        for(const cell of periods)cell.style.width='';
        nav.hidden=true;
        if(getComputedStyle(area).scrollSnapType==='none'||table.offsetWidth<=area.clientWidth+1){
            step=0;area.scrollLeft=offset;return;
        }
        const available=area.clientWidth-label.offsetWidth;
        visible=Math.max(1,Math.floor(available/Math.max(...periods.map(cell=>cell.offsetWidth))));
        step=available/visible;
        for(const cell of periods)cell.style.width=step+'px';
        nav.hidden=false;
        area.scrollLeft=(left||Math.round(offset/step))*step;
        status();
    }
    newer.onclick=()=>area.scrollLeft-=visible*step;
    older.onclick=()=>area.scrollLeft+=visible*step;
    area.addEventListener('scroll',()=>{offset=area.scrollLeft;if(step)status()},{passive:true});
    periodObserver=new ResizeObserver(size);
    periodObserver.observe(area);
}

function financials(){
    const offset=$('#ss-fin .ss-scroll')?.scrollLeft||0;
    const {period,type,unit,mode}=ctx;
    const history=ctx.source==='sec'&&!!ctx.sec[period];
    const rows=rowsFor(period,history),available=groups[type].filter(k=>rows.some(r=>ok(r[k])));
    let shown=available.filter(k=>ctx.more||!secondary.has(k)||type==='health');
    if(!shown.length)shown=available;
    if(!shown.includes(ctx.key))ctx.key=shown[0];
    const k=ctx.key;
    const yearChange=(r,key)=>C.change(r[key],C.comparable(rows,r)?.[key],percent(key));
    const val=(r,key)=>mode==='change'?signed(yearChange(r,key),percent(key)?' pp':'%'):amount(key,r[key]);
    const label=r=>period==='annual'?'FY '+r.end.slice(0,4):r.end.slice(2,7).split('-').reverse().join('/');
    const controls=group('type',{income:'Income',balance:'Balance sheet',cash:'Cash flow',health:'Health'},type);
    const where=ctx.rows[period]&&!history?'Yahoo Finance':ctx.sec[period]?'SEC · core series':'Company data';
    const currency=ctx.rows[period]&&!history?view().reporting_currency:ctx.sec[period]?.metricUnits?.revenue;
    const info=`${where} · ${esc(currency||'Reporting currency unconfirmed')} ${unit} · per-share figures unscaled`;
    const trend=k?statementPlot(rows,k,currency,yearChange,label):'';
    const feeds=ctx.rows[period]&&ctx.sec[period]?group('source',{detailed:'Detailed',sec:'SEC history'},ctx.source):'';
    const actions=feeds+group('mode',{values:'Figures',change:'YoY'},mode)+group('unit',{bn:'bn',m:'m'},unit);
    const table=dataTable(['Line item',...rows.slice().reverse().map(r=>`<span title="${esc(r.end)}">${esc(label(r))}</span>`)],shown.map(key=>`<tr class="${k===key?'ss-picked':''}"><th scope="row">${btn('line:'+key,names[key],k===key)}</th>${rows.slice().reverse().map(r=>`<td class="${mode==='change'?tone(yearChange(r,key)):''}">${val(r,key)}</td>`).join('')}</tr>`).join(''));
    const more=available.some(key=>secondary.has(key))&&type!=='health'?btn('expand',ctx.more?'− Summary rows':'+ Show all rows',ctx.more):'';
    const fail=ctx.errors.has(period)?btn('retry:'+period,'Retry detailed data'):'';
    $('#ss-fin').innerHTML=panel(heading(controls,group('period',{annual:'Annual',quarterly:'Quarterly'},period))+
        (k?trend+`<div class="ss-row ss-line"><small>${info}</small><div class="ss-actions">${actions}</div></div>`+table+
        `<div class="ss-row ss-bottom"><div class="ss-actions">${more}${fail}${btn('csv','Export raw CSV')}</div>
        <div class="ss-period-nav" hidden><button type="button" aria-label="Show newer periods">‹ Newer</button><span aria-live="polite"></span><button type="button" aria-label="Show older periods">Older ›</button></div>
        <small>Choose a line to chart it. Dashes indicate missing figures.</small></div>`:
        feeds+message(ctx.pending.has(period)?'Loading statements…':
        history&&feeds?'SEC history has no matching rows for this statement. Select Detailed to see the company data.':
        'No comparable statement rows available.')+fail)+
        `<details class="ss-guide"><summary>How to read these numbers</summary>
        <p>Choose a line to chart it. A dash indicates a missing figure. YoY uses a matching period within 22 days of a year earlier. Margins change in percentage points. Growth from zero or a negative base is omitted. Charts follow the selected unit and change mode. Annualised growth uses positive starting and ending levels and the elapsed reporting dates. Differences in margins are in percentage points.</p>
        <p>CapEx, dividends, buybacks and repayments show amounts spent as positive. Free cash flow is operating cash less CapEx. FCF per share uses period-end shares. SEC history uses the core filing series. Detailed statements use the periods supplied by Yahoo Finance. The current ratio divides current assets by current liabilities. Net debt subtracts cash from debt. Leverage uses same-period EBITDA, so a quarterly figure uses one quarter of earnings.</p></details>`);
    const plot=$('#ss-fin .ss-plot');
    if(plot)plot.scrollLeft=plot.scrollWidth;
    fitPeriods(offset);
}

function csv(){
    const rows=rowsFor(ctx.period,ctx.source==='sec'),keys=groups[ctx.type].filter(k=>rows.some(r=>ok(r[k])));
    const lines=[['Line item (raw units)',...rows.map(r=>r.end)],...keys.map(k=>[names[k]+(percent(k)?' (%)':''),...rows.map(r=>ok(r[k])?r[k]:'')])];
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([lines.map(r=>r.join(',')).join('\r\n')],{type:'text/csv'}));
    a.download=ctx.ticker+'-'+ctx.type+'-'+ctx.period+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}

function storageKey(){
    return `sethistock.model.v1.${ctx.owner}.${ctx.ticker}`;
}
function validModel(m){
    return m&&['exit','perpetuity'].includes(m.method)&&Number.isInteger(m.years)&&
        Object.entries(fields).every(([k,[,min,max]])=>ok(m[k])&&m[k]>=min&&m[k]<=max);
}
function readModel(){
    try{
        const record=JSON.parse(localStorage.getItem(storageKey()));
        if(validModel(record?.model))return record;
    }catch{}
    return null;
}
function valuation(){
    const m=ctx.model,saved=readModel();
    const inputs=['years','growth','rate',m.method==='exit'?'multiple':'terminal'].map(k=>{
        const [name,min,max,step]=fields[k];
        return `<label class="ss-control"><span>${name}</span>
            <input type="number" data-number="${k}" min="${min}" max="${max}" step="any" value="${m[k]}">
            <input type="range" data-slider="${k}" aria-label="${name}" min="${min}" max="${max}" step="${step}" value="${m[k]}"></label>`;
    }).join('');
    $('#ss-val').innerHTML=`<div class="ss-layout">${panel(
        heading('Assumptions',btn('reset','Reset'))+
        group('method',{exit:'Exit multiple',perpetuity:'Perpetuity'},m.method)+inputs+
        `<div class="ss-actions">${btn('save','Save model',true)}${saved?btn('load','Restore'):''}</div>
        <small role="status" id="ss-save">${saved?'Saved on this device · '+esc(saved.date):'Assumptions save on this device per ticker.'}</small><div id="ss-bridge"></div>`)}
        <div id="ss-result"></div></div>`;
    reprice();
}
function modelData(){
    const d=view(),rows=ctx.rows.annual;
    const last=rows?.length?C.metrics(rows.at(-1)):null;
    const start=C.ratio(last?.fcf,num(d.shares));
    const price=num(state.price);
    const usd=d.quote_currency==='USD'&&d.reporting_currency==='USD';
    return {start,price,usd,end:last?.end||d.financials?.years?.at(-1)};
}
function reprice(){
    const m=ctx.model,{start,price,usd,end}=modelData();
    const out=$('#ss-result');
    $('#ss-advanced').hidden=!(usd&&start>0&&price>0);
    $('#ss-bridge').innerHTML='';
    const base=C.dcf(start,m);
    const valid=validModel(m)&&base&&usd&&price>0;
    $('#ss-val [data-ss="save"]').disabled=!valid;
    if(!valid){
        out.innerHTML=ctx.pending.has('annual')?message('Loading cash flows…'):panel(heading('Model unavailable')+message(!usd?'Confirming a USD quote and USD reporting currency is required. Cross-currency models are unavailable.':!(start>0&&price>0)?'A positive annual free cash flow, share count and price are required.':!validModel(m)?'Enter a valid value within each range and use whole forecast years.':'The cost of equity must exceed long-run growth.'));
        return;
    }
    const implied=C.reverse(start,m,price);
    const gap=C.change(base.price,price);
    const share=100*base.terminalPV/base.price;
    $('#ss-bridge').innerHTML=`<p class="ss-label">Where the value comes from</p>
        <div class="ss-split"><i style="width:${100-share}%"></i></div>
        <div class="ss-row"><small>Forecast years</small><b>${money(base.price-base.terminalPV)}</b></div>
        <div class="ss-row"><small>Terminal value · ${fmt(share)}%</small><b>${money(base.terminalPV)}</b></div>
        <small>FY ${esc(end)} FCF / current shares · ${money(start)}</small>`;
    const cases=[['Bear',-5,1],['Base',0,0],['Bull',5,-1]].map(([name,g,r])=>{
        const scenario={...m,growth:m.growth+g,rate:m.rate+r};
        const value=C.dcf(start,scenario)?.price;
        return {name,value,scenario};
    });
    const max=Math.max(price,...cases.map(x=>x.value||0));
    const stat=(name,val)=>`<div><span class="ss-label">${name}</span><strong>${val}</strong></div>`;
    const scenarioBars=cases.map(({name,value,scenario})=>`<div class="ss-case"><div><strong>${name}</strong><small>${fmt(scenario.growth)}% growth · ${fmt(scenario.rate,2)}% cost</small></div>
        <div class="ss-track"><i style="width:${value/max*100||0}%"></i><b style="left:${price/max*100}%"></b></div>
        <div><strong>${money(value)}</strong><small class="${tone(C.change(value,price))}">${signed(C.change(value,price))}</small></div></div>`).join('');
    const offsets=[-2,-1,0,1,2];
    const matrix=dataTable(['Cost ↓ / Growth →',...offsets.map(g=>fmt(m.growth+2*g)+'%')],offsets.map(r=>
        `<tr><th scope="row">${fmt(m.rate+r,2)}%</th>${offsets.map(g=>{
            const v=C.dcf(start,{...m,growth:m.growth+2*g,rate:m.rate+r})?.price;
            const delta=C.change(v,price);
            return `<td class="${!g&&!r?'centre':''}" title="${signed(delta)} vs quote" style="background:color-mix(in srgb,${delta<0?'#ed6573':'#0cc28c'} ${ok(delta)?Math.min(35,5+Math.abs(delta)*0.6):0}%,transparent)">${money(v)}</td>`;
        }).join('')}</tr>`).join(''));
    out.innerHTML=panel(`<div class="ss-stats">${stat('Model value',money(base.price))}${stat('vs '+money(price),`<span class="${tone(gap)}">${signed(gap)}</span>`)}${stat('Implied growth',ok(implied)?fmt(implied,2)+'%':'Out of range')}</div>`+
        heading('Scenarios',`<small>Vertical line · ${money(price)} quote</small>`)+scenarioBars)+
        panel(heading('Sensitivity',`<small>Value per share · USD</small>`)+matrix+
        `<details class="ss-guide"><summary>Forecast cash flows and calculation</summary>
        <p>FY ${esc(end)} operating cash less capital spending divided by current shares gives ${money(start)} per share. This is a simplified equity cash flow proxy. Net borrowing and changes to share count are excluded.</p>
        ${dataTable(['Year','FCF / share','Present value'],base.flows.map((v,i)=>`<tr><th>${i+1}</th><td>${money(v)}</td><td>${money(base.pv[i])}</td></tr>`).join(''))}
        <p>Discounted terminal value contributes ${money(base.terminalPV)} (${fmt(base.terminalPV/base.price*100)}%). ${m.method==='exit'?'The exit multiple applies to final-year cash flow.':'Next year’s cash flow is divided by cost of equity less perpetual growth.'} Implied growth solves for the quote between −80% and 150% a year. Dashes mark invalid rates. Scenarios are illustrative.</p></details>`);
}
const peerLabels={pe:'P/E',pb:'Price / book',fcf_yield:'FCF yield',div_yield:'Dividend yield',eps:'EPS',price:'Share price',mkt_cap:'Market cap'};
const peerCache=new Map();
function parseMetric(row,key){
    const x=num(key==='price'?row.current_price:String(row.stats?.[key]??'').replace(/^\$/,''));
    return ['price','pe','pb'].includes(key)&&!(x>0)?null:x;
}
async function loadPeers(){
    const c=ctx,seq=++c.peerRequest;
    c.results=[];c.loading=true;c.peerError=false;peers();
    const key=c.peers.join(',');
    try{
        let response=peerCache.get(key);
        if(key&&(!response||Date.now()-response.time>300000)){
            const data=await request(API_URL+'/api/peers?tickers='+encodeURIComponent(key));
            if(!Array.isArray(data.results))throw Error();
            response={results:data.results,time:Date.now()};
            if(data.results.some(r=>num(r?.current_price)>0))peerCache.set(key,response);
            if(peerCache.size>30)peerCache.delete(peerCache.keys().next().value);
        }
        if(seq!==c.peerRequest)return;
        c.results=c.peers.map(t=>response?.results?.find(r=>r?.ticker===t&&r.stats)).filter(Boolean);
    }catch{if(seq===c.peerRequest)c.peerError=true}
    finally{if(c===ctx&&seq===c.peerRequest){c.loading=false;if(active==='competitors')peers()}}
}
function peers(){
    const k=ctx.peerKey;
    const own={ticker:ctx.ticker,current_price:state.price,stats:state.stats,currency:view().quote_currency};
    const list=[own,...ctx.results];
    const display=(r,key)=>{
        const n=parseMetric(r,key);
        if(key==='mkt_cap')return esc(String(r.stats?.mkt_cap||'—').replace(/^\$/,''));
        if(!ok(n))return '—';
        if(key==='price'||key==='eps')return fmt(n,2)+(r.currency?' '+esc(r.currency):'');
        return fmt(n,2)+(key.endsWith('yield')?'%':'×');
    };
    const values=list.map(r=>parseMetric(r,k));
    const mid=C.median(values.slice(1));
    const rel=C.change(values[0],mid);
    const options=Object.fromEntries(Object.entries(peerLabels).slice(0,4));
    const table=dataTable(['Metric',...list.map(r=>esc(r.ticker))],Object.entries(peerLabels).map(([key,label])=>`<tr class="${key===k?'ss-picked':''}"><th scope="row">${options[key]?btn('compare:'+key,label,key===k):label}</th>${list.map(r=>`<td>${display(r,key)}</td>`).join('')}</tr>`).join(''));
    const missing=ctx.peers.filter(t=>!ctx.results.some(r=>r.ticker===t&&(parseMetric(r,'price')||parseMetric(r,'pe'))));
    const editor=`<div class="ss-row"><div class="ss-actions">${ctx.peers.map(t=>btn('remove:'+t,esc(t)+' ×',false,`aria-label="Remove ${esc(t)}"`)).join('')}
        ${ctx.peers.length<4?`<form id="ss-add"><input aria-label="Peer ticker" placeholder="Ticker" maxlength="19" required><button type="submit">+ Add</button></form>`:''}</div>${btn('suggest','Reset peers')}</div>
        <div id="ss-error" role="status">${ctx.loading?'Loading peers…':ctx.peerError?'Peer data unavailable.':missing.length?'Missing data for '+esc(missing.join(', ')):''}</div>`;
    $('#competitors').innerHTML=panel(editor+(ctx.peerError||(!ctx.loading&&missing.length)?btn('reload','Retry'):'')+
        `<div class="ss-row ss-bench-head"><h3>Valuation and yield</h3>${group('compare',options,k)}</div>`+
        benchmark(list,k,values,mid,rel,own,display)+heading('Side by side')+table+
        `<small class="ss-bottom">Quotes and company accounts can have different reporting dates. Market caps use local currencies. The peer median excludes ${esc(ctx.ticker)}.</small>`)+
        '<div id="ss-study"></div>';
    if(!ctx.loading)renderStudy();
}
function benchmark(list,k,values,mid,rel,own,display){
    const yieldKey=k.endsWith('yield'), format=n=>ok(n)?fmt(n,2)+(yieldKey?'%':'×'):'—';
    const hi=Math.max(0,...values.filter(ok)),lo=Math.min(0,...values.filter(ok)),width=hi-lo||1;
    const marker=ok(mid)?`<em style="left:${100*(mid-lo)/width}%"></em>`:'';
    const bars=list.map((r,i)=>{
        const n=values[i],offset=ok(n)?Math.min(n,0):0;
        return `<div class="ss-track-row"><b>${esc(r.ticker)}</b><span><i class="${n<0?'neg':''}" style="left:${100*(offset-lo)/width}%;width:${ok(n)?100*Math.abs(n)/width:0}%"></i>${marker}</span><strong>${display(r,k)}</strong></div>`;
    }).join('');
    const earnings=num(own.stats?.eps);
    const price=k==='pe'&&mid>0&&earnings>0&&own.currency==='USD'?
        `<div><span>At peer P/E</span><b>${money(mid*earnings)}</b></div>`:'';
    const gap=yieldKey?signed(C.change(values[0],mid,true),' pp'):signed(rel);
    const rank=C.rank(values,values[0]);
    return `<div class="ss-trend ss-benchmark"><div class="ss-tracks">${bars}
        <small>${ok(mid)?'Dashed line · peer median':'Peer median unavailable'}</small></div>
        <aside class="ss-summary"><span class="ss-label">Peer median · ${peerLabels[k]}</span>
        <h3 class="ss-big">${format(mid)}</h3><p>${esc(ctx.ticker)} · ${format(values[0])}</p>
        <div><div><span>Gap to median</span><b>${gap}</b></div>
        <div><span>Group percentile</span><b>${ok(rank)?fmt(rank,0)+'%':'—'}</b></div>${price}</div></aside></div>`;
}

// Load only the current comparison, reusing each dated series across peer edits.
const seriesCache=new Map(),jobs=[];
let workers=0;
function pump(){
    while(workers<2&&jobs.length){
        const task=jobs.shift();
        workers++;
        task().finally(()=>{workers--;pump()});
    }
}
function studyData(c,t,kind){
    const key=t+':'+kind;
    const hit=seriesCache.get(key);
    if(hit&&Date.now()<hit.until)return hit;
    const item={until:Date.now()+300000};
    seriesCache.set(key,item);
    if(seriesCache.size>48)seriesCache.delete(seriesCache.keys().next().value);
    jobs.push(async()=>{
        if(ctx!==c||active!=='competitors'||!(t===c.ticker||c.peers.includes(t))){
            if(seriesCache.get(key)===item)seriesCache.delete(key);
            if(active==='competitors'&&ctx.results&&!ctx.loading)renderStudy();
            return;
        }
        try{
            const price=kind==='price';
            const r=await request(API_URL+(price?'/api/chart/'+t+'?period=1y&interval=1d':'/api/details/'+t+'/annual'));
            if(price){
                const map=new Map();
                r.dates.forEach((d,i)=>{
                    if(typeof d==='string'&&/^\d{4}-\d\d-\d\d/.test(d)&&ok(r.closes?.[i])&&r.closes[i]>0)map.set(d.slice(0,10),r.closes[i]);
                });
                if(map.size<2)throw Error();
                item.data=map;
            }else{
                if(r.ticker!==t||r.kind!=='annual'||!r.rows?.length)throw Error();
                item.data=r.rows.filter(row=>/^\d{4}-\d\d-\d\d$/.test(row?.end)).map(C.metrics).sort((a,b)=>a.end.localeCompare(b.end));
                if(!item.data.length){delete item.data;throw Error()}
            }
        }catch{item.failed=true;item.until=Date.now()+45000}
        if(active==='competitors'&&ctx.results&&!ctx.loading)renderStudy();
    });
    return item;
}
function refreshStudy(){
    for(const [k,v] of seriesCache)if(v.failed)seriesCache.delete(k);
    renderStudy();
}
const studyNames={revenue:'Revenue growth',net:'Profit growth',op_margin:'Operating margin',net_margin:'Net margin',price:'Share price'};
function annualPoint(rows,r,k){
    if(k.endsWith('_margin'))return r[k];
    return C.change(r[k],C.comparable(rows,r)?.[k]);
}
function profile(data){
    const options={pe:'P/E',pb:'P/B',fcf_yield:'FCF yield',revenue:'Sales growth',op_margin:'Op. margin',net_margin:'Net margin'};
    const raw=data.map(({stock,rows})=>Object.keys(options).map(k=>k in peerLabels?parseMetric(stock,k):
        rows.length?annualPoint(rows,rows.at(-1),k):null));
    const ranks=raw.map(row=>row.map((v,j)=>C.rank(raw.map(a=>a[j]),v,j<2)));
    const t=data.findIndex((d,i)=>i>0&&d.ticker===ctx.compareTo);
    const other=t>0?t:1;
    const pick=Object.fromEntries(data.slice(1).map(d=>[d.ticker,d.ticker]));
    const buttons=group('radar',pick,data[other].ticker);
    const keys=Object.keys(options),dims=keys.map((key,i)=>i).filter(j=>ok(ranks[0][j])&&ok(ranks[other][j]));
    const polar=(n,i)=>{
        const a=i*2*Math.PI/dims.length;
        return [210+n*Math.sin(a),147-n*Math.cos(a)];
    };
    const points=fn=>dims.map((j,i)=>polar(fn(j),i).join(',')).join(' ');
    const shape=[0,other].map(i=>`<polygon stroke-width="2.4" points="${points(j=>ranks[i][j])}" stroke="var(--series-${i?1:0})" fill="var(--series-${i?1:0})" fill-opacity=".15"/>`).join('');
    const grid=[25,50,75,100].map(p=>`<polygon points="${points(()=>p)}" stroke="var(--sw-line)" fill="none"/>`).join('');
    const axes=dims.map((j,i)=>{
        const [x,y]=polar(100,i),[a,b]=polar(125,i);
        return `<path d="M210 147 L${x} ${y}" stroke="var(--sw-line)"/><text x="${a}" y="${b+4}" fill="currentColor" text-anchor="middle" font-size="14">${options[keys[j]]}</text>`;
    }).join('');
    const fig=dims.length>=3?`<svg class="ss-radar" viewBox="0 0 420 294" role="img" aria-label="Group rank comparison for ${esc(ctx.ticker)} and ${esc(data[other].ticker)}">${grid}${axes}${shape}</svg>`:message('Three shared metrics are needed for this comparison.');
    const f=(v,j)=>ok(v)?fmt(v,1)+(j<2?'×':'%'):'—';
    const body=keys.map((key,j)=>{
        const a=raw[0][j],b=C.median(raw.slice(1).map(r=>r[j])),d=ok(a)&&ok(b)?(a-b)*(j<2?-1:1):null;
        const label=d===null?'—':Math.abs(d)<.05?'In line':(a>b?'Higher':'Lower');
        return `<tr><th scope="row">${options[key]}</th><td>${f(a,j)}</td><td>${f(b,j)}</td><td class="${tone(d)}">${label}</td></tr>`;
    }).join('');
    const legend=[ctx.ticker,data[other].ticker].map((name,i)=>`<span style="--key:var(--series-${i})">${esc(name)}</span>`).join('');
    return `<div class="ss-pair ss-profile">${panel(heading('Relative profile',buttons)+fig+
        `<div class="ss-legend">${legend}</div><small>Further out means lower P/E and P/B, or higher yield, growth and margins. Each axis ranks the available companies, with ties sharing a rank.</small>`)}
        ${panel(heading('Where the company differs')+dataTable(['Metric',esc(ctx.ticker),'Peer median','Relative'],body)+
        `<small class="ss-bottom">Latest fiscal years may end in different months. Group percentiles run from 0 to 100 and include ${esc(ctx.ticker)}. Lower multiples alone do not establish better value.</small>`)}</div>`;
}
function historySummary(traces,dates,prices,mode){
    // Keep every row on the same reporting year or trading date.
    const own=traces.find(t=>t.name===ctx.ticker);
    const i=dates.findLastIndex((_,i)=>ok(own.y[i])&&traces.some(t=>t!==own&&ok(t.y[i])));
    if(i<0)return '';
    const period=prices?dates[0]+' to '+dates[i]:'Year ending in '+dates[i];
    const title=prices?'Price change':studyNames[mode];
    const rows=traces.map(t=>{
        const v=t.y[i];
        const caption=ok(v)?signed(prices?v-100:v):'—';
        return `<div style="--key:${t.line.color}"><span>${esc(t.name)}</span><strong>${caption}</strong></div>`;
    }).join('');
    return `<aside class="ss-latest"><h4>${title}</h4><small>${esc(period)}</small>${rows}</aside>`;
}
function renderStudy(){
    const c=ctx,el=$('#ss-study');
    if(!el||active!=='competitors'||!c.results||c.loading)return;
    if(!c.results.length){el.innerHTML=message('Add a valid peer to compare histories and relative strengths.');return}
    const mode=c.studyMode,prices=mode==='price';
    const stocks=[{ticker:c.ticker,stats:state.stats},...c.results];
    const data=stocks.map((stock,i)=>{
        const ticker=stock.ticker;
        const annual=!i&&c.rows.annual?.length?{data:c.rows.annual.map(C.metrics)}:studyData(c,ticker,'annual');
        const trend=prices?studyData(c,ticker,'price'):annual;
        return {ticker,stock,rows:annual.data||[],trend,annual};
    });
    pump();
    const wait=data.some(d=>!d.trend.data&&!d.trend.failed||!d.annual.data&&!d.annual.failed);
    const misses=data.filter(d=>d.trend.failed||d.annual.failed).map(d=>esc(d.ticker));
    const chartTitle=heading('History',group('study',studyNames,mode));
    const usable=data.filter(d=>d.trend.data);
    const common=prices&&usable.length>=2?C.indexed(usable.map(d=>d.trend.data)):[];
    const years=prices?[]:usable.flatMap(d=>d.rows.map(r=>Number(r.end.slice(0,4)))).filter(Number.isFinite);
    const end=Math.max(...years);
    const dates=prices?common.map(r=>r.date):years.length?
        Array.from({length:Math.min(6,end-Math.min(...years)+1)},(_,i)=>String(end-i)).reverse():[];
    const traces=usable.map((d,i)=>({
        name:d.ticker,
        x:dates,y:prices?common.map(r=>r.levels[i]):dates.map(y=>{
            const row=d.rows.find(r=>r.end.startsWith(y));
            return row?annualPoint(d.rows,row,mode)??null:null;
        }),type:'scatter',mode:prices?'lines':'lines+markers',connectgaps:false,
        line:{color:getComputedStyle(el).getPropertyValue('--series-'+data.indexOf(d)).trim(),width:i?2.1:3},
        hovertemplate:'%{y:.2f}'+(prices?'':'%')+'<extra>'+d.ticker+'</extra>'
    })).filter(t=>t.y.some(ok));
    const enough=traces.length>=2&&traces.some(t=>t.name===c.ticker)&&dates.length>=2;
    const note=prices?'One year of provider closing prices, rebased to 100 on the first shared trading day. Local currencies, no FX conversion.':
      'Annual reports grouped by period end year. Growth uses a prior-year comparison with a positive base. Gaps show unavailable figures.';
    const table=traces.length?dataTable(['Company',...dates.slice(-5).map(esc)],traces.map(t=>`<tr><th>${esc(t.name)}</th>${t.y.slice(-5).map(v=>`<td>${ok(v)?fmt(v,2)+(prices?'':'%'):'—'}</td>`).join('')}</tr>`).join('')):'';
    const failures=misses.length?`<div class="ss-row"><small>Some history is unavailable for ${misses.join(', ')}.</small>${btn('refresh-study','Retry history')}</div>`:'';
    const old=$('#ss-peer-history');if(old&&window.Plotly?.purge)Plotly.purge(old);
    const drawPlot=enough&&window.Plotly?.newPlot;
    const summary=drawPlot?historySummary(traces,dates,prices,mode):'';
    const chart='<div id="ss-peer-history"></div>';
    const figure=summary?`<div class="ss-history">${chart}${summary}</div>`:chart;
    el.innerHTML=panel(chartTitle+(wait?message('Loading company history…'):'')+failures+
        (drawPlot?figure:!enough&&!wait?message('Comparable history is unavailable for this selection.'):'')+
        `<small>${note}</small>`+(drawPlot?`<details class="ss-guide"><summary>View latest figures</summary>${table}</details>`:table))+profile(data);
    if(drawPlot){
        const style=getComputedStyle(el);
        const font={color:style.getPropertyValue('--sw-secondary').trim(),family:'Inter, Segoe UI, sans-serif',size:12};
        const axis={gridcolor:style.getPropertyValue('--sw-line').trim(),zeroline:false,automargin:true};
        const target=$('#ss-peer-history');
        Plotly.newPlot(target,traces,{font,margin:{t:15,r:24,b:15,l:30},height:320,paper_bgcolor:'transparent',plot_bgcolor:'transparent',
            xaxis:{...axis,type:prices?'date':'category',showgrid:false,nticks:6},
            yaxis:{...axis,ticksuffix:prices?'':'%'},legend:{orientation:'h',x:0,y:-.16},hovermode:'x unified'},
            {displayModeBar:false,responsive:true,scrollZoom:false}).catch(()=>{target.innerHTML=table});
    }
}
new MutationObserver(()=>{if(active==='competitors')renderStudy()}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});

function holders(){
    const rows=ctx.rows.holders||[];
    const largest=rows[0]?.shares;
    const body=rows.map(r=>`<tr><th scope="row">${esc(r.name)}</th><td>${esc(r.end)}</td><td>${fmt(r.shares,0)}</td><td>${ok(r.pct)?fmt(r.pct,2)+'%':'—'}</td><td><div class="ss-track"><i style="width:${100*r.shares/largest}%"></i></div></td></tr>`).join('');
    $('#ss-holders').innerHTML=panel(heading('Institutional holders',`<small>${ctx.retrieved?'Yahoo Finance · retrieved '+esc(ctx.retrieved.slice(0,10)):''}</small>`)+
        (body?dataTable(['Institution','Reported','Shares','Stake','Relative size'],body)+
        `<small class="ss-bottom">Reporting dates vary. Bars compare share counts with the largest reported position. The list covers available filings only.</small>`:
        message(ctx.pending.has('holders')?'Loading ownership data…':'Institutional holdings unavailable for this security.')+(ctx.errors.has('holders')?btn('retry:holders','Retry'):'')));
}
// Annual disclosures in USD millions. Keep snapshots labelled by fiscal year.
const filings={
    MSFT:{url:'789019/000119312526323660/msft-20260630.htm',
        business:{'Productivity and Business Processes':[139996,120810,106820],'Intelligent Cloud':[137791,106265,87464],'More Personal Computing':[54052,54649,50838]},
        geo:{'United States':[170794,144546,124704],'Other countries':[161045,137178,120418]}},
    AAPL:{url:'320193/000032019326000026/aapl-20260926.htm',
        business:{iPhone:[254098,209586,201183],Services:[123301,109158,96169],Mac:[37929,33708,29984],iPad:[27929,28023,26694],'Wearables, Home and Accessories':[35577,35686,37005]},
        geo:{Americas:[198083,178353,167045],Europe:[127604,111032,101328],'Greater China':[82378,64377,66952],Japan:[30908,28703,25052],'Rest of Asia Pacific':[39861,33696,30658]}}
};
function mix(title,groups){
    const total=Object.values(groups).reduce((sum,a)=>sum+a[ctx.year],0);
    return panel(heading(title,`<small>$${fmt(total/1000,2)}bn</small>`)+Object.entries(groups).sort((a,b)=>b[1][ctx.year]-a[1][ctx.year]).map(([name,a])=>{
        const pct=a[ctx.year]/total*100;
        return `<div class="ss-share"><div class="ss-row"><b>${esc(name)}</b><span>$${fmt(a[ctx.year]/1000,2)}bn · ${fmt(pct)}%</span></div><div class="ss-track"><i style="width:${pct}%"></i></div></div>`;
    }).join(''));
}
function research(){
    const filing=filings[ctx.ticker],study=ctx.study||window.SethiStockFinancialHistory?.study;
    const events=study?.earnings_reaction?.events||[];
    const reports=filing?`<div class="ss-row"><a href="https://www.sec.gov/Archives/edgar/data/${filing.url}" target="_blank" rel="noopener">Revenue mix · FY 2026 Form 10-K ↗</a>${group('year',{0:'2026',1:'2025',2:'2024'},String(ctx.year))}</div>
        <div class="ss-pair">${mix('Business lines',filing.business)}${mix('Geography',filing.geo)}</div>`:'';
    const rows=rowsFor('annual').slice(-5).reverse();
    const capital=['ocf','capex','buybacks','dividends','sbc','conversion','reinvest','sbcRate','shares'].filter(k=>rows.some(r=>ok(r[k])));
    const history=capital.length?dataTable(['Allocation',...rows.map(r=>esc(r.end.slice(0,4)))],capital.map(k=>`<tr><th>${names[k]}</th>${rows.map(r=>`<td>${percent(k)?amount(k,r[k]):k==='conversion'?amount(k,r[k]):compact(r[k])}</td>`).join('')}</tr>`).join('')):message(ctx.pending.has('annual')?'Loading allocation…':'Allocation data unavailable.');
    const earnings=events.length?dataTable(['Date','Est. EPS','Actual','Surprise','1 day','5 days'],[...events].sort((a,b)=>String(b.earnings_date).localeCompare(String(a.earnings_date))).slice(0,8).map(r=>`<tr><th>${esc(r.earnings_date)}</th><td>${fmt(num(r.eps_estimate),2)}</td><td>${fmt(num(r.reported_eps),2)}</td>${['surprise_pct','move_1d_pct','move_5d_pct'].map(k=>`<td class="${tone(num(r[k]))}">${signed(num(r[k]))}</td>`).join('')}</tr>`).join('')):message(study?'No comparable earnings available.':'Earnings have not loaded yet.');
    const valuation=(study?.valuation_bands?.observations||[]).filter(r=>num(r.pe)>0).sort((a,b)=>String(a.date).localeCompare(String(b.date)));
    const med=C.median(valuation.map(r=>num(r.pe)));
    const section=valuation.length?panel(heading('Historical P/E',`<small>${esc(valuation[0].date)} to ${esc(valuation.at(-1).date)} · median ${fmt(med)}×</small>`)+bars(valuation.slice(-8).map(r=>num(r.pe)),valuation.slice(-8).map(r=>String(r.date).slice(2,7)),n=>fmt(n)+'×')):'';
    $('#ss-research').innerHTML=reports+`<div class="ss-pair">${panel(heading('Capital allocation')+history+`<small class="ss-bottom">${ctx.rows.annual?'Yahoo Finance · '+esc(view().reporting_currency||'reporting currency'):'SEC history'} · annual figures</small>`)}${panel(heading('Earnings reactions')+earnings+`<small class="ss-bottom">SethiStock research · price moves after each release</small>`)}</div>`+section+
        (['MSFT','AAPL','AMZN','GOOGL','META','TSLA','JPM','NVDA','V','NFLX'].includes(ctx.ticker)?btn('drivers','Explore revenue drivers ↗'):'');
}
function replacePeers(arr){
    ctx.custom=true;
    ctx.peers=arr;
    loadPeers();
}
$('#dashboard').addEventListener('submit',e=>{
    if(e.target.id!=='ss-add')return;
    e.preventDefault();
    const t=e.target.querySelector('input').value.trim().toUpperCase();
    if(!symbol(t)||ctx.peers.includes(t)||t===ctx.ticker||ctx.peers.length>=4){
        $('#ss-error').textContent='Enter a different, valid ticker.';return;
    }
    replacePeers([...ctx.peers,t]);
});
$('#dashboard').addEventListener('click',e=>{
    const button=e.target.closest('[data-ss]');
    if(!button)return;
    const [action,key]=button.dataset.ss.split(':');
    const c=ctx;
    if(['period','type','mode','unit','source'].includes(action)){
        c[action]=key;
        if(action==='type')c.key=null;
        if(action==='period'&&key==='quarterly'&&!c.sec[key]&&!c.rows[key]){
            window.SethiStockFinancialHistory?.loadSeries(c.ticker,key).then(v=>{
                if(c===ctx&&v&&v.period===key)window.StockStudio.history(c.ticker,v);
            });
        }
        draw();
    }
    if(action==='range'){c.range=key;financials()}
    if(action==='expand'){c.more=!c.more;financials()}
    if(action==='line'){
        c.key=key;financials();
        const trend=$('#ss-fin .ss-trend');
        if(trend?.getBoundingClientRect().top<72)trend.scrollIntoView({block:'center'});
    }
    if(action==='csv')csv();
    if(action==='retry'){c.errors.delete(key);draw()}
    if(action==='method'){c.model.method=key;valuation()}
    if(action==='reset'){c.model=defaults();valuation()}
    if(action==='save'){
        if(!validModel(c.model))return;
        try{
            localStorage.setItem(storageKey(),JSON.stringify({model:c.model,date:new Date().toLocaleDateString('en-GB')}));
            valuation();
            $('#ss-save').textContent='Saved on this device for '+c.ticker+'.';
        }catch{$('#ss-save').textContent='Storage unavailable. Keep this tab open.'}
    }
    if(action==='load'){const s=readModel();if(s){c.model=s.model;valuation()}else $('#ss-save').textContent='Saved model unavailable.'}
    if(action==='study'){c.studyMode=key;renderStudy()}
    if(action==='radar'){c.compareTo=key;renderStudy()}
    if(action==='refresh-study'){refreshStudy()}
    if(action==='compare'){c.peerKey=key;peers()}
    if(action==='remove')replacePeers(c.peers.filter(v=>v!==key));
    if(action==='suggest'){c.custom=false;receive(c.data,c.snapshot)}
    if(action==='reload'){peerCache.delete(c.peers.join(','));loadPeers()}
    if(action==='year'){c.year=Number(key);research()}
    if(action==='drivers'){
        window.SethiStockOpenRevenueDrivers?.(c.ticker);
    }
    if(!button.isConnected)all('[data-ss]').find(b=>b.dataset.ss===button.dataset.ss)?.focus({preventScroll:true});
});
$('#ss-val').addEventListener('input',e=>{
    const key=e.target.dataset.slider||e.target.dataset.number;
    if(!key)return;
    const value=e.target.valueAsNumber;
    ctx.model[key]=value;
    if(e.target.dataset.slider)$('#ss-val [data-number="'+key+'"]').value=value;
    else if(ok(value))$('#ss-val [data-slider="'+key+'"]').value=value;
    $('#ss-save').textContent='Unsaved changes';
    reprice();
});
route(active);
if(location.hash==='#comparisons')requestAnimationFrame(()=>$('#comparisons')?.scrollIntoView());
})();
