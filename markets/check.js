'use strict';
// node markets/check.js markets/YYYY-MM-DD.json [markets/previous.json ...]
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const E=require('./edition.js');
const [file,...earlier]=process.argv.slice(2);
const read=f=>JSON.parse(fs.readFileSync(f,'utf8'));
const e=E.validate(read(file),path.basename(file,'.json'));
const stories=data=>E.topics.flatMap(t=>data.topics[t]);
const clean=s=>s.toLowerCase().replace(/[\d.,]+/g,'#').replace(/\s+/g,' ').trim();
const questions=data=>stories(data).flatMap(s=>E.levels.map(l=>clean(s[l].prompt)));
const old=new Set(earlier.flatMap(f=>questions(read(f))));
assert(!questions(e).some(q=>old.has(q)), 'A prompt repeats an earlier edition');
for (const f of earlier) {
    const prev=read(f);
    const oldLeads=E.topics.map(t=>prev.topics[t][0].headline);
    assert(E.topics.every(t=>!oldLeads.includes(e.topics[t][0].headline)), 'Repeated lead');
    assert(prev.day<e.day,'compare only with past editions');
}
for (let mask=0;mask<32;mask++) for (const level of E.levels) {
    const focus=E.topics.filter((_,i)=>mask&(1<<i));
    const a=E.build(e,{focus,level});
    assert.deepEqual(E.build(e,{focus:focus.slice().reverse(),level}),a);
    assert.equal(new Set(a.map(x=>x.q.prompt)).size,5);
    assert.equal(a.length,5);
    assert(a.every(x=>x.answers[x.correct]===x.q.options[0]));
    if(!focus.length) assert.equal(new Set(a.map(x=>x.topic)).size,5);
    if(focus.length===1) assert.equal(a.filter(x=>x.topic===focus[0]).length,3);
    if(focus.length>1) assert(a.every(x=>focus.includes(x.topic)) && focus.every(t=>a.some(x=>x.topic===t)));
}
console.log(e.day,'· 30 questions, 64 topic/level combinations and source dates passed. Check facts and calculations separately.');
