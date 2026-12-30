const assert=require('node:assert/strict');
global.window=global;
require('../../portfolio-history.js');
const P=require('../../portfolio-series.js');
const growth=['MSFT','NVDA','AMZN','VWRP.L','JPM','META','SPY'];
for(const [name,,,weights] of P.models){
  const data=P.saved([...Object.keys(weights),'SPY'],'daily');
  assert(data,name);
  const dates=P.align(data,12);
  assert(dates.length>200,name);
  assert(Number.isFinite(P.series({name,w:weights,amount:10000},data,dates).end));
}
assert(P.align(P.saved(growth,'monthly'),60).length>55);
const annual=P.saved(Object.keys(P.sectors),'annual');
for(const span of [5,10,20]){
 const {rows,years}=P.heatmap(annual,span);
 assert.equal(rows.length,11);
 assert.equal(years.length,span);
 assert(rows.every(r=>Number.isFinite(r.returns.at(-1))));
}
console.log('Passed all six model portfolios, Growth history and sector windows.');
