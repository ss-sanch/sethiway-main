'use strict';
/* This screen only proposes changes. The portfolio workspace owns persistence. */
function reviewAllocation(root,{ticker,list,index,sample,owner,signal,save,cancel}){
  const P=PortfolioSeries,M=ConnectModel;
  const {esc,gbp,pct,num,tone,plus,sector,glyph,options,load,graph,compareGrid,graphBox,dateRange}=ConnectUI;
  const $=s=>root.querySelector(s);
  if(!M.stock(ticker)){
    root.innerHTML='<section class="panel empty"><h2>Holding unavailable</h2><p>This symbol is outside SethiPortfolio’s supported list. No changes were made.</p><button class="outline">My portfolio</button></section>';
    $('button').onclick=cancel;return;
  }
  const isExample=!list.length;
  const books=isExample?[sample]:list;
  const choices=books.map((p,i)=>[i,p.name+(isExample?' · Example':'')]);
  choices.push([-1,'＋ New portfolio']);
  root.innerHTML=`<div class="cx cx-order">
    <section class="cx-card cx-controls">
      <div class="cx-flex"><div class="cx-badge">${esc(ticker.slice(0,2))}</div>
        <div><h2>${esc(P.assets[ticker][0])}</h2><span>${esc(ticker)} · ${esc(sector(ticker))} · ${P.assets[ticker][2]||'USD'}</span></div>
      </div>
      <label>Virtual portfolio<select id="cx-book">${options(choices,index)}</select></label>
      <div id="cx-new" hidden><label>Portfolio name<input id="cx-name" maxlength="40" placeholder="My portfolio"></label>
        <label>Starting capital (£)<input id="cx-capital" type="number" min="1" max="100000000" step=".01" value="10000"></label></div>
      <div id="cx-total" class="cx-between"></div>
      <label>Fund from<select id="cx-from"></select></label>
      <div class="cx-between cx-label"><label for="cx-value">Amount to add</label><div class="cx-toggle" id="cx-units"><button data-unit="£">£</button><button data-unit="%">%</button></div></div>
      <div class="cx-input"><b id="cx-unit">£</b><input id="cx-value" type="number" min="0" step="any" inputmode="decimal"><button id="cx-max">Max</button></div>
      <input type="range" id="cx-slider" aria-label="Amount to add as a share of available funds" min="0" max="1000" step="1">
      <div class="cx-between"><span id="cx-equiv"></span><span id="cx-limit"></span></div>
      <div id="cx-error" role="alert"></div><p id="cx-funding"></p>
      <div class="cx-submit"><button id="cx-save" class="cx-primary"></button>
        <button id="cx-cancel" class="cx-link">Cancel</button></div>
      <small>${owner?'Saves to your account':'Saves in this browser'} · Virtual holdings only</small>
    </section>
    <div class="cx-right">
      <section class="cx-card cx-performance">
        <div class="cx-between"><h2>Historical performance</h2>
        <div id="cx-period" class="cx-toggle">${[1,3,6,12].map(n=>`<button data-month="${n}">${n===12?'1Y':n+'M'}</button>`).join('')}</div></div>
        <div id="cx-chart"></div>
        <div class="cx-between cx-note"><span id="cx-dates"></span><span id="cx-fresh" role="status"></span></div>
      </section>
      <section class="cx-card"><div class="cx-between"><h2>Allocation changes</h2><span>Starting weights</span></div>
        <div id="cx-exposure"></div>
        <details><summary>All holdings and assumptions</summary><div id="cx-weights"></div>
        <p>Weights apply to the starting value. Both mixes use the same closing dates and FX rates, with no rebalancing, interest on cash, taxes or trading costs. Funds are grouped by category, without looking through to constituents. Effective holdings uses the inverse sum of squared invested weights, excluding cash. A more even mix gives a higher number.</p></details>
      </section>
    </div>
  </div>`;
  let book,proposal,history,fetcher,unit='£',months=12,limit=0,loading=false;
  const chosen=()=>Number($('#cx-book').value);
  const create=()=>chosen()===-1;
  const source=()=>$('#cx-from').value;
  const val=()=>$('#cx-value').valueAsNumber;
  const add=()=>unit==='£'?100*val()/book.amount:val();
  const display=v=>unit==='£'?Math.floor((v*book.amount/100+1e-9)*100)/100:Number(v.toFixed(9));
  const message=msg=>{$('#cx-error').textContent=msg};
  const chart=$('#cx-chart');
  let plot;
  const redraw=()=>{if(plot&&$('.cx-plot'))graph($('.cx-plot'),plot,['Before','After'])};
  const resize=new ResizeObserver(redraw);
  resize.observe(chart);
  signal.addEventListener('abort',()=>{fetcher?.abort();resize.disconnect()},{once:true});
  function draw(){
    plot=null;
    for(const b of root.querySelectorAll('[data-month]'))b.setAttribute('aria-pressed',Number(b.dataset.month)===months);
    $('#cx-dates').textContent='';
    function blank(msg,busy=false){chart.innerHTML='<div class="cx-blank" role="status" aria-busy="'+busy+'">'+esc(msg)+'</div>'}
    if(!proposal)return blank('Enter a valid allocation to compare both mixes.');
    if(!history)return blank(loading?'Matching closing prices…':'No comparison available for these holdings.',loading);
    try{plot=M.compare([book,proposal],history,months)}catch(e){return blank(e.message)}
    const [a,b]=plot.lines,delta=(Math.round(b.end*100)-Math.round(a.end*100))/100;
    chart.innerHTML=`<div class="cx-totals">${[a,b].map((s,i)=>`<div><span class="cx-key ${i?'cx-after':''}">${i?'After':'Before'}</span>
       <strong>${gbp(s.end)}</strong> <b class="${tone(s.r)}">${plus(s.r)}${pct(s.r*100)}</b></div>`).join('')}
       <div><span>Difference</span><strong class="${tone(delta)}">${plus(delta)}${gbp(delta)}</strong></div></div>${graphBox()}`;
    $('#cx-dates').textContent=dateRange(plot.days,months);
    redraw();
  }
  function exposure(){
    const old=M.mix(book),next=M.mix(proposal),id=P.assets[ticker][1];
    const before=book.w[ticker]||0,after=proposal.w[ticker];
    $('#cx-exposure').innerHTML=compareGrid([
      [ticker+' weight',pct(before),pct(after)],
      [sector(ticker),pct(old.groups[id]||0),pct(next.groups[id]||0)],
      ['Effective holdings',num(old.effective),num(next.effective)]
    ])+[`Before`,`After`].map((label,i)=>{
      const p=i?proposal:book;
      const w=p.w[ticker]||0,c=p.w.CASH||0;
      return `<div class="cx-band"><span>${label}</span><div aria-label="${label} · ${ticker} ${pct(w)}, other investments ${pct(100-w-c)}, cash ${pct(c)}"><i style="width:${w}%"></i><i style="width:${Math.max(0,100-w-c)}%"></i><i style="width:${c}%"></i></div></div>`;
    }).join('')+`<div class="cx-scale"><span>${ticker}</span><span>Other investments</span><span>Cash</span></div>`;
    $('#cx-weights').innerHTML='<table><thead><tr><th>Holding</th><th>Before</th><th>After</th><th>Change</th></tr></thead><tbody>'+
      [...new Set([ticker,...Object.keys(book.w)])].map(k=>{
        const a=book.w[k]||0,b=proposal.w[k]||0,change=(b-a)*book.amount/100;
        return `<tr><th>${esc(k)}</th><td>${pct(a)}</td><td>${pct(b)}</td><td>${plus(change)}${gbp(change)}</td></tr>`;
      }).join('')+'</tbody></table>';
  }
  function update(){
    proposal=null;message('');
    $('#cx-exposure').replaceChildren();$('#cx-weights').replaceChildren();
    const held=book.w[ticker]||0;
    $('#cx-total').innerHTML='<span>Starting value</span><b>'+gbp(book.amount)+'</b>';
    $('#cx-limit').textContent=gbp(limit*book.amount/100)+' available';
    $('#cx-unit').textContent=unit;
    for(const b of root.querySelectorAll('[data-unit]'))b.setAttribute('aria-pressed',b.dataset.unit===unit);
    const v=add();
    $('#cx-slider').value=Number.isFinite(v)&&limit?v*1000/limit:0;
    $('#cx-equiv').textContent=Number.isFinite(v)?(unit==='£'?pct(v)+' of portfolio':gbp(book.amount*v/100)):'';
    $('#cx-funding').textContent='';
    try{
      if(create()&&!$('#cx-capital').checkValidity()||!P.valid(book))throw Error('Choose a starting value from £1 to £100 million.');
      if(!limit)throw Error('This portfolio is already fully allocated to '+ticker+'.');
      if(unit==='£'&&Math.abs(val()*100-Math.round(val()*100))>1e-6)throw Error('Use no more than two decimal places.');
      if(!(v>0)||v>limit+1e-9||v*book.amount/100<.009999)throw Error('Enter at least £0.01 and stay within the available balance.');
      proposal=M.fund(book,ticker,source(),v);
      $('#cx-funding').textContent=(held?'Increase ':'Add ')+ticker+' '+(held?'from '+pct(held)+' to ':'at ')+pct(proposal.w[ticker])+'. '+(source()==='spread'?'Other investments reduce proportionally.':(source()==='CASH'?'Cash':source())+' falls to '+pct(proposal.w[source()]||0)+'.');
      exposure();
    }catch(e){message(e.message)}
    $('#cx-save').disabled=!proposal;
    $('#cx-save').textContent=create()?'Create portfolio':isExample?'Save as my portfolio':'Save changes';
    draw();
  }
  function chooseSource(){
    limit=M.sources(book,ticker).find(([t])=>t===source())?.[1]||0;
    $('#cx-value').value=display(Math.min(limit,create()?20:5));
    update();
  }
  function select(){
    fetcher?.abort();fetcher=new AbortController();
    const stop=fetcher.signal;
    $('#cx-new').hidden=!create();
    book=create()?{name:'New portfolio',amount:$('#cx-capital').valueAsNumber,w:{CASH:100}}:books[chosen()];
    $('#cx-from').innerHTML=options(M.sources(book,ticker).map(([k,v])=>[k,(k==='CASH'?'Cash':k==='spread'?'Other holdings proportionally':k)+' · '+pct(v)]));
    history=null;loading=true;$('#cx-fresh').textContent='';
    chooseSource();
    load([...Object.keys(book.w),ticker],stop,(d,saved)=>{
      history=d;loading=false;
      $('#cx-fresh').textContent=saved?'Saved prices · updating':'Closing prices · GBP';
      draw();
    },note=>{loading=false;$('#cx-fresh').textContent=note;if(!history)draw()});
  }
  $('#cx-capital').oninput=()=>{
    const initial=val()===display(20);
    book.amount=$('#cx-capital').valueAsNumber;
    if(initial&&Number.isFinite(book.amount))$('#cx-value').value=display(20);
    update();
  };
  $('#cx-book').onchange=select;$('#cx-from').onchange=chooseSource;
  $('#cx-value').oninput=update;
  $('#cx-slider').oninput=e=>{$('#cx-value').value=display(limit*Number(e.target.value)/1000);update()};
  $('#cx-max').onclick=()=>{$('#cx-value').value=display(limit);update()};
  $('#cx-units').onclick=e=>{
    if(!e.target.dataset.unit||e.target.dataset.unit===unit)return;
    const v=add();unit=e.target.dataset.unit;$('#cx-value').value=display(v);update();
  };
  $('#cx-period').onclick=e=>{if(e.target.dataset.month){months=Number(e.target.dataset.month);draw()}};
  $('#cx-cancel').onclick=cancel;
  $('#cx-save').onclick=async()=>{
    if(!proposal)return;
    const name=create()?$('#cx-name').value.trim():proposal.name;
    if(!name||create()&&list.some(p=>p.name.toLowerCase()===name.toLowerCase())){
      message('Choose a unique portfolio name.');$('#cx-name').focus();return;
    }
    const panel=$('.cx-controls');panel.inert=true;
    $('#cx-save').textContent='Saving…';
    try{await save({...proposal,name},create()||isExample?list.length:chosen())}
    catch(e){if(!signal.aborted){panel.inert=false;update();message(e.message)}}
  };
  select();
}
