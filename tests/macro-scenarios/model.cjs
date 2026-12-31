'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
global.window=global;
require('../../portfolio-history.js');
const S = require('../../macro-model.js');
const P = require('../../portfolio-series.js');
const approx = (a,b) => assert.ok(Math.abs(a-b)<1e-7, a+' != '+b);
const book = {name:'Example',amount:10000,w:{MSFT:30,'ASML.AS':20,'ISF.L':15,'AZN.L':10,JPM:15,CASH:10}};
test('5% more foreign currency per pound translates back by dividing by 1.05',()=>{
  const snapshot=structuredClone(book);
  const r=S.calculate(book,S.preset(book,'pound'));
  approx(r.end,3500+6500/1.05);
  approx(r.pct,(r.end-10000)/100);
  for(const t of ['ISF.L','AZN.L','CASH']) approx(r.rows.find(x=>x.ticker===t).delta,0);
  assert.deepEqual(book,snapshot);
});
test('apply each local price change once, then translate and allocate interaction to FX',()=>{
  const s=S.preset(book,'rates');
  s.fx.USD=10; s.fx.EUR=-20; s.prices.XLK=-12.5;
  const r=S.calculate(book,s);
  approx(r.end,(3000*.875+1500*1.02)/1.1+2000*.875/.8+2500*.97+1000);
  approx(r.sectors.find(x=>x.group==='XLK').end,3000*.875/1.1+2000*.875/.8);
  approx(r.delta,r.fx+r.price);
  assert(r.edited);
});
test('GBP cash, bonds and gold stay fixed in a pure equity sell-off',()=>{
  const p={...book,w:{CASH:25,BND:10,GLD:25,XLK:10,VT:30}};
  const r=S.calculate(p,S.preset(p,'equities'));
  approx(r.end,9600); approx(r.fx,0);
  assert.equal(r.sectors[0].group,'Broad market');
  assert.equal(S.preset(p,'rates').prices.Bonds,-4);
});
test('all cash, exact offset, weaker sterling and endpoint moves',()=>{
  for (const [w,p,f,end] of [[{CASH:100},0,0,10000],[{MSFT:100},5,5,10000],
    [{MSFT:100},50,-50,30000],[{MSFT:100},-50,50,10000/3]]) {
    const b={...book,w},s=S.preset(b,'pound');
    if(w.MSFT){s.prices.XLK=p;s.fx.USD=f}
    approx(S.calculate(b,s).end,end);
  }
});
test('missing/extra exposures, invalid and owner-only holdings fail closed',()=>{
  for(const w of [{AAPL:99},{BAD:100},{founder:100},{MSFT:NaN}])
    assert.throws(()=>S.preset({...book,w},'pound'));
  for(const bad of [undefined,null,'5',Infinity,NaN,3.14,-51,51]){
    const s=S.preset(book,'pound');s.fx.EUR=bad;
    assert.throws(()=>S.calculate(book,s));
  }
  const s=S.preset(book,'pound');
  delete s.prices.XLK;
  assert.throws(()=>S.calculate(book,s));
  assert.throws(()=>S.calculate(book,{...S.preset(book,'pound'),fx:{USD:1,EUR:0,GBP:1}}));
  assert.throws(()=>S.preset(book,'constructor'));
});
test('every supported holding and model reconciles in each preset',()=>{
  for(const w of [...P.models.map(m=>m[3]),...Object.keys(P.assets).filter(P.permitted).map(t=>({[t]:100}))]){
    const b={...book,w};
    for(const id of Object.keys(S.presets)){
      const r=S.calculate(b,S.preset(b,id));
      for(const parts of [r.rows,r.sectors]){
        approx(P.sum(parts.map(x=>x.delta)),r.delta);
        approx(P.sum(parts.map(x=>x.end)),r.end);
        approx(P.sum(parts.map(x=>x.base)),b.amount);
      }
      assert(!r.edited);
    }
  }
});
test('monthly endpoints, reciprocal FX and price-only event defaults',()=>{
  const cases=[['crisis',-24.4,-11.2],['brexit',.3,-8],['covid',-19.4,-5.7],['rebound',36.1,8],['inflation',-23.9,-17.3]];
  for (const [id,eq,fx] of cases){
    const s=S.preset(book,id);
    assert.equal(s.fx.USD,fx);
    assert.equal(s.fx.EUR,0);
    assert.equal(s.prices.XLK,eq);
    const r=S.calculate(book,s);
    approx(r.end,1000+(4500/(1+fx/100)+4500)*(1+eq/100));
  }
  assert.throws(()=>S.historical('crisis',{monthly:{}}));
});
