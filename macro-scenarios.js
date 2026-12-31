/* Read-only. No guest fallback while the identity or workspace is unresolved. */
(() => {
  'use strict';
  const S=MacroModel, V=MacroView, M=ConnectModel, P=PortfolioSeries;
  const {esc,options,glyph}=ConnectUI;
  const {icon}=V;
  const member=window.SethiWayMembers, owner=()=>member?.session?.user?.id||'';
  const $=sel=>document.querySelector(sel);
  const main=$('#ms-body'), choose=$('#ms-choose');
  const guestKey='sw-virtual-85:browser';
  const params=new URLSearchParams(location.search);
  let generation=0,current,visibility;
  const descriptions={
    pound:'5% rise against foreign currencies',
    rates:'Mixed sector and bond moves',
    equities:'Equity prices fall 10%'
  };
  function show(message,action='') {
    visibility?.disconnect();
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
  function editor(list,index,initial,user) {
    const book=list[index];
    let scenario=initial||S.preset(book,'pound'), revision=0;
    const currencies=S.exposures(book).currencies;
    const buttons={...descriptions};
    if(currencies.length)buttons.pound='GBP rises 5% against '+currencies.join(' and ');
    const active=++generation;
    const valid=()=>active===generation&&user===owner()&&(user||!member.hasStoredSession());
    main.setAttribute('aria-busy','false');
    main.innerHTML=`<div class="ms-presets" role="group" aria-label="Scenario">
      ${Object.entries(S.presets).map(([id,name])=>`<button type="button" data-preset="${id}">
        <span class="ms-symbol">${icon(id)}</span><span>${name.replace('sell-off','sell‑off')}<small>${buttons[id]}</small></span>
        <i aria-hidden="true"></i></button>`).join('')}
      </div>
      <div class="ms-layout">
        <div id="ms-float" hidden><span></span><button type="button" aria-label="Return to portfolio impact">Review ↑</button></div>
        <section class="ms-card ms-controls" aria-labelledby="ms-settings">
          <div class="ms-between"><h3 id="ms-settings">Assumptions</h3>
            <button id="ms-reset" type="button">${icon('reset')} Reset</button></div>
          <div id="ms-fields"></div>
          <details id="ms-method"><summary>How it works</summary>
            <p>These examples are hypothetical. Each starts from the GBP amount and weights saved in SethiPortfolio. There is no valuation date or live price input.</p>
            <p>We multiply each starting value by one plus its local price change, then divide by one plus the change in foreign currency per pound. A £105 US holding becomes £100 if GBP/USD rises 5% and its dollar price stays flat.</p>
            <p>Currency includes the combined effect of both moves. GBP and pence quotes have no FX adjustment. Funds use their listing currency and category, without looking through to underlying assets.</p>
            <p>Cash earns no interest. No rebalancing, dividends, taxes or fees are applied. Figures are rounded after calculation.</p>
          </details>
        </section>
        <section class="ms-card ms-result" aria-labelledby="ms-impact">
          <div class="ms-between"><h3 id="ms-impact">Portfolio impact</h3>
            <span id="ms-state"></span></div>
          <div id="ms-summary" role="status" aria-atomic="true"></div>
          <div class="ms-foot"><p>Saved starting weights · No live prices</p>
            <button id="ms-next" type="button" class="ms-go">Open in SethiQuant ${glyph('right')}</button></div>
          <p id="ms-error" role="alert" hidden></p>
        </section>
        <section class="ms-card ms-drivers" aria-labelledby="ms-drivers-title">
          <div class="ms-between"><h3 id="ms-drivers-title">What drives the change?</h3>${V.tabs()}</div>
          <div class="ms-rows"></div>
        </section>
      </div>
      <div class="ms-end">${icon('lock')}<span>Illustrative scenarios only. Your saved holdings stay unchanged.</span>
        <a href="sethiportfolio.html#mine">SethiPortfolio ${glyph('right')}</a></div>`;
    const next=$('#ms-next'), error=$('#ms-error'),fields=$('#ms-fields');
    const drivers=V.wire(main);
    // Keep the recalculated total visible when editing lower inputs on a phone.
    const bar=$('#ms-float');
    visibility?.disconnect();
    visibility=new IntersectionObserver(([entry])=>{
      bar.hidden=entry.isIntersecting||entry.boundingClientRect.bottom>75;
    },{rootMargin:'-68px 0px 0px 0px'});
    visibility.observe($('.ms-result'));
    bar.querySelector('button').onclick=()=>{
      $('.ms-result').scrollIntoView({block:'start'});
      (next.disabled?fields.querySelector('[aria-invalid=true]'):next)?.focus({preventScroll:true});
    };
    function paint() {
      revision++;
      error.hidden=true;
      main.querySelectorAll('[data-preset]').forEach(button=>{
        button.querySelector('small').textContent=buttons[button.dataset.preset];
      });
      let result;
      try{result=S.calculate(book,scenario)}
      catch(e){
        next.disabled=true;
        bar.querySelector('span').textContent='Check the highlighted inputs';
        $('#ms-summary').textContent='Check the highlighted assumptions to see the impact.';
        $('.ms-drivers').hidden=true;
        error.hidden=false;
        error.textContent=e.message;
        $('#ms-state').textContent='Check inputs';
        return;
      }
      next.disabled=false;
      $('.ms-drivers').hidden=false;
      $('#ms-state').textContent=result.edited?'Edited assumptions':'Illustrative';
      if(result.edited){
        $('[data-preset][aria-pressed=true] small').textContent='Edited · Select to restore defaults';
      }
      bar.querySelector('span').textContent=ConnectUI.gbp(result.end)+'  ('+
        (result.pct>0?'+':'')+ConnectUI.num(result.pct,2)+'%)';
      $('#ms-summary').innerHTML=V.summary(result);
      drivers(result);
    }
    function reset(id) {
      if(id) scenario=S.preset(book,id);
      main.querySelectorAll('[data-preset]').forEach(button=>{
        button.setAttribute('aria-pressed',String(scenario.id===button.dataset.preset));
        button.onclick=()=>reset(button.dataset.preset);
      });
      drawControls(scenario);
      fields.querySelectorAll('[type=range]').forEach(tint);
      paint();
    }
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
    next.onclick=async()=>{
      if(!valid())return load();
      const start=revision;
      next.disabled=true;
      try{
        const url=await M.send(user,index,book);
        if(!valid()||revision!==start)return;
        V.remember(new URLSearchParams(url.split('?')[1]).get('mix'),scenario);
        location.assign(url+'&scenario=1');
      }catch{
        if(!valid()||revision!==start)return;
        next.disabled=false;
        error.hidden=false;
        error.textContent='Could not transfer the scenario. Allow tab storage and try again.';
      }
    };
    reset();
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
      if(shelf==null||(Array.isArray(shelf.list)&&!shelf.list.length)) {
        if(linked)throw Error();
        return show('Save a virtual portfolio to try a scenario.',
          '<a href="sethiportfolio.html#mine" class="ms-go">Open SethiPortfolio →</a>');
      }
      const {list}=shelf,index=ref?ref.index:shelf.index;
      if(!Array.isArray(list)||!list.every(P.valid)||!Number.isInteger(index)||!list[index])throw Error();
      if(ref){
        if(await M.fingerprint(list[index])!==ref.version)throw Error();
        if(n!==generation||user!==owner())return;
        M.read(ticket,user);
      }
      const initial=params.has('scenario')?V.restore(list[index],ticket):null;
      choose.innerHTML=`<label for="ms-portfolio">${glyph('case')} ${user?'My portfolios':'Guest portfolios'}</label>
        <select id="ms-portfolio">${options(list.map((p,i)=>[i,p.name]),index)}</select>`;
      $('#ms-portfolio').onchange=e=>{
        if(user!==owner())return load();
        editor(list,Number(e.target.value),null,user);
      };
      editor(list,index,initial,user);
    }catch{
      if(n!==generation)return;
      show(linked?'This link has expired, the account changed or the saved mix is different.':'Could not read the saved portfolios. Check your account or browser storage.',
        '<a href="macro-scenarios.html" class="ms-go">Reopen portfolios</a>');
    }
  }
  addEventListener('sethiway:member-change',()=>{if(current!==owner())load()});
  addEventListener('storage',e=>{if(!owner()&&e.key===guestKey)load()});
  addEventListener('pagehide',()=>{generation++;show('Closing scenario…')});
  addEventListener('pageshow',e=>{if(e.persisted)load()});
  load();
})();
