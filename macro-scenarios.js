/* Read-only. No guest fallback while the identity or workspace is unresolved. */
(() => {
  'use strict';
  const S=MacroModel, V=MacroView, M=ConnectModel, P=PortfolioSeries;
  const {esc,glyph}=ConnectUI;
  const {icon}=V;
  const member=window.SethiWayMembers, owner=()=>member?.session?.user?.id||'';
  const $=sel=>document.querySelector(sel);
  const main=$('#ms-body'), choose=$('#ms-choose');
  const guestKey='sw-virtual-85:browser';
  const params=new URLSearchParams(location.search);
  let generation=0,current;
  function show(message,action='') {
    stopRisk();
    choose.replaceChildren();
    main.setAttribute('aria-busy','false');
    main.innerHTML=`<section class="ms-card ms-empty"><p role="status">${esc(message)}</p>${action}</section>`;
  }
  function field(type,key,name,value) {
    const id='ms-'+type+'-'+key.replaceAll(' ','-');
    return `<div class="ms-field" data-type="${type}" data-code="${esc(key)}">
      <label for="${id}">${esc(name)}</label>
      <span class="ms-input"><input type="number" id="${id}" min="-50" max="50" step="0.1" value="${value}" required aria-label="${esc(name)} change in percent"><span>%</span></span>
      <input type="range" aria-label="Adjust ${esc(name)} change in percent" min="-50" max="50" step="0.1" value="${value}">
    </div>`;
  }
  function drawControls(s) {
    const fx=Object.entries(s.fx),prices=Object.entries(s.prices);
    $('#ms-fields').innerHTML=`<div class="ms-subhead">Pound exchange rates</div>
      ${fx.map(([c,v])=>field('fx',c,'GBP/'+c,v)).join('')}
      <p>${fx.length?'Positive means £1 buys more foreign currency.':'No foreign-currency holdings.'}</p>
      <div class="ms-subhead">Local price changes</div>
      ${prices.map(([k,v])=>field('prices',k,S.label(k),v)).join('')||'<p>Only cash is held. Its GBP value stays fixed.</p>'}
      <p>${s.id==='rates'?'Illustrative price moves chosen for this example. No rate sensitivity is estimated.':'Each change applies to the whole category before currency conversion.'}</p>`;
  }
  function tint(range) {
    const v=range.valueAsNumber;
    range.style.setProperty('--from',Math.min(50,50+v)+'%');
    range.style.setProperty('--to',Math.max(50,50+v)+'%');
    range.setAttribute('aria-valuetext',v+'%');
  }
  const samples=P.models.map(([name,,,w])=>({name,amount:10000,w}));
  let risk,selected='crisis';
  const past=id=>Object.hasOwn(S.events,id);
  const available=id=>{try{S.historical(id);return true}catch{return false}};
  function stopRisk(){
    risk?.abort();
    risk=null;
  }
  function inlineRisk(book,result){
    stopRisk();
    const panel=$('#ms-analysis');
    panel.hidden=false;

    risk=new AbortController();
    const {signal}=risk;
    const after={name:book.name,amount:book.amount,
      w:Object.fromEntries(result.rows.map(r=>[r.ticker,100*r.end/result.end]))};
    const top=result.rows.find(r=>r.ticker!=='CASH');
    panel.innerHTML=`<div class="ms-between"><h3>SethiQuant analysis</h3>
      <button type="button" id="ms-close">Close ×</button></div>
      <p class="ms-explain">${top?`${esc(top.ticker)} changes the portfolio by ${V.signed(top.delta)}. Its weight moves from ${ConnectUI.num(top.weight)}% to ${ConnectUI.num(after.w[top.ticker])}%.`:'All cash stays fixed in GBP.'}</p>
      <div id="ms-risk" class="cx" role="status">${top?'Matching closing prices…':'No market exposure to analyse.'}</div>`;

    if(!top)return;
    let plot;
    const box=$('#ms-risk');
    const draw=()=>{if(plot&&box.querySelector('.cx-plot'))ConnectUI.graph(box.querySelector('.cx-plot'),plot,['Starting','After scenario'])};
    const resize=new ResizeObserver(draw);resize.observe(box);
    signal.addEventListener('abort',()=>resize.disconnect(),{once:true});
    ConnectUI.load(Object.keys(book.w),signal,(data,saved)=>{
      const matched=M.compare([book,after],data);
      if(signal.aborted)return;
      plot=matched;
      const metric=(title,key)=>`<div><span>${title}</span>${plot.lines.map(l=>`<b>${l[key]==null?'—':ConnectUI.pct(l[key]*100)}</b>`).join('')}</div>`;
      box.innerHTML=`<div class="ms-risk-table">
        <div><span>GBP history</span><b>Starting</b><b>After scenario</b></div>
        ${metric('Annualised volatility','vol')}${metric('Max drawdown','dd')}${metric('Return','r')}</div>
        <p>How the two sets of weights would have performed over the same recent dates, including cash.</p>
        <div class="ms-key"><span>Starting weights</span><span>After scenario</span></div>
        ${ConnectUI.graphBox()}<p>${ConnectUI.dateRange(plot.days,12)} · <span id="ms-source">${saved?'Saved closes':'Closing prices'}</span></p>
        <p>Both lines start at 0%. A dash means there are too few reliable returns.</p>`;
      draw();
    },note=>{
      if(signal.aborted)return;
      if(plot)box.querySelector('#ms-source').textContent=note;
      else box.innerHTML='<p>Matching price history is unavailable for this mix. You can still test scenarios.</p><button id="ms-retry">Retry analysis</button>';
      if(!plot)box.querySelector('button').onclick=()=>inlineRisk(book,result);
    });
  }
  function workspace(list,index,message=''){
    const books=[...list,...samples];
    const label=i=>i<list.length?'Saved portfolio':'Model portfolio';
    const choices=(items,offset)=>items.map((b,j)=>`<button class="ms-choice" data-book="${offset+j}">
      <span><b>${esc(b.name)}</b><small>${esc(Object.keys(b.w).join(' · '))}</small></span>${ConnectUI.gbp(b.amount,0)}</button>`).join('');
    choose.innerHTML=`<button id="ms-import" aria-haspopup="dialog">${glyph('case')} Import portfolio</button>
      <dialog aria-labelledby="ms-pick"><div class="ms-between"><h3 id="ms-pick">Import portfolio</h3>
        <button id="ms-dismiss" aria-label="Close portfolio selector">×</button></div>
        <p>Choose a copy to test. Your saved portfolios stay unchanged.</p>
        <h4>My portfolios</h4>${choices(list,0)||`<p>${esc(message||'No portfolios saved yet.')}</p>`}
        <h4>Model portfolios</h4>${choices(samples,list.length)}</dialog>`;
    const picker=choose.querySelector('dialog');
    $('#ms-import').onclick=()=>picker.showModal();
    $('#ms-dismiss').onclick=()=>picker.close();
    function open(i){
      picker.querySelectorAll('[data-book]').forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.book===i)));
      editor(books[i],label(i),message);
    }
    picker.onclick=e=>{
      const row=e.target.closest('[data-book]');
      if(row){picker.close();open(+row.dataset.book);$('#ms-import').focus()}
    };
    open(index);
  }
  function editor(book,label,message){
    stopRisk();
    let scenario,result;
    const choices=Object.entries(S.presets);
    const simple={pound:'GBP +5%',rates:'Mixed prices',equities:'Shares −10%'};
    const buttons=history=>choices.filter(([k])=>past(k)===history).map(([k,name])=>
      `<button type="button" data-preset="${k}" ${history&&!available(k)?'disabled':''}>
       <span>${name}<small>${history?(available(k)?S.events[k][1]:'History unavailable'):simple[k]}</small></span>${icon('right')}</button>`).join('');
    if(past(selected)&&!available(selected))selected='equities';
    main.setAttribute('aria-busy','false');
    main.innerHTML=`${message?`<p role="status" class="ms-note">${esc(message)} Showing a model portfolio.</p>`:''}
      <div class="ms-layout">
        <aside class="ms-card ms-menu">
          <h4>Historical scenarios</h4>${buttons(true)}<h4>What if?</h4>${buttons(false)}
        </aside>
        <label class="ms-mobile">Scenario<select id="ms-select">
          ${[true,false].map(h=>`<optgroup label="${h?'Historical scenarios':'What if?'}">${choices.filter(([k])=>past(k)===h).map(([k,v])=>`<option value="${k}" ${h&&!available(k)?'disabled':''}>${v}${h?' · '+S.events[k][1].slice(-4):''}</option>`).join('')}</optgroup>`).join('')}</select></label>
        <section class="ms-card ms-work">
          <div class="ms-book">${glyph('case')} <b>${esc(book.name)}</b> · ${label}</div>
          <div class="ms-between ms-title"><h3 id="ms-heading"></h3>
            <button id="ms-edit" aria-expanded="false" aria-controls="ms-settings">${icon('sliders')} Edit assumptions</button></div>
          <p id="ms-desc"></p>
          <div id="ms-summary" role="status" aria-atomic="true"></div>
          <div id="ms-settings" hidden>
            <div class="ms-between"><h3>Assumptions</h3><button id="ms-reset">${icon('reset')} Reset</button></div>
            <div id="ms-fields"></div>
            <p id="ms-error" role="alert" hidden></p>
          </div>
          <div class="ms-tools"><button id="ms-next" class="ms-go" aria-expanded="false" aria-controls="ms-analysis">${glyph('risk')} Use SethiQuant analysis</button>
            <span id="ms-state"></span></div>
          <section id="ms-analysis" hidden></section>
          <section class="ms-drivers"><div class="ms-between"><h3>What drives the change?</h3>${V.tabs()}</div><div class="ms-rows"></div></section>
          <details id="ms-method"><summary>How this is calculated</summary>
          <p id="ms-history"></p>
          <p>Each holding starts at its saved GBP weight. We apply its local price move and divide by one plus the change in foreign currency per pound. Currency includes the combined effect. Funds use their listing currency without looking through to underlying assets.</p>
          <p>GBP cash stays fixed. No rebalancing, interest, fees or taxes. Model portfolios start at £10,000. These are hypothetical results.</p></details>
        </section>
      </div>`;
    const fields=$('#ms-fields'),error=$('#ms-error'),next=$('#ms-next'),analysis=$('#ms-analysis');
    const drivers=V.wire(main);
    function hideAnalysis(){
      stopRisk();analysis.hidden=true;analysis.replaceChildren();
      next.setAttribute('aria-expanded','false');
      next.innerHTML=glyph('risk')+' Use SethiQuant analysis';
    }
    function paint(){
      hideAnalysis();
      error.hidden=true;
      try{result=S.calculate(book,scenario)}
      catch(e){
        result=null;next.disabled=true;error.hidden=false;error.textContent=e.message;
        $('#ms-summary').textContent='Check the highlighted inputs.';
        $('.ms-drivers').hidden=true;$('#ms-state').textContent='';return;
      }
      next.disabled=false;
      const id=scenario.id;
      const info=past(id)?S.historical(id):null;
      $('#ms-heading').textContent=S.presets[id]+(result.edited?' · Edited':'');
      $('#ms-desc').textContent=result.edited?'Your price and exchange rate assumptions are applied below.':info?
        `${info.period} · Equities ${V.move(info.equity)} using SPY as a proxy. GBP/USD ${V.move(info.usd)}. Other local prices and FX stay flat.`:
        ({rates:'Illustrative sector and bond price moves. No rate sensitivity is estimated.',pound:'The pound buys 5% more foreign currency. Local prices stay fixed.',equities:'All equity categories fall 10%. Exchange rates, bond and gold prices stay fixed.'})[id];
      $('#ms-history').textContent=info?
        `Source: SethiWay’s saved monthly SPY adjusted closes and USDGBP=X, ${S.events[id][2]} to ${S.events[id][3]}. We invert USDGBP=X for GBP/USD. The original moves are rounded to 0.1%. All equities use the same US market return as a local price assumption. This approximates an event, not the actual returns of these holdings.`:
        'These are editable example moves.';
      $('#ms-state').textContent=info&&!result.edited?'Historical proxy · Starting weights':'Illustration · Starting weights';
      $('#ms-summary').innerHTML=V.summary(result);
      $('.ms-drivers').hidden=false;
      drivers(result);
    }
    function reset(id){
      selected=id;
      scenario=S.preset(book,id);
      main.querySelectorAll('[data-preset]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.preset===id)));
      $('#ms-select').value=id;
      drawControls(scenario);
      fields.querySelectorAll('[type=range]').forEach(tint);
      paint();
    }
    main.querySelectorAll('[data-preset]').forEach(b=>b.onclick=()=>reset(b.dataset.preset));
    $('#ms-select').onchange=e=>reset(e.target.value);
    $('#ms-edit').onclick=e=>{
      const panel=$('#ms-settings');
      panel.hidden=!panel.hidden;
      e.currentTarget.setAttribute('aria-expanded',String(!panel.hidden));
      e.currentTarget.innerHTML=icon('sliders')+(panel.hidden?' Edit assumptions':' Hide assumptions');
      if(panel.hidden&&!result)reset(selected);
    };
    next.onclick=()=>{
      if(!analysis.hidden){hideAnalysis();return}
      inlineRisk(book,result);
      next.setAttribute('aria-expanded','true');
      next.innerHTML=glyph('risk')+' Hide SethiQuant analysis';
      $('#ms-close').onclick=()=>{hideAnalysis();next.focus()};
      if(analysis.getBoundingClientRect().top>innerHeight-210)next.scrollIntoView({block:'start'});
    };
    fields.oninput=e=>{
      const row=e.target.closest('.ms-field');
      if(!row)return;
      const input=row.querySelector('[type=number]'),range=row.querySelector('[type=range]');
      if(e.target===range) input.value=range.value;
      const ok=input.validity.valid;
      input.setAttribute('aria-invalid',String(!ok));
      if(ok)range.value=input.value;
      tint(range);
      scenario[row.dataset.type][row.dataset.code]=ok?input.valueAsNumber:NaN;
      paint();
    };
    $('#ms-reset').onclick=()=>reset(scenario.id);
    reset(selected);
  }
  async function load() {
    const n=++generation;
    current=owner();
    show('Opening virtual portfolios…');
    main.setAttribute('aria-busy','true');
    let linked=false;
    try {
      if(!member)throw Error();
      if(!owner()&&member.hasStoredSession()){
        await member.connect();
        if(n!==generation)return;
        if(!owner()&&member.hasStoredSession())throw Error();
      }
      const user=current=owner();
      const shelf=user?(await member.openWorkspaceStorage(user)).get('virtual_portfolios'):
        JSON.parse(localStorage.getItem(guestKey));
      if(n!==generation||owner()!==user)return;
      linked=params.has('mix')||params.has('scenario');
      const ticket=params.get('mix');
      const ref=linked?M.read(ticket,user):null;
      if(shelf==null||(Array.isArray(shelf.list)&&!shelf.list.length)){
        if(linked)throw Error();
        return workspace([],0);
      }
      const {list}=shelf,index=ref?ref.index:shelf.index;
      if(!Array.isArray(list)||!list.every(P.valid)||!Number.isInteger(index)||!list[index])throw Error();
      if(ref){
        if(await M.fingerprint(list[index])!==ref.version)throw Error();
        if(n!==generation||user!==owner())return;
        M.read(ticket,user);
      }
      workspace(list,index);
    }catch{
      if(n!==generation)return;
      workspace([],0,linked?'The selected portfolio link has expired or changed.':'Saved portfolios are unavailable.');
    }
  }
  addEventListener('sethiway:member-change',()=>{if(current!==owner())load()});
  addEventListener('storage',e=>{if(!owner()&&e.key===guestKey)load()});
  addEventListener('pagehide',()=>{generation++;show('Closing scenario…')});
  addEventListener('pageshow',e=>{if(e.persisted)load()});
  load();
})();
