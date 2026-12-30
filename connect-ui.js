/* Shared read-only analytics for SethiPortfolio and SethiQuant. */
const ConnectUI=(()=>{
  'use strict';
  const P=PortfolioSeries, M=ConnectModel;
  const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
  const num=(x,n=1)=>x.toLocaleString('en-GB',{minimumFractionDigits:n,maximumFractionDigits:n});
  const gbp=(x,n=2)=>x.toLocaleString('en-GB',{style:'currency',currency:'GBP',minimumFractionDigits:n,maximumFractionDigits:n});
  const pct=x=>x==null?'—':num(x,1)+'%';
  const plus=x=>x>0?'+':'';
  const date=d=>new Date(d).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
  const sector=t=>P.sectors[P.assets[t][1]]||P.assets[t][1];
  const tone=x=>x<0?'cx-neg':x>0?'cx-pos':'';
  const glyph=(name)=>'<svg width="17" height="17" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.9"><path d="'+({
    right:'M4 12h16m-7-7 7 7-7 7',back:'M20 12H4m7-7-7 7 7 7',tick:'m4 12 5 5L20 6',
    risk:'M4 19v-5m6 5V9m6 10V5m5 14V2',case:'M3 7h18v13H3z M8 7V4h8v3 M3 12h18 M11 12v2h2v-2',
    refresh:'M3 11a9 9 0 1 1 3 8M3 4v7h7',arrow:'M6 18 18 6M6 6h12v12'
  })[name]+'"/></svg>';
  const options=(pairs,selected)=>pairs.map(([id,name])=>`<option value="${esc(id)}" ${id===selected?'selected':''}>${esc(name)}</option>`).join('');
  function load(tickers,signal,show,notice,historyReady){
    let last='';
    const accept=(data,cached)=>{
      const days=P.align(data,12);
      if(days.at(-1)<last)throw Error('Earlier data');
      show(data,cached);
      last=days.at(-1);
    };
    let failed=false;
    const missing=()=>notice(last?'Saved prices · refresh unavailable':'No matching prices. Allocation details are still available.');
    const cached=()=>{
      if(signal.aborted||last)return;
      const saved=P.saved(tickers,'daily');
      if(saved)try{accept(saved,true)}catch{}
      if(failed)missing();
    };
    cached();
    historyReady?.then(cached);
    P.prices(tickers,signal).then(({data})=>{if(!signal.aborted)accept(data,false)}).catch(()=>{
      if(signal.aborted)return;
      failed=true;missing();
    });
  }
  // An index on one shared calendar keeps crosshairs and comparisons aligned.
  function graph(node,{days,lines},labels){
    const last=days.length-1, w=Math.max(250,node.clientWidth||560), h=190;
    const money=lines[0].amount;
    const paths=lines.map(l=>l.path.map(n=>(n/money-1)*100));
    let lo=Math.min(...paths.flat()),hi=Math.max(...paths.flat());
    const pad=Math.max(.35,(hi-lo)*.12);
    lo-=pad;hi+=pad;
    const x=i=>6+(w-64)*i/last,y=v=>8+(h-18)*(hi-v)/(hi-lo);
    const path=a=>a.map((n,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(n).toFixed(2)).join(' ');
    const labelsY=[hi-pad,lo+pad,0].filter((v,i,a)=>i===2||Math.abs(y(v)-y(0))>18&&a.indexOf(v)===i);
    const end=paths.at(-1);
    node.innerHTML=`<svg viewBox="0 0 ${w} ${h}" width="100%" height="${h}" aria-hidden="true">
      <defs><linearGradient id="cx-fill" x2="0" y2="1"><stop stop-color="#4386ff" stop-opacity=".22"/><stop offset="1" stop-color="#4386ff" stop-opacity=".015"/></linearGradient></defs>
      ${labelsY.map(v=>`<path d="M6 ${y(v)}H${w-58}" stroke="currentColor" opacity="${v===0?.45:.22}" stroke-dasharray="3 4"/><text x="${w-1}" y="${y(v)+4}" text-anchor="end" fill="currentColor" font-size="11">${num(v,1)}%</text>`).join('')}
      <path d="${path(end)}L${x(last)} ${h}H6Z" fill="url(#cx-fill)"/>
      ${paths.map((a,i)=>`<path d="${path(a)}" fill="none" stroke="${i===paths.length-1?'var(--cx-line)':'var(--cx-old)'}" stroke-width="${i===paths.length-1?2.5:2}" stroke-linejoin="round" ${i===paths.length-1?'':'stroke-dasharray="5 4"'}/>`).join('')}
      <path id="cx-guide" stroke="currentColor" opacity=".7"/><circle id="cx-dot" r="4.3" fill="var(--cx-line)" stroke="var(--sw-card)" stroke-width="2"/></svg><output></output>`;
    let i=last;
    function point(j){
      i=Math.max(0,Math.min(last,j));
      const message=date(days[i])+' · '+paths.map((p,k)=>labels[k]+' '+pct(p[i])).join('  ·  ');
      node.setAttribute('aria-valuenow',i);node.setAttribute('aria-valuetext',message);
      node.querySelector('#cx-guide').setAttribute('d',i===last?'':`M${x(i)} 5V${h}`);
      const dot=node.querySelector('#cx-dot');dot.setAttribute('cx',x(i));dot.setAttribute('cy',y(end[i]));
      const out=node.querySelector('output');out.hidden=i===last;out.textContent=message;
    }
    node.setAttribute('aria-valuemax',last);point(last);
    node.onpointermove=e=>point(Math.round(last*(e.clientX-node.getBoundingClientRect().left-6)/(w-64)));
    node.onpointerleave=node.onblur=()=>point(last);
    node.onkeydown=e=>{
      const target={ArrowRight:i+1,ArrowLeft:i-1,Home:0,End:last}[e.key];
      if(Number.isInteger(target)){e.preventDefault();point(target)}
    };
  }
  function compareGrid(rows){
    return '<div class="cx-stats">'+rows.map(([name,a,b])=>`<div><span>${esc(name)}</span><div>${esc(a)} ${glyph('right')} <strong>${esc(b)}</strong></div></div>`).join('')+'</div>';
  }
  function graphBox(){
    return '<div class="cx-plot" tabindex="0" role="slider" aria-label="Historical return, use left or right to inspect dates" aria-valuemin="0" aria-valuemax="0" aria-valuenow="0"></div>';
  }
  function dateRange(days,months){
    const n=(Date.parse(days.at(-1))-Date.parse(days[0]))/86400000;
    const partial=n<months*30.44-7||days.some((d,i)=>i&&Date.parse(d)-Date.parse(days[i-1])>5*86400000);
    return date(days[0])+' – '+date(days.at(-1))+(partial?' · Partial period':'')+(Date.now()-Date.parse(days.at(-1))>7*86400000?' · Older prices':'');
  }
  return {esc,gbp,pct,num,tone,plus,sector,glyph,options,load,graph,compareGrid,graphBox,dateRange};
})();
