(() => {
'use strict';
const {assets,models,sectors,prices,align,series,heatmap,valid,sum,currency,pair,permitted}=PortfolioSeries;
const $=s=>document.querySelector(s);
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const money=(v,d=2)=>v.toLocaleString('en-GB',{style:'currency',currency:'GBP',minimumFractionDigits:d,maximumFractionDigits:d});
const sign=v=>v>0?'+':v<0?'−':'';
const pct=(v,d=2)=>v==null?'—':sign(v)+(Math.abs(v)*100).toFixed(d)+'%';
const change=v=>sign(v)+money(Math.abs(v));
const tone=v=>v>0?'up':v<0?'down':'';
const day=d=>new Date(d).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
const path={
  mine:'M3 7h18v14H3z M8 7V3h8v4 M3 12q9 4 18 0 M12 13v3',
  backtest:'M3 18l5-6 4 3 9-10 M17 5h4v4 M3 21h18',
  compare:'M3 19V8m6 11V4m6 15v-7m6 7V6',
  explore:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0Z M16 8l-2.5 5.5L8 16l2.5-5.5Z',
  sectors:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  plus:'M5 12h14 M12 5v14', down:'M6 9l6 6 6-6',next:'M5 12h14m-6-6 6 6-6 6',
  edit:'M14 5l5 5M3 21l5-1L21 7l-4-4L4 16Z',x:'M6 6l12 12M18 6 6 18',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0Z M12 11v6m0-10v.3',
  lock:'M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3',out:'M5 19 18 6 M7 6h11v11',
  graph:'M3 18l6-7 4 3 8-9m-6 0h6v6', more:'M6 12h.1M12 12h.1M18 12h.1',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
  sort:'M8 20V4L4 8m12-4v16l4-4', data:'M4 6c0-5 16-5 16 0s-16 5-16 0v12c0 5 16 5 16 0V6M4 12c0 5 16 5 16 0'
};
const icon=(k,size=17)=>`<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${k==='more'?4:1.8}" stroke-linecap="round" stroke-linejoin="round"><path d="${path[k]}"/></svg>`;
const btn=(cmd,label,cls='',attr='')=>`<button type="button" class="${cls}" data-do="${cmd}" ${attr}>${label}</button>`;
const dot=c=>`<i style="--c:${c}"></i>`;
const palette=['var(--blue)','#eea52b','#11b399','#8d72ed','#ed7981','#4ea9e9','#a1aec3','#59778c','#ca69c8','#52a43d','#dc7745','#5160be'];
const tabs={mine:'My portfolio',backtest:'Backtest',compare:'Compare',explore:'Explore',sectors:'Sectors',sanchit:'Sanchit’s portfolio'};
const sample={name:'Growth portfolio',amount:10000,w:{MSFT:22,NVDA:18,AMZN:15,'VWRP.L':15,JPM:12,META:10,CASH:8}};
const modal=$('dialog'),content=$('#content'),members=window.SethiWayMembers;
const isFile=location.protocol==='file:';
const link=url=>isFile?'https://sethiway.com/'+url:url;
const journal=hash=>link('portfolio-journal.html#'+hash);
let owner=members?.session?.user?.id||'',shelf,storageOK,period=12,span=10,by='Holding',holdTab='Holdings';
let bench=['SPY'],view,request,snapshot,filter='All',sortKey='end',dir=-1,unit='£',toastTimer,home=[],draft,editorUnit;
const active=()=>shelf.list[shelf.index]||sample;
const kind='virtual_portfolios';
let workspace,loading=false,saving=false,generation=0;
let adding=new URLSearchParams(location.search).get('add')?.trim().toUpperCase();
let receipt=false,guestCopy;
const guestKey='sw-virtual-85:browser';
function finishReview(){
  adding=null;
  history.replaceState(null,'','sethiportfolio.html#mine');
  render();
}
async function openAnalysis(scenario=false){
  try{
    const {signal}=request;
    const ticket=await ConnectModel.send(owner,shelf.index,active());
    if(!signal.aborted){
      const destination=scenario?'macro-scenarios.html':'sethiquant.html';
      location.assign(destination+new URL(ticket,document.baseURI).search);
    }
  }catch{toast('Allow tab storage and try again to open this portfolio.')}
}
function proposalView(signal){
  const ticker=adding;
  $('#head h1').textContent=ConnectModel.stock(ticker)?'Add '+ticker:'Add holding';
  $('#source')?.remove();
  $('#head .actions').innerHTML='<a class="outline" href="sethistock.html?ticker='+encodeURIComponent(ticker)+'">← Back to SethiStock</a>';
  if(owner&&!workspace){
    content.innerHTML='<div role="status" class="panel empty">Account portfolios are unavailable. Refresh to retry before editing.</div>';
    return;
  }
  if(!owner&&members?.hasStoredSession?.()){
    content.innerHTML='<div role="status" class="panel empty waiting-session waiting">Checking your account… If sign-in fails, reopen from Home.</div>';
    return;
  }
  reviewAllocation(content,{ticker,list:shelf.list,index:shelf.index,sample,owner,signal,cancel:finishReview,
    save:async (book,index)=>{
      if(saving||loading||signal.aborted||!valid(book))throw Error('Check the allocation and retry.');
      if(!owner&&(!storageOK||members?.hasStoredSession?.()))throw Error('Browser storage unavailable or sign-in pending. Nothing saved.');
      const next=structuredClone(shelf);
      next.index=index;next.list[index]=book;
      if(!await commit(next)||!owner&&!storageOK)throw Error('Not saved. Check storage or reload to get the latest portfolio.');
      if(signal.aborted)return;
      bench=['SPY'];receipt=true;finishReview();
    }});
}
function receiptView(){
  $('#head h1').textContent='Portfolio saved';
  $('#source')?.remove();
  $('#head .actions').replaceChildren();
  const b=active();
  content.innerHTML=`<section class="cx cx-card cx-done"><div class="cx-badge">${ConnectUI.glyph('tick')}</div>
    <h2>${esc(b.name)}</h2><p>${money(b.amount)} · ${ConnectModel.mix(b).rows.length} invested holdings · ${money(b.amount*(b.w.CASH||0)/100)} cash</p>
    <p>Saved ${owner?'to your account':'in this browser'}. Open the same starting allocation in SethiQuant to explore risk.</p>
    <div class="actions">${btn('dismiss','View portfolio','outline')}${btn('macro','Test scenarios','outline')}${btn('quant','Analyse in SethiQuant '+ConnectUI.glyph('right'),'primary')}</div></section>`;
}
function checked(obj){
  if(!Array.isArray(obj?.list)||!obj.list.every(valid)||!Number.isInteger(obj.index)||
    !(obj.list[obj.index]||(!obj.list.length&&obj.index===0)))throw Error();
  return obj;
}
function local(id){
  return checked(JSON.parse(localStorage.getItem('sw-virtual-85:'+id))??{index:0,list:[]});
}
function status(){
  if(!owner)return storageOK?'Saved in this browser. Sign in to save to your account.':'Storage unavailable. Changes are temporary.';
  if(loading)return 'Loading your portfolios…';
  if(!workspace)return 'Account storage unavailable. Refresh to retry.';
  return saving?'Saving to your account…':'Portfolios save to your account.';
}
async function restore(){
  const token=++generation,id=owner;
  shelf={index:0,list:[]};storageOK=true;workspace=null;saving=false;loading=!!id;
  if(!id){
    try{shelf=local('browser');guestCopy=localStorage.getItem(guestKey)}catch{storageOK=false}
    render();return;
  }
  render();
  try{
    const db=await members.openWorkspaceStorage(id);
    if(token!==generation)return;
    const saved=db.get(kind);
    if(saved==null){
      let previous;
      try{previous=local(id)}catch{}
      if(previous?.list.length){
        await db.save(kind,previous);
        if(token!==generation)return;
        shelf=previous;
      }
    }else shelf=checked(saved);
    workspace=db;
  }catch{if(token===generation)toast('Could not load account portfolios. Refresh to retry.')}
  if(token===generation){loading=false;render();if(workspace&&wantsHome)session()}
}
async function commit(next){
  if(saving||loading)return false;
  if(!owner){
    try{
      if(storageOK){
        if(localStorage.getItem(guestKey)!==guestCopy)return false;
        const raw=JSON.stringify(next);
        localStorage.setItem(guestKey,raw);guestCopy=raw;
      }else if(adding)return false;
    }catch{storageOK=false;if(adding)return false}
    shelf=next;
    return true;
  }
  if(!workspace){toast(status());return false}
  const token=generation;
  saving=true;
  const button=modal.querySelector('#editor .primary,[data-do="confirm"]');
  const label=button?.textContent;
  if(button){button.disabled=true;button.textContent='Saving…'}
  const note=$('#saveStatus');
  if(note)note.textContent=status();
  try{
    await workspace.save(kind,next);
    if(token!==generation)return false;
    shelf=next;return true;
  }catch(err){
    if(token===generation){
      const message='Not saved. '+err.message;
      if($('#err'))$('#err').textContent=message;
      else if(modal.open){const p=modal.querySelector('p');if(p)p.textContent=message}
      else toast(message);
    }
    return false;
  }finally{
    if(button){button.disabled=false;button.textContent=label}
    if(token===generation){saving=false;if($('#saveStatus'))$('#saveStatus').textContent=status()}
  }
}
function toast(msg){
  $('#toast').textContent=msg;clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>$('#toast').textContent='',3700);
}
function show(title,body){
  // Remove stale form controls before reusing the native dialog.
  modal.innerHTML=`<div class="row"><h2 id="modalTitle">${title}</h2>${btn('close',icon('x',20),'bare','aria-label="Close"')}</div>${body}`;
  if(!modal.open)modal.showModal();
  modal.scrollTop=0;
  (modal.querySelector('[autofocus],input:not([type=checkbox])') || modal.querySelector('button'))?.focus({preventScroll:true});
}
function go(id){
  if(modal.open)modal.close();
  if(location.hash!=='#'+id)location.hash=id;
  else render();
  window.scrollTo(0,0);
}
function model(i){let [name,,,w]=models[i];return {name,amount:active().amount,w}}
function pick(k){
  if(k.startsWith('m:'))return model(+k.slice(2));
  if(k.startsWith('p:'))return shelf.list[+k.slice(2)];
  return {name:assets[k][0],amount:active().amount,w:{[k]:100}};
}
function normaliseBench(){
  bench=bench.filter(k=>pick(k)&&pick(k)!==active());
  if(!bench.length)bench=['SPY'];
}
function group(opts,val,cmd){
  return `<div class="segment">${opts.map(k=>btn(cmd+':'+k,esc(k),'',`aria-pressed="${val===k}"`)).join('')}</div>`;
}
function renderHead(){
  for(const a of document.querySelectorAll('.site-header a[href^="#"]')){
    if(a.hash==='#'+view)a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  }
  const isMain=view==='mine',isBook=isMain||view==='compare'||view==='backtest';
  $('#tabs').innerHTML=Object.entries(tabs).map(([id,label])=>`<a href="#${id}" ${view===id?'aria-current="page"':''}>${id==='sanchit'?'<img src="profile.jpg" alt="">':icon(id,18)}${id==='sanchit'?'<b>'+label+'</b><span>Sanchit</span>':label}</a>`).join('');
  const title=isMain?btn('switch',esc(active().name)+icon('down',21),'name bare','aria-haspopup="dialog" title="Switch portfolio"'):{backtest:'Backtest & analytics',compare:'Compare portfolios',explore:'Explore portfolios',sectors:'Sector returns',sanchit:'Sanchit’s portfolio'}[view];
  const sourceMenu=btn('method',icon('data',15)+'Market history','source','id="source"');
  $('#head').innerHTML=`<div class="title"><a class="word" href="#mine">Sethi<span>Portfolio</span></a><h1>${title}</h1>${isBook||view==='sectors'?sourceMenu:''}</div><div class="actions">${isMain?
    (shelf.list.length?btn('macro','Scenarios','outline')+btn('quant','Analyse risk','outline'):'')+btn('edit',icon('edit')+'Edit holdings','outline')+btn('new',icon('plus',19)+'New portfolio','primary'):
    view==='backtest'?(shelf.list.length?btn('quant','Analyse saved in Quant','outline'):''):
    view==='compare'?btn('bench',icon('plus')+'Add comparison','primary'):view==='explore'?btn('new',icon('plus')+'Build your own','primary'):
    view==='sectors'?group(['5Y','10Y','20Y'],span+'Y','span'):''}</div>`;
  $('footer').innerHTML=`<span>${icon('lock',14)} <span id="saveStatus" role="status">${status()}</span></span>${btn('method',icon('info',15)+'Data & calculations','bare')}`;
}
function chart(seriesList,days){
  const s=seriesList[0], compare=view==='compare', b=seriesList[1];
  const long=period>12;
  const opts=!bench.includes('founder')?['1M','3M','6M','1Y','5Y','10Y']:['1M','3M','6M','1Y'];
  const legend=seriesList.map((p,i)=>`<span class="key"><i style="--c:${palette[i]}" class="${i===1?'dash':''}"></i>${esc(p.name)} <b>${pct(p.r)}</b></span>`).join('');
  const dates=day(days[0])+' – '+day(days.at(-1));
  const stale=(long?Date.now()-Date.parse(days.at(-1))>35*86400000:window.SethiWayDateUtils.isStaleDay(days.at(-1)));
  const gap=(Date.parse(days.at(-1))-Date.parse(days[0]))/86400000<period*30.4375-7||(long&&days.length<period+1)
    ||days.some((d,i)=>i&&Date.parse(d)-Date.parse(days[i-1])>(long?31:5)*86400000);
  return `<section class="panel performance">
    <div class="row flex"><div class="value"><div class="caption">${compare?'Growth of '+money(s.amount,Number.isInteger(s.amount)?0:2):shelf.list.length?'Modelled value':'Example allocation · Modelled value'} ${btn('method',icon('info',15),'bare','aria-label="About these figures"')}</div>
    <div class="readout"><strong>${money(s.end)}</strong><span class="tag ${tone(s.gain)}">${pct(s.r)}</span></div>
    <div class="sub"><b class="${tone(s.gain)}">${change(s.gain)}</b> from ${money(s.amount,Number.isInteger(s.amount)?0:2)} · ${Math.abs(s.r-b.r)<.00005?'Level with':Math.abs((s.r-b.r)*100).toFixed(2)+' pp '+(s.r>b.r?'ahead of':'behind')} ${esc(b.name)}</div></div>
    <div class="period">${group(opts,period>=12?period/12+'Y':period+'M','period')}</div></div>
    <div class="row flex legend"><div class="keys">${legend}</div>${compare?group(['£','%'],unit,'unit'):btn('bench',icon('plus',15)+'Compare','link')}</div>
    <div id="plot" tabindex="0" role="slider" aria-label="Chart date. Use arrow keys to inspect values" aria-valuemin="0" aria-valuemax="${days.length-1}"></div>
    <div class="row flex plotnote"><span>${dates}</span><span>${long?'Shared months':'Matching closes'} · GBP</span></div>
    ${stale||gap?'<p class="warn">'+(stale?'Latest shared date may be stale. ':'')+(gap&&!stale?'Limited common history. The chart covers the dates shown.':'')+'</p>':''}
    ${bench.includes('founder')?'<p class="warn">Sanchit’s series uses the journal’s recorded trades. Both returns start at the first shared close, so they can differ from the journal’s since-inception figure.</p>':''}
  </section>`;
}
function plot(){
  const el=$('#plot');
  if(!el||!snapshot)return;
  const {list,days}=snapshot, ratios=view==='compare'&&unit==='%';
  const width=el.clientWidth,height=el.clientHeight;
  if(!width)return;
  const values=list.map(p=>p.path.map(v=>ratios?v/p.amount-1:v/p.amount*list[0].amount));
  const lo=Math.min(...values.flat()),hi=Math.max(...values.flat()),diff=Math.max(hi-lo,Math.abs(hi)*1e-7,1e-8);
  const rough=diff/4,base=10**Math.floor(Math.log10(rough));
  const step=Math.max(ratios?.0001:.01,([1,1.5,2,2.5,3,4,5,6,8,10].find(v=>v*base>=rough)||10)*base);
  const min=Math.floor(lo/step)*step,max=Math.max(Math.ceil(hi/step)*step,min+step);
  const tickDecimals=Math.min(4,Math.max(0,-Math.floor(Math.log10(step*(ratios?100:1)))+1));
  const fmt=v=>ratios?+(v*100).toFixed(tickDecimals)+'%':money(v,step<1?2:step%1?1:0);
  const L=Math.max(fmt(min).length,fmt(max).length)*7.3+12,R=width-10,B=height-30,T=12;
  const x=i=>L+i/(days.length-1)*(R-L),y=v=>T+(max-v)/(max-min)*(B-T);
  let lines='';
  for(let j=0;j<=Math.round((max-min)/step);j++){
    const a=min+j*step;
    lines+=`<path d="M${L} ${y(a)}H${R}" stroke="var(--border)" stroke-dasharray="3 4"/><text x="0" y="${y(a)+4}">${fmt(a)}</text>`;
  }
  const n=Math.min(days.length-1,width<430?3:width<620?5:7);
  for(let j=0;j<=n;j++){
    const i=Math.round((days.length-1)*j/n);
    const label=new Date(days[i]).toLocaleDateString('en-GB',{timeZone:'UTC',...period>12?{month:'short',year:'2-digit'}:period<=3?{day:'numeric',month:'short'}:{month:'short',year:'2-digit'}});
    lines+=`<text x="${x(i)}" y="${height-5}" text-anchor="${j===0?'start':j===n?'end':'middle'}">${label}</text>`;
  }
  const paths=values.map((arr,j)=>{
    const d=arr.map((v,i)=>(i?'L':'M')+x(i).toFixed(1)+','+y(v).toFixed(1)).join('');
    return `${j?'':`<path d="${d}V${B}H${L}Z" fill="url(#wash)"/>`}<path d="${d}" stroke="${palette[j]}" fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="${j?1.9:2.5}" ${j===1?'stroke-dasharray="5 4"':''}/><circle cx="${R}" cy="${y(arr.at(-1))}" r="${j?3.5:4.5}" fill="${palette[j]}" stroke="var(--paper)" stroke-width="2"/>`;
  }).reverse().join('');
  el.innerHTML=`<svg width="100%" height="100%" aria-hidden="true"><defs><linearGradient id="wash" x2="0" y2="1"><stop stop-color="var(--blue)" stop-opacity=".21"/><stop offset="1" stop-color="var(--blue)" stop-opacity=".015"/></linearGradient></defs>${lines}${paths}<g id="hair"></g></svg><div hidden id="tip"></div>`;
  let pos=days.length-1;
  function point(i,show=true){
    pos=Math.max(0,Math.min(days.length-1,i));
    const label=day(days[pos]);
    const val=j=>ratios?pct(values[j][pos]):money(values[j][pos]);
    el.setAttribute('aria-valuenow',pos);
    el.setAttribute('aria-valuetext',label+' '+list.map((p,j)=>p.name+' '+val(j)).join(', '));
    const tip=$('#tip');tip.hidden=!show;
    $('#hair').innerHTML=show?`<path d="M${x(pos)} ${T}V${B}" stroke="var(--muted)" stroke-dasharray="3 3"/>`+values.map((a,j)=>`<circle cx="${x(pos)}" cy="${y(a[pos])}" r="4" fill="${palette[j]}" stroke="var(--paper)" stroke-width="1.5"/>`).join(''):'';
    if(show){
      tip.innerHTML='<strong>'+label+'</strong>'+list.map((p,j)=>`<div class="row"><span>${dot(palette[j])}${esc(p.name)}</span><b>${val(j)}</b></div>`).join('');
      tip.style.left=Math.max(0,Math.min(width-tip.offsetWidth,x(pos)+(x(pos)>width/2?-tip.offsetWidth-10:10)))+'px';
    }
  }
  point(pos,false);
  el.onpointermove=el.onpointerdown=e=>point(Math.round((e.clientX-el.getBoundingClientRect().left-L)/(R-L)*(days.length-1)));
  el.onpointerleave=el.onblur=()=>point(pos,false);
  el.onkeydown=e=>{
    if(['ArrowLeft','ArrowRight','Home','End','Escape'].includes(e.key)){
      e.preventDefault();point(({ArrowLeft:pos-1,ArrowRight:pos+1,Home:0,End:days.length-1,Escape:pos})[e.key],e.key!=='Escape');
    }
  };
}
const observer=new ResizeObserver(plot);
function allocation(s){
  const items=new Map();
  for(const p of s.parts){
    const a=assets[p.t];
    const k=by==='Holding'?p.t:by==='Sector'?sectors[a[1]]||a[1]:currency(p.t);
    items.set(k,(items.get(k)||0)+p.end/s.end);
  }
  let rows=[...items].sort((a,b)=>b[1]-a[1]);
  if(rows.length>6)rows=[...rows.slice(0,5),['Other ('+(rows.length-5)+')',sum(rows.slice(5).map(r=>r[1]))]];
  let off=0;
  const ring=rows.map(([key,v],j)=>{
    const gap=rows.length===1?0:Math.min(.6,v*30);
    const slice=`<circle cx="100" cy="100" r="82" pathLength="100" fill="none" stroke="${palette[j]}" stroke-width="24" stroke-dasharray="${100*v-gap} 100" stroke-dashoffset="${-off}" transform="rotate(-90 100 100)"/>`;
    off+=v*100;return slice;
  }).join('');
  return `<section class="panel allocation"><div class="row"><h2>Allocation</h2><select id="group" aria-label="Group allocation">${['Holding','Sector','Currency'].map(k=>`<option ${k===by?'selected':''}>${k}</option>`).join('')}</select></div>
    <div class="ring"><svg viewBox="0 0 200 200" aria-hidden="true">${ring}</svg><div><b>${items.size}</b><span>${by==='Currency'?(items.size===1?'Currency':'Currencies'):by+(items.size===1?'':'s')}</span></div></div>
    <div class="weights">${rows.map(([k,v],i)=>`<div class="row"><span>${dot(palette[i])}${esc(k==='CASH'?'Cash':k)}</span><b>${(v*100).toFixed(1)}%</b></div>`).join('')}</div>
    <div class="row bottom"><span>End weights</span>${btn('edit','Edit mix '+icon('next',15),'link')}</div></section>`;
}
function spark(arr){
  const min=Math.min(...arr),range=Math.max(...arr)-min||1;
  const points=arr.map((v,i)=>100*i/(arr.length-1)+','+(26-23*(v-min)/range)).join(' ');
  return `<svg class="spark ${tone(arr.at(-1)-arr[0])}" viewBox="0 0 100 30" aria-hidden="true"><polyline points="${points}" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/></svg>`;
}
function badge(t){
  const col={NVDA:'#507b12',MSFT:'#2563eb',META:'#0866ff',AMZN:'#cc6400',JPM:'#253a65','VWRP.L':'#a52447',AAPL:'#425167',CASH:'#07805f'}[t]||'#505ac1';
  return `<span class="badge" style="--c:${col}">${t==='CASH'?'£':t==='MSFT'?'<span class="ms"></span>':t==='AMZN'?'a':t==='META'?'∞':t.split('.')[0].slice(0,2)}</span>`;
}
function holdings(s){
  const sorted=s.parts.slice().sort((a,b)=>dir*(sortKey==='t'?a.t.localeCompare(b.t):a[sortKey]-b[sortKey]));
  const drivers=holdTab==='What moved it?';
  const max=Math.max(1,...s.parts.map(p=>Math.abs(p.gain)));
  const cols=drivers?[['t','Holding'],['local','Price'],['fx','Currency'],['','Impact'],['gain','Contribution']]:[['t','Holding'],['w','Start weight'],['end','End weight'],['','Trend'],['end','End value'],['gain','Gain / loss']];
  return `<section class="panel holdings"><div class="row flex"><div class="subtabs">${['Holdings','What moved it?'].map(k=>btn('tab:'+k,k,'bare',`aria-pressed="${holdTab===k}"`)).join('')}</div>${btn('addholding',icon('plus',16)+'Add holding','link')}</div>
   <div class="scroll"><table class="${drivers?'drivers':''}"><thead><tr>${cols.map(([k,l])=>`<th>${k?btn('sort:'+k,l+icon('sort',13),'bare'):l}</th>`).join('')}</tr></thead>
   <tbody>${sorted.map(p=>`<tr><td>${btn('detail:'+p.t,badge(p.t)+`<span><b>${p.t==='CASH'?'GBP':p.t}</b><small>${esc(assets[p.t][0])}</small></span>`,'bare asset')}</td>
   ${drivers?`<td class="${tone(p.local)}">${change(p.local)}</td><td class="${tone(p.fx)}">${change(p.fx)}</td><td><div class="impact"><em class="${tone(p.gain)}" style="width:${Math.abs(p.gain)/max*50}%"></em></div></td>`:
     `<td>${p.w.toFixed(1)}%</td><td>${(p.end/s.end*100).toFixed(1)}%</td><td>${spark(p.path)}</td><td>${money(p.end)}<small>${(p.end/s.end*100).toFixed(1)}%</small></td>`}
   <td class="${tone(p.gain)}"><b>${change(p.gain)}</b><small>${pct(p.gain/(drivers?s.amount:p.start))}</small></td></tr>`).join('')}</tbody></table></div>
   <div class="row flex bottom"><span>${drivers?'Contributions use the full starting value. Currency includes the price interaction.':'Fixed holdings · Cash earns no interest'}</span>${btn('go:compare','Compare portfolios '+icon('next'),'link')}</div></section>`;
}
function metrics(list){
  return `<section class="panel tablepanel"><h2>Side by side</h2><div class="scroll"><table><thead><tr><th>Portfolio</th><th>Return</th><th>Annualised</th><th>Volatility</th><th>Max drawdown</th><th>Sharpe</th><th>End value</th></tr></thead><tbody>
  ${list.map((s,j)=>`<tr><td>${dot(palette[j])}<b>${esc(s.name)}</b></td><td class="${tone(s.r)}">${pct(s.r)}</td><td>${pct(s.annual)}</td><td>${s.vol==null?'—':(s.vol*100).toFixed(2)+'%'}</td><td>${pct(s.dd)}</td><td>${s.sharpe?.toFixed(2)??'—'}</td><td>${money((1+s.r)*list[0].amount)}</td></tr>`).join('')}
  </tbody></table></div><p>Equal starting capital · Annualised volatility from ${period>12?'monthly':'daily'} returns · Zero risk-free rate for this comparison. ${btn('method','Method','link')}</p></section>`;
}
function art(i){
  const strokes=[
    '<circle r="37"/><ellipse rx="16" ry="37"/><path d="M-37 0H37M-32 18H32M-32-18H32"/><ellipse rx="58" ry="15" transform="rotate(-30)"/>',
    Array.from({length:7},(_,j)=>`<rect transform="rotate(${j*51.43})" x="-8" y="-44" width="16" height="27" rx="4" fill="#ffffff33"/>`).join(''),
    '<path d="M0 38V-16Q0-35 26-38Q30-9 0-8M0 9Q-38 10-36-22Q-4-20 0 9M0 25Q37 25 37-6Q3-6 0 25M-27 38H27"/>',
    '<rect x="-30" y="-30" width="60" height="60" rx="8"/><rect x="-19" y="-19" width="38" height="38" rx="4" fill="#ffffff30"/>'+[0,90,180,270].map(r=>`<path transform="rotate(${r})" d="M-15 30v15M0 30v15M15 30v15"/>`).join(''),
    '<path d="M-52 20H52M-33 33V-26M33 33V-26M-52 9Q-35-3-33-26Q0 47 33-26Q35-3 52 9M-20-5v25M0 10v10M20-25v45M-45 33H45"/>',
    [0,90,180,270].map(r=>`<path transform="rotate(${r})" fill="#ffffff25" d="M4 4h38A38 38 0 0 1 4 42Z"/>`).join('')
  ];
  return `<svg aria-hidden="true" viewBox="-70 -55 140 110" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round">${strokes[i]}</svg>`;
}
function explore(){
  return `<div class="row flex filters"><span>Curated starting allocations · Copy any mix to make it your own.</span>${group(['All','Diversified','Growth','Income'],filter,'filter')}</div>
    <div class="models">${models.map(([name,type,desc,w],i)=>filter==='All'||type===filter?`
    <article class="panel model"><div class="art" style="--art:${['#1752b7','#5243bb','#087566','#164064','#9d5122','#235890'][i]}"><div><small>${type}</small><h2>${name}</h2></div>${art(i)}</div>
    <p>${desc}</p><div class="mix">${Object.keys(w).map((t,j)=>`<i style="flex:${w[t]};--c:${palette[j]}"></i>`).join('')}</div>
    <div class="tickers">${Object.keys(w).join(' · ')}</div><div class="row">${btn('model:'+i,'View mix','link')}${btn('copy:'+i,'Use portfolio '+icon('next'),'outline')}</div></article>`:'').join('')}</div>`;
}
function modelDetail(i){
  const p=model(i);
  show(esc(p.name),`<p>${models[i][2]}</p>${Object.entries(p.w).map(([t,w],j)=>`<div class="line row"><span>${dot(palette[j])}${t} · ${assets[t][0]}</span><b>${w.toFixed(1)}%</b></div>`).join('')}
   <div class="actions end">${btn('against:m:'+i,'Compare with mine','outline')}${btn('copy:'+i,'Use portfolio','primary')}</div>`);
}
function founder(){
  return `<div class="founder"><article class="panel"><div class="intro"><img src="profile.jpg" alt="Sanchit Sethi"><div><h2>Fundamental portfolio</h2><p>Sanchit Sethi · Public investment journal</p></div></div>
    <p>My aim is to outperform the S&amp;P 500 over the long term by buying quality businesses at attractive valuations. When I can’t find a better opportunity, I keep the capital in the benchmark.</p>
    <div class="actions">${btn('against:founder',icon('compare')+'Compare with mine','primary')}${btn('founderCopy','Copy allocation','outline')}<a class="outline" href="${journal('performance')}">Full portfolio ${icon('out')}</a></div>
    <p class="note">The journal follows recorded trades. Your model holds its starting mix without rebalancing. Compare both over their shared dates.</p></article>
    <aside class="panel"><h2>Inside the journal</h2>${[['holdings','Current holdings'],['decisions','Investment decisions'],['attribution','Performance attribution'],['portfolio-lab','Portfolio Lab']].map(([id,label])=>`<a href="${journal(id)}" class="row line">${label}${icon('out')}</a>`).join('')}</aside></div>`;
}
let sortYear=-1;
function quilt({rows,years},missing){
  const order=(a,b)=> (b??-Infinity)-(a??-Infinity);
  const score=r=>sortYear<0?r.annual:r.returns[sortYear];
  const ranked=rows.slice().sort((a,b)=>order(score(a),score(b)));
  const chosen=sortYear<0?'Annualised':years[sortYear];
  const heading=(k,i)=>`<th>${btn('rank:'+i,k+(sortYear===i?' ↓':''),sortYear===i?'link':'bare')}</th>`;
  const latest=years.at(-1);
  const stale=latest<new Date().getUTCFullYear()-1;
  return `<section class="panel quilt"><div class="row flex"><h2>US sectors · ${years[0]}–${latest}</h2><span class="scale">Loss <i></i> Gain</span></div>
    <p>Sector ETF returns in GBP. Select a year to rank the sectors or a cell to inspect it.</p>
    ${missing.length||stale?`<p class="warn">${stale?'Latest shared date may be stale. ':''}${missing.length?'No data for '+missing.join(', '):''}</p>`:''}
    <div class="scroll" tabindex="0" aria-label="Sector return table"><table><thead><tr><th>Sector</th>${years.map(heading).join('')}${heading('Annualised',-1)}<th>Total</th></tr></thead>
    <tbody>${ranked.map((r,rank)=>`<tr><td>${btn('sector:'+r.t,`<small>${score(r)==null?'–':rank+1}</small>${sectors[r.t]}`,'bare')}</td>${r.returns.map((n,i)=>`<td>${n===null?'—':btn('cell:'+r.t+':'+i,pct(n,1),'tile',`style="--tone:${n<0?'#ec5365':'#04b587'};--opacity:${Math.min(.56,.08+Math.abs(n)*1.4)}" aria-label="${sectors[r.t]} ${years[i]} ${pct(n)}"`)}</td>`).join('')}<td><b>${pct(r.annual,1)}</b></td><td>${pct(r.total,1)}</td></tr>`).join('')}</tbody></table></div>
    <div class="bottom row flex"><span>Ranked by ${chosen} · Gaps indicate unavailable history.</span>${btn('method','How this works','link')}</div></section>`;
}
function sectorDetail(t,i){
  const {rows,years}=snapshot;
  const r=rows.find(s=>s.t===t);
  const field=i==null?'annual':'returns';
  const metric=row=>field==='annual'?row.annual:row.returns[i];
  const sorted=rows.filter(s=>metric(s)!=null).sort((a,b)=>metric(b)-metric(a));
  const n=metric(r);
  show(sectors[t],`<p>Adjusted ETF history · ${t} in GBP</p>
   <div class="line row">${i==null?'Annualised return':years[i]+' return'} <b class="${tone(n)}">${pct(n)}</b></div>
   ${n===null?'':`<div class="line row">Rank <b>${sorted.indexOf(r)+1} of ${sorted.length}</b></div>`}
   <div class="line row">${span}-year return <b>${pct(r.total)}</b></div>
   <div class="line row">Growth of £10,000 <b>${r.total==null?'—':money((1+r.total)*10000)}</b></div>
   <p>Full calendar years ${years[0]}–${years.at(-1)}. The portfolio comparison uses the selected portfolio period.</p>
   <div class="actions end">${btn('against:'+t,'Compare with mine','primary')}</div>`);
}
function detail(t){
  const s=snapshot.list[0],p=s.parts.find(x=>x.t===t);
  show(assets[t][0],`<p>Market history · ${day(snapshot.days[0])} – ${day(snapshot.days.at(-1))}</p>
    ${[['Start value',money(p.start)],['Price effect',change(p.local)],['Currency effect',change(p.fx)],['End value',money(p.end)],['Contribution',pct(p.gain/s.amount,2)+' of starting capital']].map(([k,v])=>`<div class="row line">${k}<b>${v}</b></div>`).join('')}
    ${t==='CASH'?'':`<div class="scenario"><label class="row" for="whatif">What if I changed the weight? <b id="newWeight">${p.w.toFixed(2)}%</b></label>
    <input type="range" id="whatif" data-ticker="${t}" value="${p.w}" min="0" step="any" max="${p.w+(s.w.CASH||0)}">
    <output id="effect">End value ${money(s.end)}</output>
    <p>The difference comes from starting cash. Your saved mix is unchanged.</p>
    ${btn('variant','Create a copy with this mix','link')}</div>`}
    <div class="actions end">${t!=='CASH'&&!sectors[t]&&!['Broad market','Bonds','Commodities'].includes(assets[t][1])?`<a class="outline" href="${link('sethistock.html?ticker='+encodeURIComponent(t)+'&source=portfolio')}">SethiStock ${icon('out')}</a>`:''}${btn('edit','Edit allocation','primary')}</div>`);
}
function method(){
  show('Data & calculations',`<h3>Market history</h3><p>Prices come from Yahoo Finance via SethiStock. We use provider-adjusted closing prices and convert USD and EUR quotes to pounds at the corresponding exchange rate. London prices quoted in pence are divided by 100. The currency view groups listings by quote currency. A fund can hold investments in other currencies.</p>
  <p>The Growth portfolio is an example allocation. Returns use market history. SPY, QQQ, ISF.L and VWRP.L track equity indices and may differ from the indices. No extra dividends, tax, trading costs or charges are added. The journal uses its own recorded transactions and fees.</p>
  <p>When available, saved closing prices appear first. Check the dates below the chart. “Saved history” means the latest refresh was unavailable. Sector rankings use completed years only.</p>
  <h3>Portfolio model</h3><p>Starting amounts buy fractional units on the first shared date. These units and any GBP cash are held to the last shared date. Changing the period resets the starting mix. Deposits, withdrawals and actual trading records are outside this model. The currency effect includes the interaction with price moves. All end weights include cash.</p>
  <h3>Comparison</h3><p>Each line starts at the active portfolio’s initial capital. Annualised return uses elapsed calendar days for periods of about a year or more. Drawdown is the worst decline from a running peak. Longer market comparisons use completed monthly bars, labelled by month end. Sanchit’s record is available on the daily view up to one year. Volatility and Sharpe use at least 20 changes, 252 trading days or 12 months a year and a 0% risk-free rate. We omit risk estimates when there are too few observations or large gaps. Drawdown uses the displayed daily or monthly observations.</p>
  <h3>Sector returns</h3><p>US sector ETF proxies use December-to-December prices converted to pounds using the same December’s USD/GBP rate. Annualised and cumulative results require every year in the window. Figures use adjusted closes, with no extra distributions added. A dash means the ETF or exchange rate lacks sufficient history.</p>`);
}
async function render(force=false){
  request?.abort();request=new AbortController();
  const {signal}=request;
  observer.disconnect();snapshot=null;
  const hash=location.hash.slice(1);
  view=Object.hasOwn(tabs,hash)?hash:'mine';
  if(bench.includes('founder'))period=Math.min(period,12);
  normaliseBench();renderHead();
  content.setAttribute('aria-busy','false');
  if(loading&&['mine','backtest','compare'].includes(view)){
    content.innerHTML='<div class="panel empty waiting" role="status">Loading your portfolios…</div>';return;
  }
  if(view==='mine'&&adding){proposalView(signal);return}
  if(view==='mine'&&receipt){receiptView();return}
  if(view==='explore'){content.innerHTML=explore();return}
  if(view==='sanchit'){content.innerHTML=founder();return}
  const source=message=>{if($('#source'))$('#source').innerHTML=icon('data',15)+message};
  if(view==='backtest'&&typeof PortfolioAnalyticsUI!=='undefined'){
    PortfolioAnalyticsUI.mount(content,{active,shelf,sample,setSource:source},signal,force);
    return;
  }
  content.setAttribute('aria-busy','true');
  content.innerHTML='<div class="panel empty waiting" role="status">Loading matching prices…</div>';
  let displayed=false;
  try{
    if(view==='sectors'){
      const annual=PortfolioSeries.saved(Object.keys(sectors),'annual');
      if(annual&&!force){
        snapshot={...heatmap(annual,span),missing:[]};
        content.innerHTML=quilt(snapshot,[]);
        displayed=true;
        if(snapshot.years.at(-1)===new Date().getUTCFullYear()-1)return;
        source('Updating history…');
      }
      const {data,missing}=await prices(Object.keys(sectors),signal,true,force);
      if(signal.aborted)return;
      if(displayed&&missing.length)throw Error();
      snapshot={...heatmap(data,span),missing};
      source('Market history');
      content.innerHTML=quilt(snapshot,missing);
    }else{
      const portfolios=[active(),...bench.map(pick)];
      const long=period>12;
      const tickers=portfolios.flatMap(p=>Object.keys(p.w));
      function draw(data){
        const days=align(data,period);
        if(days.some((d,i)=>i&&Date.parse(d)-Date.parse(days[i-1])>(long?31:10)*86400000))
          throw Error('There are gaps in the shared history. Change the period or comparison.');
        if(displayed&&days.at(-1)<snapshot.days.at(-1))throw Error();
        const list=portfolios.map(p=>series(p,data,days,long?12:252));
        snapshot={list,days};
        content.innerHTML=view==='mine'?`<div class="overview">${chart(list,days)}${allocation(list[0])}</div>${holdings(list[0])}`:
          `<div class="compareRow">${btn('switch',esc(active().name)+icon('down'),'outline')}${bench.map((k,j)=>btn('remove:'+k,dot(palette[j+1])+esc(pick(k).name)+icon('x',15),'chip',`aria-label="Remove ${esc(pick(k).name)}"`)).join('')}</div>${chart(list,days)}${metrics(list)}`;
        observer.disconnect();observer.observe($('#plot'));plot();
      }
      const saved=!force&&PortfolioSeries.saved(tickers,long?'monthly':'daily');
      if(saved){
        draw(saved);
        displayed=true;
        source('Updating prices…');
        content.setAttribute('aria-busy','false');
      }
      const {data}=await prices(tickers,signal,false,force,long);
      if(signal.aborted)return;
      draw(data);
      source('Market history');
    }
  }catch(err){
    if(signal.aborted)return;
    if(displayed){source('Saved history');return}
    content.innerHTML=`<section class="panel empty"><h2>History unavailable</h2><p role="alert">${esc(err.message)}</p><div class="actions">${btn('retry','Retry','primary')}${view!=='sectors'?btn('bench','Change comparison','outline'):''}${view!=='sectors'&&period>12?btn('period:1Y','Try one year','outline'):''}</div></section>`;
  }finally{if(!signal.aborted)content.setAttribute('aria-busy','false')}
}
function comparisons(){
  const groups=[
    ['Market benchmarks',['SPY','QQQ','ISF.L','VWRP.L','founder']],
    ['Saved portfolios',shelf.list.flatMap((_,i)=>i===shelf.index?[]:['p:'+i])],
    ['Curated portfolios',models.map((_,i)=>'m:'+i)],
    ['US sectors',Object.keys(sectors)]
  ];
  show('Compare with '+esc(active().name),`<p>Choose up to four. All lines use the same dates and starting amount.</p>
    <form id="choose">${groups.map(([title,keys])=>!keys.length?'':`<h3>${title}</h3>${keys.map(k=>`<label class="line choice"><input type="checkbox" name="bench" value="${k}" ${bench.includes(k)?'checked':''}> ${esc(pick(k).name)} <small>${assets[k]&&k!=='founder'?k:''}</small></label>`).join('')}`).join('')}
    <div class="sticky"><div role="alert" id="err"></div><button class="primary">Apply comparison</button></div></form>`);
}
function switcher(){
  let copies=[];
  if(owner)try{copies=local('browser').list}catch{}
  show('My portfolios',`<p>${status()}</p>
    ${shelf.list.length?shelf.list.map((p,i)=>`<div class="line row">${btn('pick:'+i,esc(p.name)+(i===shelf.index?' ✓':''),'bare')}<span>${money(p.amount,Number.isInteger(p.amount)?0:2)}</span></div>`).join(''):'<p>Growth portfolio is an example. Create your own or customise a ready-made mix.</p>'}
    <div class="actions end">${btn('go:explore','Explore','outline')}${btn('new','New portfolio','primary')}</div>
    ${shelf.list.length?btn('delete','Remove selected portfolio','link danger'):''}${copies.length?'<p>Copy a guest portfolio from this browser</p>'+copies.map((p,i)=>btn('guest:'+i,esc(p.name),'link')).join(''):''}${owner?btn('home','Copy from Home','link'):''}`);
}
async function copyFounder(){
  const ctrl=new AbortController();
  show('Copy allocation','<p>Checking Sanchit’s published allocation…</p>');
  modal.addEventListener('close',()=>ctrl.abort(),{once:true});
  try{
    const response=await fetch('https://sethistock-api.onrender.com/api/portfolio/fundamental',{signal:AbortSignal.any([ctrl.signal,AbortSignal.timeout(60000)])});
    if(!response.ok)throw Error();
    const {snapshot:s}=await response.json();
    if(!s||s.base_currency!=='GBP'||!Array.isArray(s.holdings)||!Number.isFinite(s.cash)||s.cash<0||
      !Number.isFinite(s.portfolio_value)||s.portfolio_value<=0||!Number.isFinite(s.cash_weight_pct)||s.cash_weight_pct<0)throw Error();
    const date=window.SethiWayDateUtils.parseIsoDay(s.pricing_timestamp);
    if(!date||window.SethiWayDateUtils.classifySnapshotTimestamp(s.pricing_timestamp).state!=='fresh')throw Error();
    const w={};
    for(const {symbol,weight_pct:v,market_value:mv,currency:ccy} of s.holdings){
      if(!permitted(symbol)||symbol==='CASH'||currency(symbol)!==ccy||!Number.isFinite(v)||v<0||
        !Number.isFinite(mv)||mv<=0||Math.abs(v-100*mv/s.portfolio_value)>.011)throw Error();
      w[symbol]=(w[symbol]||0)+mv;
    }
    const total=sum(Object.values(w))+s.cash;
    if(Math.abs(total-s.portfolio_value)>.01*(1+s.holdings.length)||Math.abs(100*s.cash/total-s.cash_weight_pct)>.011)throw Error();
    for(const k in w)w[k]*=100/total;
    if(!ctrl.signal.aborted&&modal.open)editor({name:'Fundamental copy',amount:active().amount,w},false,'Journal checked on '+day(date)+' · Weights use published market values and cash. Only the allocation is copied.');
  }catch{
    if(!ctrl.signal.aborted&&modal.open)show('Copy unavailable',`<p>A recent, complete allocation for supported tickers is required. No partial portfolio has been created.</p><a class="outline" href="${journal('holdings')}">View holdings</a>`);
  }
}
async function importHome(){
  if(!owner||!members){toast('Sign in on Home to copy a paper portfolio.');return}
  const id=owner;
  show('Copy from Home','<p>Reading your saved paper portfolios…</p>');
  try{
    const state=(await members.openWorkspaceStorage(id)).get('paper_portfolios');
    if(owner!==id||!modal.open||$('#modalTitle').textContent!=='Copy from Home')return;
    home=state?.portfolios||[];
    if(!home.length)throw Error();
    show('Copy from Home',`<p>Choose a portfolio. We’ll convert its share quantities to GBP amounts at the latest common close. Check before saving a copy. Home stays unchanged.</p>${home.map((p,i)=>btn('import:'+i,esc(p.name)+icon('next'),'line bare row')).join('')}`);
  }catch{if(owner===id&&modal.open&&$('#modalTitle').textContent==='Copy from Home')show('Copy from Home','<p>No saved paper portfolios could be loaded. Check Home and retry.</p>')}
}
async function importPaper(p){
  const id=owner,tickers=Object.keys(p.positions||{});
  const ctrl=new AbortController();
  show('Valuing positions','<p>Checking the latest common closing prices…</p>');
  modal.addEventListener('close',()=>ctrl.abort(),{once:true});
  try{
    if(!p.positions||!tickers.every(t=>t!=='CASH'&&permitted(t))||!Number.isFinite(p.cash)||p.cash<0||!Object.values(p.positions).every(v=>Number.isFinite(v)&&v>0))throw Error('Check the original portfolio positions.');
    let values={},date;
    if(tickers.length){
      const {data}=await prices(tickers,ctrl.signal);
      date=align(data,12).at(-1);
      if(window.SethiWayDateUtils.isStaleDay(date))throw Error('The latest common date is stale. Try again later.');
      for(const t of tickers)values[t]=p.positions[t]*data[t].get(date)*(pair(t)?data[pair(t)].get(date):1);
    }
    if(owner!==id||ctrl.signal.aborted||!modal.open)return;
    const amount=sum(Object.values(values))+p.cash;
    if(amount<1||amount>1e8)throw Error('The value must be between £1 and £100 million.');
    const w=Object.fromEntries(Object.entries(values).map(([t,v])=>[t,v/amount*100]));
    editor({name:p.name,amount,w},false,date?'Home copy · Valued on '+day(date):'Home cash copy');
  }catch(e){if(owner===id&&modal.open&&!ctrl.signal.aborted)show('Unable to copy',`<p>${esc(e.message)}</p>${btn('home','Retry','primary')}`)}
}
function editor(p,edit=false,fromHome=''){
  draft={edit,fromHome,amount:p?.amount??10000,name:p?.name||'',rows:Object.entries(p?.w||{}).filter(([t])=>t!=='CASH').map(([t,v])=>({t,v}))};
  editorUnit=p?'%':'£';
  show(edit?'Edit holdings':p===sample?'Customise the example':'New portfolio',`<form id="editor" novalidate>
    ${fromHome?'<p>'+esc(fromHome)+'</p>':''}
    <div class="fields"><label>Portfolio name<input id="pname" autofocus maxlength="40" value="${esc(draft.name)}" placeholder="My portfolio"></label>
    <label>Starting amount (£)<input type="number" id="capital" min="1" max="100000000" step="0.01" value="${draft.amount.toFixed(2)}"></label></div>
    <div class="row"><h3>Starting allocation</h3><div id="units"></div></div>
    <div id="positions"></div>
    <label class="search">${icon('search')}<input type="search" id="lookup" aria-label="Search investments" placeholder="Find a company, ticker or fund" autocomplete="off"></label>
    <div id="results"></div>
    <div class="row flex">${btn('equal','Split equally','link')}${!p?btn('go:explore','Start from a template '+icon('next',15),'link'):''}</div>
    <div class="sticky"><div class="row"><b>Cash remaining</b><b id="rest"></b></div><div class="track"><i></i></div>
    <p>Unallocated money stays in GBP cash. ${status()}</p>
    <div id="err" role="alert"></div><div class="actions">${btn('close','Cancel','outline')}<button class="primary">${edit?'Save changes':'Save portfolio'}</button></div></div></form>`);
  editorRows();suggest();
  $('#pname').focus();
}
function editorRows(){
  $('#units').innerHTML=group(['£','%'],editorUnit,'editorUnit');
  $('#positions').innerHTML=draft.rows.map(({t,v},i)=>`<div class="position">${badge(t)}<span><b>${t}</b><small>${assets[t][0]}</small></span><label class="${editorUnit==='%'?'percent':''}"><span>${editorUnit}</span><input class="amount" type="number" min="0" step="any" data-i="${i}" value="${v===''?'':+v.toFixed(8)}" aria-label="${t} allocation in ${editorUnit}"></label>${btn('drop:'+i,icon('x'),'bare',`aria-label="Remove ${t}"`)}</div>`).join('');
  remaining();
}
function suggest(){
  const q=$('#lookup').value.trim().toLowerCase();
  const candidates=Object.keys(assets).filter(t=>permitted(t)&&t!=='CASH'&&!draft.rows.some(r=>r.t===t)&&(t+' '+assets[t][0]).toLowerCase().includes(q));
  $('#results').innerHTML=q?(candidates.slice(0,10).map(t=>btn('add:'+t,t+' · '+assets[t][0]+icon('plus'),'bare line row')).join('')||'<p>No matching investment available.</p>'):
    candidates.slice(0,5).map(t=>btn('add:'+t,icon('plus',14)+t,'chip')).join('');
}
function capital(){return $('#capital').valueAsNumber}
function limit(){return editorUnit==='£'?capital():100}
function remaining(){
  const total=sum(draft.rows.map(r=>Number(r.v))),cap=capital(),left=limit()-total;
  const cash=editorUnit==='£'?left:cap*left/100;
  const bad=left< -1e-8||!Number.isFinite(cash)||cap<1||cap>1e8;
  $('#rest').textContent=Number.isFinite(cash)&&cap>0?money(Math.abs(cash)<1e-7?0:cash)+' · '+(Math.abs(cash/cap)<1e-9?'0.0':(cash/cap*100).toFixed(1))+'%':'—';
  $('#rest').className=bad?'down':'';
  $('.track i').style.width=Math.max(0,Math.min(100,total/limit()*100))+'%';
  $('#err').textContent=left< -1e-8?'The allocation exceeds the starting amount.':'';
  return left;
}
async function save(){
  const left=remaining(),name=$('#pname').value.trim(),amount=capital();
  function error(msg){$('#err').textContent=msg}
  if(!name)return error('Enter a portfolio name.');
  if(!$('#capital').checkValidity()||!Number.isFinite(amount))return error('Enter £1 to £100 million with up to two decimal places.');
  if(shelf.list.some((p,i)=>p.name.toLowerCase()===name.toLowerCase()&&(!draft.edit||i!==shelf.index)))return error('Choose a different name for this portfolio.');
  if(draft.rows.some(r=>!Number.isFinite(r.v)||r.v<=0))return error('Enter a positive allocation or remove that holding.');
  if(left< -1e-8)return;
  const w=Object.fromEntries(draft.rows.map(({t,v})=>[t,100*v/limit()]));
  if(left>1e-8)w.CASH=100*left/limit();
  const p={name,amount,w};
  if(!valid(p))return error('Check your weights and amount.');
  const next=structuredClone(shelf);
  if(!draft.edit)next.index=next.list.length;
  next.list[next.index]=p;
  if(!await commit(next)){if(!owner)error('This portfolio changed in another tab. Reload to continue.');return;}
  bench=['SPY'];holdTab='Holdings';
  
  go('mine');toast(owner?'Portfolio saved to your account.':storageOK?'Portfolio saved in this browser.':'Temporary portfolio only. Browser storage unavailable.');
}
document.addEventListener('input',e=>{
  if(e.target.id==='whatif'){
    const s=snapshot.list[0],t=e.target.dataset.ticker,w=e.target.valueAsNumber,p=s.parts.find(r=>r.t===t);
    const impact=(w-p.w)/p.w*p.gain;
    $('#newWeight').textContent=w.toFixed(2)+'%';
    $('#effect').textContent=money(s.end+impact)+' · '+change(impact)+' vs original';
  }
  if(e.target.id==='lookup')suggest();
  if(e.target.id==='capital'||e.target.matches('.amount')){
    if(e.target.matches('.amount'))draft.rows[+e.target.dataset.i].v=e.target.value===''?'':e.target.valueAsNumber;
    remaining();
  }
});
document.addEventListener('submit',e=>{
  e.preventDefault();
  if(e.target.id==='editor')save();
  if(e.target.id==='choose'){
    const selected=new FormData(e.target).getAll('bench');
    if(!selected.length||selected.length>4){$('#err').textContent='Choose one to four comparisons.';return}
    bench=selected;
    go('compare');
  }
});
document.addEventListener('keydown',e=>{
  if(e.target.id==='lookup'&&e.key==='Enter'){e.preventDefault();$('#results button')?.click()}
});
function focusCmd(cmd){
  const el=Array.from(document.querySelectorAll('[data-do]')).find(b=>b.dataset.do===cmd);
  el?.focus({preventScroll:true});
}
document.addEventListener('change',e=>{
  if(e.target.id==='group'){by=e.target.value;$('.allocation').outerHTML=allocation(snapshot.list[0]);$('#group').focus({preventScroll:true})}
});
document.addEventListener('click',async e=>{
  const cmd=e.target.closest('[data-do]')?.dataset.do;
  if(!cmd||saving)return;
  if((loading||owner&&!workspace)&&!['close','method','retry'].includes(cmd)){toast(status());return}
  const [action,key,idx]=cmd.split(':'),value=cmd.slice(action.length+1);
  switch(action){
    case 'macro':return openAnalysis(true);
    case 'quant':return openAnalysis();
    case 'dismiss':receipt=false;return render();
    case 'go':return go(key);
    case 'close':return modal.close();
    case 'switch':return switcher();
    case 'founderCopy':return copyFounder();
    case 'guest':if(owner)try{return editor(local('browser').list[+key],false)}catch{toast('Guest portfolio unavailable.')}return;
    case 'home':return importHome();
    case 'import':return importPaper(home[+key]);
    case 'method':return method();
    case 'new':return editor();
    case 'addholding':editor(active(),!!shelf.list.length);$('#lookup').focus();return;
    case 'edit':return editor(active(),!!shelf.list.length);
    case 'variant':{
      const {name,amount,w}=active(),t=$('#whatif').dataset.ticker,v=$('#whatif').valueAsNumber;
      const weights={...w,[t]:v};
      delete weights.CASH;
      if(v===0)delete weights[t];
      return editor({name:name.slice(0,28)+' alternative',amount,w:weights});
    }
    case 'copy':return editor(model(+key));
    case 'model':return modelDetail(+key);
    case 'detail':return detail(key);
    case 'bench':return comparisons();
    case 'against':
      bench=[value];return go('compare');
    case 'remove':
      if(bench.length===1)return comparisons();
      bench=bench.filter(k=>k!==value);break;
    case 'pick':shelf.index=+key;modal.close();break;
    case 'delete':
      return show('Remove '+esc(active().name)+'?',`<p>This deletes ${owner?'this portfolio from your account':'the local copy from this browser'}. It leaves Home unchanged.</p><div class="actions end">${btn('switch','Cancel','outline')}${btn('confirm','Remove portfolio','outline danger')}</div>`);
    case 'confirm':
      if(!await commit({index:0,list:shelf.list.filter((_,i)=>i!==shelf.index)}))return;
      bench=['SPY'];modal.close();break;
    case 'drop':draft.rows.splice(+key,1);editorRows();suggest();$('#lookup').focus();return;
    case 'add':
      draft.rows.push({t:key,v:''});$('#lookup').value='';editorRows();suggest();
      $('#positions .position:last-child input').focus();return;
    case 'equal':
      if(!draft.rows.length){$('#err').textContent='Add a holding first.';return}
      if(capital()>=1)draft.rows.forEach(r=>r.v=limit()/draft.rows.length);
      editorRows();return;
    case 'editorUnit':
      if(key===editorUnit)return;
      if(!(capital()>=1)){ $('#err').textContent='Enter the starting amount first.';return}
      draft.rows.forEach(r=>{if(r.v!=='')r.v*=key==='£'?capital()/100:100/capital()});
      editorUnit=key;editorRows();focusCmd(cmd);return;
    case 'sort':
    case 'tab':
      if(action==='sort'){dir=sortKey===key?-dir:key==='t'?1:-1;sortKey=key}
      else{holdTab=key;sortKey=key==='Holdings'?'end':'gain';dir=-1}
      $('.holdings').outerHTML=holdings(snapshot.list[0]);focusCmd(cmd);return;
    case 'period':period=parseInt(key)*(key.endsWith('Y')?12:1);break;
    case 'unit':unit=key;break;
    case 'retry':return render(true);
    case 'filter':filter=key;break;
    case 'span':span=parseInt(key);sortYear=-1;break;
    case 'cell':return sectorDetail(key,+idx);
    case 'sector':return sectorDetail(key);
    case 'rank':{
      sortYear=+key;
      const left=$('.scroll').scrollLeft;
      content.innerHTML=quilt(snapshot,snapshot.missing);$('.scroll').scrollLeft=left;focusCmd(cmd);return;
    }
    default:return;
  }
  render().then(()=>focusCmd(cmd));
});
let wantsHome=new URLSearchParams(location.search).get('from')==='home';
function session(){
  const id=members?.session?.user?.id||'';
  if(id!==owner){
    if(modal.open)modal.close();
    modal.replaceChildren();receipt=false;owner=id;home=[];draft=null;bench=['SPY'];
    if(typeof PortfolioAnalyticsUI!=='undefined')PortfolioAnalyticsUI.resetState();
    restore();
  }
  if(adding&&!id&&!members?.hasStoredSession?.()&&content.querySelector('.waiting-session'))render();
  if(wantsHome&&id&&!loading&&workspace){wantsHome=false;importHome()}
  else if(wantsHome&&!id&&!members?.hasStoredSession?.()){wantsHome=false;toast('Sign in on Home to copy a paper portfolio.')}
}
addEventListener('sethiway:member-change',session);
addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
document.addEventListener('click',e=>{
  if(!(adding||receipt)||!e.target.closest('a[href="#mine"]')||e.ctrlKey||e.metaKey||e.shiftKey)return;
  e.preventDefault();receipt=false;finishReview();scrollTo(0,0);
});
addEventListener('hashchange',()=>{
  receipt=false;
  if(adding){adding=null;history.replaceState(null,'','sethiportfolio.html'+location.hash)}
  if(modal.open)modal.close();
  render();window.scrollTo(0,0);
  $('#tabs [aria-current]')?.scrollIntoView({block:'nearest',inline:'nearest'});
});
restore();session();
})();
