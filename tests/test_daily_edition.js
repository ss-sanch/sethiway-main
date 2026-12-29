'use strict';
const assert=require('node:assert/strict');
const E=require('../markets/edition.js');
const e=require('../markets/2026-12-29.json');
const now=Date.parse('2026-12-29T20:00:00Z');
for(const mutate of [
    d=>d.day='2026-12-28',
    d=>d.sources.fx.date='2026-12-23',
    d=>d.sources.fx.url='javascript:void(0)',
    d=>d.sources.gold.date='2026-12-30',
    d=>d.topics.Macro.pop(),
    d=>d.topics.Rates[0].advanced=d.topics.Rates[0].standard,
    d=>d.topics.FX[0].standard.options.fill('duplicate'),
    d=>d.cutoff='2026-12-29T21:45:00Z',
]){
    const d=structuredClone(e);
    mutate(d);
    assert.throws(()=>E.validate(d,e.day,now));
}
assert.equal(E.day(Date.parse('2027-03-28T22:59:59Z')),'2027-03-28');
assert.equal(E.day(Date.parse('2027-03-28T23:00:00Z')),'2027-03-29');
assert.equal(E.day(Date.parse('2027-10-31T23:59:59Z')),'2027-10-31');
assert.equal(E.offset('2026-12-31',1),'2027-01-01');
const weekend={...e,day:'2027-01-02',cutoff:'2027-01-01T22:15:00Z'};
assert.throws(()=>E.validate(weekend,weekend.day,Date.parse(weekend.cutoff)));
E.validate({...weekend,mode:'weekend'},weekend.day,Date.parse(weekend.cutoff));
const check=(t,i,num,dp=0,l='advanced')=>{
    const correct=e.topics[t][i][l].options[0].replaceAll(',','').replaceAll('−','-');
    assert(correct.includes(num.toFixed(dp)),correct+' != '+num.toFixed(dp));
};
check('Equities',0,(2.3+3)/2-.2,2);
check('Equities',1,100*(59-188)/(59+188));
check('Rates',0,(4.985-4.971)*100,1);
check('Rates',1,300000*(.074-.072));
check('Rates',2,44*(.582-.505),2);
check('FX',0,(1.0662-1.0677)*10000);
check('FX',1,1.0662/.83415,4);
check('FX',1,10000*.83415,2,'standard');
check('FX',2,1e6*1.0662/173.57);
check('FX',2,173570/173.57,0,'standard');
check('Commodities',0,3600/.9875);
check('Commodities',1,100*(3.393-3.318)/3.393,2);
check('Commodities',2,4.708-3.318,2,'standard');
check('Commodities',2,7.8-.6,1);
check('Macro',0,100*(1.019/1.037-1),2);
check('Macro',1,25+3);
check('Macro',2,100*(106.5/97.2-1),2);
console.log('17 answer calculations, invalid data, holidays, BST and year-end passed');

