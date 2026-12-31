/* Quant reads the saved mix again. No allocation or portfolio name in URLs. */
(()=>{
  'use strict';
  const query=new URLSearchParams(location.search);
  const ticket=query.get('mix');
  const withScenario=query.has('scenario');
  if(!ticket)return;
  // Standalone Quant avoids the history download. Once linked, race the
  // existing price service against the packaged set of closes.
  const historyReady=window.PortfolioHistory?null:import('./portfolio-history.js?v=87').catch(()=>{});
  const P=PortfolioSeries,M=ConnectModel,member=window.SethiWayMembers;
  const {esc,gbp,pct,num,tone,plus,sector,glyph,options,load,graph,graphBox,dateRange}=ConnectUI;
  const top=document.createElement('section');
  top.className='cx cx-risk';top.setAttribute('aria-label','Saved portfolio risk');
  const title=document.querySelector('.quant-main .tool-title');
  title.after(top);
  const labPanel=document.getElementById('section-var');
  // Do not show an unrelated example portfolio while looking up a link.
  labPanel.inert=true;
  const clearSetup=()=>{
    activePositions=[];renderPositions([]);
    document.querySelector('#portfolio-value').value='';
    const banner=document.querySelector('#portfolio-import-banner');
    banner.hidden=false;banner.textContent='No connected allocation. Open a saved portfolio from SethiPortfolio.';
  };
  clearSetup();
  const $=s=>top.querySelector(s);
  const back='<a class="cx-link" href="sethiportfolio.html#mine">'+glyph('back')+' SethiPortfolio</a>';
  const identity=()=>member?.session?.user?.id||'';
  let user,controller,resize,imported=false;
  function blank(message){
    top.innerHTML='<div class="cx-card"><h2>Portfolio risk</h2><p role="status">'+esc(message)+'</p>'+back+'</div>';
  }
  function clear(){
    controller?.abort();resize?.disconnect();
    top.before(title);title.classList.remove('cx-inline');top.replaceChildren();
    // Once the simulation has been opened its independent result charts may
    // contain portfolio data. Clear the whole workspace on identity change.
    if(imported){clearSetup();document.querySelector('.quant-main').hidden=true;location.replace('sethiquant.html')}
  }
  function present(book,scenario){
    const {rows,invested}=M.mix(book),lab=M.lab(book);
    const cash=book.amount*(book.w.CASH||0)/100;
    const sorted=rows.concat(cash?[['CASH',book.w.CASH]]:[]);
    top.innerHTML=`<div class="cx-between"><h2>${esc(book.name)} · Portfolio risk</h2>${back}</div>
    ${scenario?'<div class="ms" id="ms-quant"></div>':''}
    <div class="cx-risk-grid"><div class="cx-card">
      <div class="cx-between"><h3>Full allocation</h3><span>${gbp(book.amount)} starting value</span></div>
      <div id="cx-history" class="cx-history" role="status" aria-busy="true">Matching closing prices…</div>
      <div class="cx-between cx-note"><span id="cx-days"></span><span id="cx-status"></span></div>
      <details><summary>How risk is measured</summary><p>Historical returns use the saved starting weights, including cash, with no rebalancing. Volatility uses the sample standard deviation of daily GBP returns multiplied by √252. A dash means fewer than 20 returns or gaps in the history. Drawdown is the largest percentage fall from an earlier peak. Worst interval is the biggest loss between consecutive shared closing dates. These measures describe the displayed period.</p></details>
      <details ${matchMedia('(max-width:780px)').matches?'':'open'}><summary>Starting holdings · ${sorted.length}</summary><table><thead><tr><th>Holding</th><th>Category</th><th>Weight</th><th>Value</th></tr></thead><tbody>
      ${sorted.map(([t,w])=>`<tr><th>${esc(t)}</th><td>${esc(sector(t))}</td><td>${pct(w)}</td><td>${gbp(book.amount*w/100)}</td></tr>`).join('')}</tbody></table></details>
    </div>
    <div class="cx-right"><section class="cx-card">
       <h3>What if prices move?</h3>
       ${rows.length?`<label>Apply a change to<select id="cx-stress">${options([['all','All investments'],...rows.map(([t,w])=>[t,t+' · '+pct(w)])])}</select></label>
       <label for="cx-shift" class="cx-between">Price change <b id="cx-pct"></b></label>
       <input id="cx-shift" type="range" min="-50" max="50" value="-10" step="1">
       <output class="cx-shock" id="cx-loss"></output><span id="cx-left"></span>
       <p>One-off move applied to starting weights. Cash, exchange rates and other holdings stay fixed.</p>`:'<p>Cash stays fixed in this illustration.</p>'}
    </section>
    <section class="cx-card"><h3>Market Risk Lab</h3>
      ${lab.error?'<p>'+esc(lab.error)+'</p>':`<p>Model ${gbp(lab.capital)} across ${rows.length} investments. ${cash?'The simulator excludes '+gbp(cash)+' cash and scales invested weights to 100%.':'The whole portfolio is invested.'}</p>
      <p>The setup below uses these invested weights. Editing it leaves your saved portfolio unchanged.</p>
      <button type="button" class="cx-primary" id="cx-lab">Open simulation setup ${glyph('right')}</button>`}
    </section></div></div>`;
    if(scenario){
      // The imported case replaces the unrelated single-shock example.
      $('.cx-right section').remove();
      MacroView.inQuant($('#ms-quant'),book,scenario,ticket);
    }
    title.classList.add('cx-inline');top.firstElementChild.prepend(title);
    const ready=()=>$('#cx-history').setAttribute('aria-busy','false');
    if(!rows.length){ready();$('#cx-history').textContent='All cash · no market risk modelled.';return}
    const shift=()=>{
      const k=$('#cx-stress').value,v=+$('#cx-shift').value;
      const loss=book.amount*(k==='all'?invested:book.w[k])*v/10000;
      $('#cx-pct').textContent=plus(v)+v+'%';
      $('#cx-loss').textContent=plus(loss)+gbp(loss);
      $('#cx-loss').className='cx-shock '+tone(loss);
      $('#cx-left').textContent=gbp(book.amount+loss)+' after the move';
    };
    if(!scenario){$('#cx-stress').onchange=shift;$('#cx-shift').oninput=shift;shift()}
    if(!lab.error){
      labPanel.inert=false;
      // Pre-fill only the new, empty setup. Never run a simulation automatically.
      imported=true;
      activePositions=lab.weights;renderPositions(activePositions);
      document.querySelector('#portfolio-value').value=lab.capital;
      removeAllocationComparison();
      const banner=document.querySelector('#portfolio-import-banner');
      banner.hidden=false;
      banner.textContent=book.name+' · '+gbp(lab.capital)+' invested · '+gbp(cash)+' cash excluded';
      document.querySelector('#risk-form').addEventListener('input',()=>{
        banner.textContent='Custom setup · Your saved portfolio is unchanged.';
      },{once:true,signal:controller.signal});
      $('#cx-lab').onclick=()=>{
        document.querySelector('#risk-parameters').focus({preventScroll:true});
        labPanel.scrollIntoView({block:'start'});
      };
    }
    let plot;
    const paint=()=>{if(plot&&$('.cx-plot'))graph($('.cx-plot'),plot,['Return'])};
    resize=new ResizeObserver(paint);resize.observe($('#cx-history'));
    load(Object.keys(book.w),controller.signal,(data,saved)=>{
      plot=M.compare([book],data);ready();
      const a=plot.lines[0],worst=Math.min(...a.path.slice(1).map((v,i)=>v/a.path[i]-1));
      $('#cx-history').innerHTML=`<div class="cx-totals">
        <div><span>Annualised volatility</span><strong>${a.vol==null?'—':pct(a.vol*100)}</strong></div>
        <div><span>Max drawdown</span><strong>${pct(a.dd*100)}</strong></div>
        <div><span>Worst interval</span><strong>${pct(worst*100)}</strong></div></div>
        <div class="cx-between"><span class="cx-key cx-after">Historical return · GBP</span><b class="${tone(a.r)}">${plus(a.r)}${pct(a.r*100)}</b></div>${graphBox()}`;
      $('#cx-days').textContent=dateRange(plot.days,12);
      $('#cx-status').textContent=saved?'Saved prices · updating':'Closing prices';
      paint();
    },note=>{ready();if(!plot)$('#cx-history').textContent='Performance unavailable.';$('#cx-status').textContent=note},historyReady);
  }
  async function open(){
    if(user!==undefined&&identity()===user)return;
    clear();user=identity();
    controller=new AbortController();
    const {signal}=controller;
    blank('Opening the saved portfolio…');
    try{
      const ref=M.read(ticket,user);
      const shelf=user?(await member.openWorkspaceStorage(user)).get('virtual_portfolios'):JSON.parse(localStorage.getItem('sw-virtual-85:browser'));
      const book=shelf?.list?.[ref.index];
      if(!P.valid(book)||ref.version!==await M.fingerprint(book))throw Error();
      M.read(ticket,user);
      if(!signal.aborted&&identity()===user){
        const scenario=withScenario?MacroView.restore(book,ticket):null;
        present(book,scenario);
      }
    }catch{if(!signal.aborted)blank('This link has expired, the portfolio has changed or the account is unavailable. Reopen it from SethiPortfolio.')}
  }
  function start(){
    if(!identity()&&member?.hasStoredSession?.()){
      blank('Checking your account…');
      member.connect().then(()=>{if(user===undefined)open()}).catch(()=>blank('Sign in and reopen this portfolio.'));
    }else open();
  }
  addEventListener('sethiway:member-change',()=>{if(user!==undefined&&identity()!==user){clear();blank('Account changed. Reopen your portfolio.')}else if(user===undefined&&identity())open()});
  addEventListener('pagehide',()=>{controller?.abort();resize?.disconnect()});
  addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
  start();
})();
