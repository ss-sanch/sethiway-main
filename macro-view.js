/* The same calculation and attribution are rendered in Macro and Quant. */
const MacroView = (() => {
  'use strict';
  const {esc,gbp,num,glyph}=ConnectUI;
  const S=MacroModel, key='sw:macro-case:v1';
  const amount=x=>Math.abs(x)<.005?0:x;
  const signed=x=>(amount(x)>0?'+':'')+gbp(amount(x)).replace('-','−');
  const change=x=>(amount(x)>0?'+':'')+num(amount(x),2).replace('-','−')+'%';
  const tone=x=>amount(x)<0?'ms-loss':amount(x)>0?'ms-gain':'';
  const move=x=>(x>0?'+':'')+String(x).replace('-','−')+'%';
  const icon=k=>`<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="${{
      pound:'M14 6a4 4 0 0 0-7 2.5V16q0 3-3 4h12M4 12h8M19 13V4m-3 3 3-3 3 3',
      rates:'M3 20h5v-5h5v-5h5V5h3M3 12l8-8m-6 0h6v6',
      equities:'M2 5l7 8 4-4 9 10M15 19h7v-7',
      reset:'M3 10a9 9 0 1 1 1 7M3 4v6h6',
      sliders:'M4 7h4m4 0h8M4 17h9m4 0h3M8 5v4h4V5zM13 15v4h4v-4z',
      lock:'M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3',
      right:'M9 6l6 6-6 6'
    }[k]}"/></svg>`;
  function restore(book,ticket) {
    const link=JSON.parse(sessionStorage.getItem(key));
    if(!ticket || link?.ticket!==ticket) throw Error('Reopen the scenario.');
    S.calculate(book,link.scenario);
    return link.scenario;
  }
  function remember(ticket,scenario) {
    sessionStorage.setItem(key,JSON.stringify({ticket,scenario}));
  }
  function summary(r) {
    return `<div class="ms-numbers">
      <div><span>Starting value</span><strong data-amount="base">${gbp(r.base)}</strong></div>
      <div><span>Scenario value</span><strong data-amount="end">${gbp(r.end)}</strong></div>
      <div class="${tone(r.delta)}"><span>Change</span><strong data-amount="delta">${signed(r.delta)} <small>${change(r.pct)}</small></strong></div>
    </div>
    <div class="ms-split"><span>Local prices <b class="${tone(r.price)}">${signed(r.price)}</b></span>
    <span>Currency <b class="${tone(r.fx)}">${signed(r.fx)}</b></span>
    <span>Cash held fixed <b>${gbp(r.rows.find(row=>row.ticker==='CASH')?.base||0)}</b></span></div>`;
  }
  const tabs=()=>`<div class="ms-switch" role="group" aria-label="Group contributions by">
    <button type="button" data-group="sectors" aria-pressed="true">Sectors</button>
    <button type="button" data-group="rows" aria-pressed="false">Holdings</button></div>`;
  function drivers(r,group) {
    const rows=r[group],max=Math.max(.005,...rows.map(x=>Math.abs(x.delta)));
    const both=rows.some(x=>amount(x.delta)<0)&&rows.some(x=>amount(x.delta)>0);
    const byName=group==='rows';
    return `<div class="ms-headrow" aria-hidden="true"><span>${byName?'Holding':'Sector / category'}</span><span>Impact</span><span>Change</span></div>`+
      rows.map(x=>{
        const name=byName?x.ticker:S.label(x.group);
        const label=byName?x.currency:x.parts.map(a=>a.ticker).join(', ');
        const width=Math.abs(amount(x.delta))/max*(both?50:100);
        const left=both?(x.delta<0?50-width:50):0;
        return `<details class="ms-row">
          <summary><span class="ms-name">${icon('right')}<span>${esc(name)}<small>${num(x.weight,1)}% · ${esc(label)}</small></span></span>
          <span class="ms-track ${both?'ms-both':''}" aria-hidden="true"><i class="${tone(x.delta)}" style="left:${left}%;width:${width}%"></i></span>
          <span class="ms-value ${tone(x.delta)}">${signed(x.delta)}<small>${change(100*x.delta/x.base)}</small></span></summary>
          <div class="ms-detail">
            <span>${byName?esc(PortfolioSeries.assets[x.ticker][0])+' · '+esc(S.label(x.group)):esc(label)}</span>
            <span>Starting value <b>${gbp(x.base)}</b></span><span>Local price effect <b>${signed(x.price)}</b></span>
            <span>Currency effect <b>${signed(x.fx)}</b></span><span>Scenario value <b>${gbp(x.end)}</b></span>
          </div></details>`;
      }).join('');
  }
  function wire(root) {
    let group='sectors',result;
    const body=root.querySelector('.ms-rows');
    const paint=()=>{
      const expanded=[...body.querySelectorAll('details[open] .ms-name>span')].map(e=>e.firstChild.textContent);
      body.innerHTML=drivers(result,group);
      body.querySelectorAll('details').forEach(row=>{
        row.open=expanded.includes(row.querySelector('.ms-name>span').firstChild.textContent);
      });
    };
    const buttons=root.querySelectorAll('[data-group]');
    for(const btn of buttons) btn.onclick=()=>{
      group=btn.dataset.group;
      buttons.forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));
      paint();
    };
    return r=>{result=r;paint()};
  }
  function assumptions(s) {
    return [...Object.entries(s.fx).map(([c,v])=>['GBP/'+c,v]),
      ...Object.entries(s.prices).map(([g,v])=>[S.label(g),v])]
      .map(([name,v])=>`<span>${esc(name)} <b>${move(v)}</b></span>`).join('')||'Cash only';
  }
  function inQuant(el,book,s,ticket) {
    const r=S.calculate(book,s);
    el.innerHTML=`<section class="ms-card">
      <div class="ms-between"><h3>${S.presets[s.id]}${r.edited?' · Edited':''}</h3>
        <a class="ms-edit" href="macro-scenarios.html?mix=${encodeURIComponent(ticket)}&amp;scenario=1">Edit in SethiMacro ${glyph('right')}</a></div>
      ${summary(r)}
      <div class="ms-assumptions">${assumptions(s)}</div>
      <p>A positive FX input means a stronger pound. Historical risk uses starting weights. The simulation setup uses the original investments and excludes cash.</p>
      <details class="ms-breakdown"><summary>Explore scenario impact</summary>
        ${tabs()}<div class="ms-rows"></div></details>
    </section>`;
    wire(el)(r);
  }
  return {icon,summary,tabs,wire,remember,restore,inQuant};
})();
