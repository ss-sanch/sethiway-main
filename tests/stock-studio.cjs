const assert=require('node:assert/strict');
const {dcf,reverse,metrics,median,change,comparable}=require('../stock-calculations.js');
const near=(x,y)=>assert.ok(Math.abs(x-y)<1e-7,[x,y]);
const model={years:1,rate:10,growth:10,method:'exit',multiple:10,terminal:0};
near(dcf(2,model).price,22);
near(dcf(2,{...model,method:'perpetuity'}).price,22);
for(const method of ['exit','perpetuity'])for(const years of [1,5,15])for(const growth of [-22,0,34]){
    const m={...model,method,years,growth,terminal:2};
    near(reverse(2,m,dcf(2,m).price),growth);
}
assert.equal(dcf(2,{...model,method:'perpetuity',terminal:10}),null);
assert.equal(dcf(2,{...model,years:Infinity}),null);
assert.equal(reverse(0,model,30),null);
assert.equal(reverse(1,model,90000),null);
assert.equal(median([20,null,3,8,18]),13);
assert.equal(change(90,0),null);
assert.equal(change(30,25,true),5);
assert.equal(comparable([{end:'2024-09-30'}],{end:'2025-12-31'}),undefined);
const r=metrics({debt:40,cash:52,ocf:100,capex:-10,net:12,shares:30,revenue:200});
assert.equal(r.netDebt,-12);
assert.equal(r.fcf,90);
assert.equal(r.net_margin,6);
assert.equal(r.cashMargin,45);
assert.equal(r.fcfShare,3);
assert.equal(metrics({debt:20}).netDebt,null);
assert.equal(metrics({ocf:55}).fcf,null);
console.log('SethiStock calculations passed');
