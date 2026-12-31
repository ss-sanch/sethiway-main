/* One-off changes to the saved GBP starting weights. No prices are inferred. */
const MacroModel = (P => {
  'use strict';
  // SethiWay portfolio-history.js, monthly adjusted closes. Endpoints are month labels.
  const events = {
    crisis: ['Global financial crisis','Sep – Oct 2008','2008-08','2008-10'],
    brexit: ['Brexit vote','Jun 2016','2016-05','2016-06'],
    covid: ['COVID crash','Jan – Mar 2020','2019-12','2020-03'],
    rebound: ['COVID rebound','Apr – Aug 2020','2020-03','2020-08'],
    inflation: ['Inflation shock','Jan – Sep 2022','2021-12','2022-09']
  };
  function historical(id, history=globalThis.PortfolioHistory) {
    const [,period,first,last]=events[id];
    function factor(symbol) {
      const [i,values]=history.monthly[symbol];
      const quote=month=>values[history.dates[i].indexOf(month+'-01')];
      const a=quote(first),b=quote(last);
      if(![a,b].every(v=>Number.isFinite(v)&&v>0))throw Error('Missing historical price');
      return b/a;
    }
    const round=x=>Math.round((x-1)*1000)/10;
    return {period,equity:round(factor('SPY')),usd:round(1/factor(P.fx))};
  }
  const presets = {
    ...Object.fromEntries(Object.entries(events).map(([id,[name]])=>[id,name])),
    pound: 'Stronger pound',
    rates: 'Higher rates',
    equities: 'Equity sell-off'
  };
  const category = t => P.assets[t][1];
  const label = key => P.sectors[key] || key;
  const distinct = items => Array.from(new Set(items));
  function exposures(book) {
    if (!P.valid(book)) throw Error('Invalid or unsupported portfolio.');
    const names = Object.keys(book.w).filter(t => t !== 'CASH');
    return {
      currencies: distinct(names.map(P.currency).filter(c => c !== 'GBP')).sort().reverse(),
      groups: distinct(names.map(category)).sort((a,b) => label(a).localeCompare(label(b)))
    };
  }
  function preset(book, id) {
    if (!Object.hasOwn(presets, id)) throw Error('Unknown scenario.');
    const {currencies, groups} = exposures(book);
    const past=Object.hasOwn(events,id)?historical(id):null;
    // Illustrative local prices only. No relationship to a policy rate is estimated.
    function move(group) {
      if (id === 'pound' || group === 'Commodities') return 0;
      if (past) return group==='Bonds'?0:past.equity;
      if (id === 'equities') return group === 'Bonds' ? 0 : -10;
      return ({XLK:-5, XLRE:-6, XLF:2, Bonds:-4})[group] ?? -3;
    }
    return {id, fx:Object.fromEntries(currencies.map(c => [c, id === 'pound' ? 5 : (past && c==='USD'?past.usd:0)])),
      prices:Object.fromEntries(groups.map(g => [g, move(g)]))};
  }
  function validMoves(moves, expected) {
    return moves && typeof moves === 'object' && !Array.isArray(moves) &&
      Object.keys(moves).length === expected.length && expected.every(k =>
        Object.hasOwn(moves,k) && Number.isFinite(moves[k]) &&
        Math.abs(moves[k]) <= 50 && Number.isInteger(moves[k] * 10));
  }
  function calculate(book, scenario) {
    const {currencies, groups} = exposures(book);
    if (!Object.hasOwn(presets, scenario?.id) || typeof scenario.id !== 'string' ||
        !validMoves(scenario.fx,currencies) || !validMoves(scenario.prices,groups))
      throw Error('Enter each change from −50% to +50% in steps of 0.1%.');
    const rows = Object.entries(book.w).map(([ticker,weight]) => {
      const group = category(ticker), currency = P.currency(ticker);
      const base = book.amount * weight / 100;
      const priceMove = ticker === 'CASH' ? 0 : scenario.prices[group];
      const fxMove = currency === 'GBP' ? 0 : scenario.fx[currency];
      // GBP/USD is dollars per pound. Apply the local change first, then translate.
      const price = base * priceMove / 100;
      const delta = base * (priceMove - fxMove) / (100 + fxMove);
      return {ticker,group,currency,weight,base,price,fx:delta-price,delta,end:base+delta};
    });
    function total(parts) {
      return Object.fromEntries(['weight','base','price','fx','delta','end'].map(k =>
        [k, P.sum(parts.map(r => r[k]))]));
    }
    const sectors = distinct(rows.map(r => r.group)).map(group => {
      const parts = rows.filter(r => r.group === group);
      return {group,parts,...total(parts)};
    });
    const rank = (a,b) => Math.abs(b.delta)-Math.abs(a.delta) || b.weight-a.weight;
    const {price,fx,delta} = total(rows);
    const defaults = preset(book, scenario.id);
    const edited = ['prices','fx'].some(key => Object.keys(defaults[key])
      .some(k => defaults[key][k] !== scenario[key][k]));
    return {base:book.amount, end:book.amount+delta, pct:100*delta/book.amount,
      price,fx,delta,edited,rows:rows.sort(rank),sectors:sectors.sort(rank)};
  }
  return {events,historical,presets, label, exposures, preset, calculate};
})(typeof module==='object' && module.exports ? require('./portfolio-series.js') : PortfolioSeries);
if (typeof module==='object' && module.exports) module.exports=MacroModel;
