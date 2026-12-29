'use strict';
const assert=require('node:assert/strict');
const {calculate,prizes}=require('../streaks.js');
const start=Date.UTC(2026,11,29)/86400000;
const log=n=>new Map(Array.from({length:n},(_,i)=>[start+i,10]));
const first=calculate(log(1),start);
assert.equal(first.timers[2],1);
assert.equal(first.streak,1);
const boosted=calculate(log(2),start+1,{[start]:2,[start+1]:2});
assert.equal(boosted.bonus,10);
assert.equal(boosted.timers[2],0);
assert.equal(boosted.daily.get(start+1),10);
assert.equal(calculate(log(4),start+5).streak,0);
assert.equal(calculate(log(5),start+5).freezes,1);
const saved=calculate(log(5),start+6);
assert.equal(saved.streak,5);
assert.equal(saved.freezes,0);
assert(saved.frozen.has(start+5));
assert(!saved.daily.has(start+5));
const continued=log(5).set(start+6,30);
assert.equal(calculate(continued,start+6).streak,6);
const broken=calculate(continued,start+8);
assert.equal(broken.streak,0);
assert.equal(broken.best,6);
const reearned=calculate(new Map([...continued,...Array.from({length:5},(_,i)=>[start+8+i,10])]),start+12);
assert.equal(reearned.streak,5);
assert.equal(reearned.freezes,0);
assert.equal(reearned.timers[2],1);
for(const p of prizes) {
    const s=calculate(log(p.days),start+p.days-1);
    assert.equal(s.best,p.days);
    assert.equal(s.streak,p.days);
    assert.equal(s.earned[p.days],start+p.days-1);
    for(const [earned,n] of [['double',2],['triple',3],['freeze',0]]){
        assert.equal(n?s.timers[n]:s.freezes,prizes.filter(x=>x.days<=p.days).reduce((a,x)=>a+(x[earned]||0),0));
    }
}
const triple=calculate(log(20).set(start+19,35),start+19,{[start+19]:3});
assert.equal(triple.bonus,70);
assert.equal(triple.daily.get(start+19),105);
assert.equal(triple.timers[3],0);
console.log('Nine milestones, token balances, replay, frozen days, restart, double and triple XP passed');
