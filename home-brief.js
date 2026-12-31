(() => {
  const root = document.getElementById('my-brief');
  if (!root) return;
  const find = id => root.querySelector('#bh-' + id);
  const write = (id, value) => { find(id).textContent = value; };
  const day = t => new Date(t).toISOString().slice(0,10);
  const recent = (t, days) => {
    const age = Date.now() - Date.parse(t);
    return age >= 0 && age <= days * 86400000;
  };
  const signed = n => (n > 0 ? '+' : '') + n.toFixed(2);
  let key, rows = [];
  function screen() {
    const cap = find('cap').valueAsNumber;
    const interest = find('interest').value.trim().toUpperCase().split(/[ ,]+/);
    const matches = rows.filter(q => interest.includes(q.symbol) && recent(q.analysis,7)
      && Number.isFinite(q.pe) && q.pe > 0 && q.pe <= cap).sort((a,b) => a.pe-b.pe);
    const q = matches[0];
    write('candidate', !interest[0] || !(cap > 0) ? 'Choose saved tickers and a P/E ceiling.'
      : q ? q.symbol + ' · ' + q.pe.toFixed(1) + '× · lowest positive P/E within ' + cap + '× · SethiStock ' + day(q.analysis)
      : 'No verified match. Requires fresh quotes and P/E dated within seven days.');
    find('research').hidden = !q;
    if (q) find('research').href = 'sethistock.html?ticker=' + encodeURIComponent(q.symbol);
  }
  find('save').onclick = () => {
    screen();
    try {
      if (key) localStorage.setItem(key, JSON.stringify([find('interest').value,find('cap').value]));
      write('status', key ? 'Saved on this browser' : 'Preview only');
    } catch { write('status','Applied but could not save'); }
  };
  function reset(id) {
    key = id && id !== 'member-preview' ? 'sw-brief-v1:' + id : null;
    rows = [];
    let prefs;
    try { if (key) prefs = JSON.parse(localStorage.getItem(key)); } catch {}
    find('interest').value = prefs?.[0] || '';
    find('cap').value = prefs?.[1] || '';
    find('research').removeAttribute('href');
    root.querySelectorAll('details').forEach(d => d.open = false);
    for (const field of ['status','moves','risk','facts','events','macro','return']) write(field,'');
    screen();
  }
  function stocks(symbols, quotes, failed, loading) {
    const all = symbols.map(symbol => ({...quotes.get(symbol),symbol}));
    rows = all.filter(q => !failed && !loading && !q.refreshFailed && recent(q.updatedAt,1));
    const moves = rows.filter(q => Number.isFinite(q.change) && Math.abs(q.change)>=2)
      .sort((a,b)=>Math.abs(b.change)-Math.abs(a.change));
    const missing = all.length - rows.filter(q=>Number.isFinite(q.change)).length;
    write('moves', !symbols.length ? 'Save companies to track moves.' : loading ? 'Refreshing…' : failed ? 'Snapshot refresh failed.'
      : (moves.slice(0,3).map(q=>q.symbol+' '+signed(q.change)+'% · '+day(q.updatedAt)).join(' / ')
      || (missing === all.length ? 'No current moves.' : 'No verified moves of 2% or more.'))
      + (missing ? ' · '+missing+' stale or unavailable' : ''));
    const events = all.filter(q => !failed && !loading && recent(q.analysis,7) && /^\d{4}-\d\d-\d\d$/.test(q.earnings)
      && Number.isFinite(Date.parse(q.earnings)) && day(q.earnings)===q.earnings && q.earnings>=day(Date.now()))
      .sort((a,b)=>a.earnings.localeCompare(b.earnings));
    write('events',events.slice(0,2).map(q=>q.symbol+' '+q.earnings+' (est. · checked '+day(q.analysis)+')').join(' / ') || 'No verified upcoming earnings.');
    write('facts','SethiStock snapshots · daily percentage change, updated within 24 hours. Dates in UTC. '
      + (moves.length ? moves.length+' saved companies crossed ±2%. ' : '')+'A move alone cannot establish its cause. No sourced AI explanation available.');
    screen();
  }
  function portfolio(holdings=[], points=[], stale=false) {
    const [a,b] = points.slice(-2);
    write('risk','');
    if (!b || !(a.value>0) || !(b.value>0)) return write('return',holdings.length ? 'Two comparable closes unavailable.' : 'No positions.');
    const parts = holdings.map(({ticker},i)=>({ticker, delta:b.holdingValues[i]-a.holdingValues[i], weight:b.holdingValues[i]/b.value}))
      .sort((x,y)=>Math.abs(y.delta)-Math.abs(x.delta));
    write('return',(stale?'Stale · ':'')+signed(100*(b.value/a.value-1))+'% · '+day(a.date)+' → '+day(b.date)+' · '
      +parts.slice(0,2).map(x=>x.ticker+' '+signed(x.delta)+' GBP').join(' / '));
    write('risk',parts.filter(x=>x.weight>=.3).map(x=>x.ticker+' concentration '+(100*x.weight).toFixed(1)+'%').join(' · '));
  }
  window.HomeBrief = {reset, stocks, portfolio, macro: value=>write('macro',value)};
})();