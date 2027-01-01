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
    peers:null,custom:false,peerKey:'pe',peerRequest:0,year:0,saved:false,owner:owner()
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
        const pane=$('[data-pane="'+active+'"]');
        if(pane)resizePlots(pane);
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
$('.site-header').addEventListener('click',e=>{
    const a=e.target.closest('[data-stock-page]');
    if(!a||e.defaultPrevented||e.button||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
    e.preventDefault();
    go(a.dataset.stockPage);
});
window.addEventListener('hashchange',()=>{
    route(fromHash()||'overview',true);
    if(location.hash==='#comparisons')$('#ss-charts').open=true;
});
window.addEventListener('popstate',()=>{
    const ticker=new URLSearchParams(location.search).get('ticker');
    if(ticker&&symbol(ticker)&&ticker!==ctx.ticker){
        initial=true;
        route(fromHash()||'overview');
        loadTicker(ticker);
    }
});
$('#ss-charts').addEventListener('toggle',e=>{
    if(e.target.open){window.SethiStockFinancialHistory?.refreshCharts();resizePlots(e.target)}
});
$('#ss-advanced').addEventListener('toggle',e=>{
    if(e.target.open){window.SethiStockValuationV2?.render();resizePlots(e.target)}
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
    all('#ss-advanced,#ss-charts').forEach(el=>el.open=false);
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
    if(active==='valuation'){details('annual');valuation()}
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
function financials(){
    const offset=$('#ss-fin .ss-scroll')?.scrollLeft||0;
    const {period,type,unit,mode}=ctx;
    const history=ctx.source==='sec'&&!!ctx.sec[period];
    const rows=rowsFor(period,history),available=groups[type].filter(k=>rows.some(r=>ok(r[k])));
    let shown=available.filter(k=>ctx.more||!secondary.has(k)||type==='health');
    if(!shown.length)shown=available;
    if(!shown.includes(ctx.key))ctx.key=shown[0];
    const k=ctx.key;
    const latest=rows.at(-1),past=latest&&C.comparable(rows,latest);
    const yearChange=(r,key)=>C.change(r[key],C.comparable(rows,r)?.[key],percent(key));
    const val=(r,key)=>mode==='change'?signed(yearChange(r,key),percent(key)?' pp':'%'):amount(key,r[key]);
    const label=r=>period==='annual'?'FY '+r.end.slice(0,4):r.end.slice(2,7).split('-').reverse().join('/');
    const controls=group('type',{income:'Income',balance:'Balance sheet',cash:'Cash flow',health:'Health'},type);
    const where=ctx.rows[period]&&!history?'Yahoo Finance':ctx.sec[period]?'SEC · core series':'Company data';
    const currency=ctx.rows[period]&&!history?view().reporting_currency:ctx.sec[period]?.metricUnits?.revenue;
    const info=`${where} · ${esc(currency||'Reporting currency unconfirmed')} ${unit} · per-share figures unscaled`;
    const graphRows=rows.slice(-8);
    const change=latest?C.change(latest[k],past?.[k],k&&percent(k)):null;
    const trend=`<div class="ss-trend">
        <div><span class="ss-label">${esc(names[k])}${!k||percent(k)||['leverage','liquidity','conversion'].includes(k)?'':' · '+esc(currency||'local')+(['eps','fcfShare'].includes(k)?'':' '+unit)}</span><h3 class="ss-big">${amount(k,latest?.[k])}</h3>
        <p class="${tone(change)}">${ok(change)?signed(change,percent(k)?' pp':'%')+' year on year':'No comparable prior year'}</p>
        <small>${axis()} ${esc(latest?.end)}</small></div>
        ${bars(graphRows.map(r=>r[k]),graphRows.map(label),v=>amount(k,v))}</div>`;
    const feeds=ctx.rows[period]&&ctx.sec[period]?group('source',{detailed:'Detailed',sec:'SEC history'},ctx.source):'';
    const actions=feeds+group('mode',{values:'Figures',change:'YoY'},mode)+group('unit',{bn:'bn',m:'m'},unit);
    const table=dataTable(['Line item',...rows.slice().reverse().map(r=>`<span title="${esc(r.end)}">${esc(label(r))}</span>`)],shown.map(key=>`<tr class="${k===key?'ss-picked':''}"><th scope="row">${btn('line:'+key,names[key],k===key)}</th>${rows.slice().reverse().map(r=>`<td class="${mode==='change'?tone(yearChange(r,key)):''}">${val(r,key)}</td>`).join('')}</tr>`).join(''));
    const more=available.some(key=>secondary.has(key))&&type!=='health'?btn('expand',ctx.more?'− Summary rows':'+ Show all rows',ctx.more):'';
    const fail=ctx.errors.has(period)?btn('retry:'+period,'Retry detailed data'):'';
    $('#ss-fin').innerHTML=panel(heading(controls,group('period',{annual:'Annual',quarterly:'Quarterly'},period))+
        (k?trend+`<div class="ss-row ss-line"><small>${info}</small><div class="ss-actions">${actions}</div></div>`+table+
        `<div class="ss-row ss-bottom"><div class="ss-actions">${more}${fail}${btn('csv','Export CSV')}</div><small>Choose a line to chart it. Dashes indicate missing figures.</small></div>`:
        message(ctx.pending.has(period)?'Loading statements…':'No comparable statement rows available.')+fail)+
        `<details class="ss-guide"><summary>How to read these numbers</summary>
        <p>YoY uses a matching period within 22 days of a year earlier. Margins change in percentage points. Growth from zero or a negative base is omitted. Charts show the last eight available periods in original levels.</p>
        <p>CapEx, dividends, buybacks and repayments show amounts spent as positive. Free cash flow is operating cash less CapEx. FCF per share uses period-end shares. SEC history uses the core filing series. Detailed statements use the periods supplied by Yahoo Finance. The current ratio divides current assets by current liabilities. Net debt subtracts cash from debt. Leverage uses same-period EBITDA, so a quarterly figure uses one quarter of earnings.</p></details>`);
    if($('#ss-fin .ss-scroll'))$('#ss-fin .ss-scroll').scrollLeft=offset;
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
    const chart=bars(values,list.map(r=>r.ticker),n=>fmt(n,2)+(k.endsWith('yield')?'%':'×'));
    const stats=`<div><span class="ss-label">Peer median · ${peerLabels[k]}</span><h3 class="ss-big">${ok(mid)?fmt(mid,2)+(k.endsWith('yield')?'%':'×'):'—'}</h3>
        <p>${ok(rel)?esc(ctx.ticker)+' '+signed(rel)+' vs median':'Choose comparable peers'}</p>
        <small>${k==='pe'&&mid>0&&num(own.stats?.eps)>0&&own.currency==='USD'?'At peer P/E · '+money(mid*num(own.stats.eps)):'Excludes the selected company'}</small></div>`;
    const options=Object.fromEntries(Object.entries(peerLabels).slice(0,4));
    const table=dataTable(['Metric',...list.map(r=>esc(r.ticker))],Object.entries(peerLabels).map(([key,label])=>`<tr class="${key===k?'ss-picked':''}"><th scope="row">${options[key]?btn('compare:'+key,label,key===k):label}</th>${list.map(r=>`<td>${display(r,key)}</td>`).join('')}</tr>`).join(''));
    const missing=ctx.peers.filter(t=>!ctx.results.some(r=>r.ticker===t&&(parseMetric(r,'price')||parseMetric(r,'pe'))));
    const editor=`<div class="ss-row"><div class="ss-actions">${ctx.peers.map(t=>btn('remove:'+t,esc(t)+' ×',false,`aria-label="Remove ${esc(t)}"`)).join('')}
        ${ctx.peers.length<4?`<form id="ss-add"><input aria-label="Peer ticker" placeholder="Ticker" maxlength="19" required><button type="submit">+ Add</button></form>`:''}</div>${btn('suggest','Reset peers')}</div>
        <div id="ss-error" role="status">${ctx.loading?'Loading peers…':ctx.peerError?'Peer data unavailable.':missing.length?'Missing data for '+esc(missing.join(', ')):''}</div>`;
    $('#competitors').innerHTML=panel(editor+(ctx.peerError||(!ctx.loading&&missing.length)?btn('reload','Retry'):'')+
        `<div class="ss-trend">${stats}${chart}</div>`+heading('Side by side',group('compare',options,k))+table+
        `<small class="ss-bottom">SethiStock and Yahoo Finance · cached snapshots may differ in time and methodology. Market caps use local currency. P/E valuation uses the peer median times selected EPS.</small>`);
}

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
if(location.hash==='#comparisons')$('#ss-charts').open=true;
})();
