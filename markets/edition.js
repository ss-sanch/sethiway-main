/* The browser and the edition editor use the same acceptance checks. */
((root) => {
    'use strict';
    const topics = ['Equities','Rates','FX','Commodities','Macro'];
    const levels = ['standard','advanced'];
    const london = new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/London',year:'numeric',month:'2-digit',day:'2-digit'});
    function day(when = new Date()) {
        return london.format(when).split('/').reverse().join('-');
    }
    const validDay = s => typeof s==='string' && /^\d{4}-\d\d-\d\d$/.test(s)
        && Number.isFinite(Date.parse(s)) && new Date(s).toISOString().startsWith(s);
    const offset = (date,n) => new Date(Date.parse(date)+n*86400000).toISOString().slice(0,10);
    const words = (s,max=380) => typeof s==='string' && s.trim().length>0 && s.length<=max;
    const check = (ok,msg) => {if (!ok) throw new Error('Daily Markets · '+msg);};
    function validate(e, date, now = Date.now()) {
        check(validDay(date) && e.day===date,'wrong edition');
        const stamp = Date.parse(e.cutoff);
        check(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(e.cutoff) && stamp<=now &&
            [date,offset(date,-1)].includes(day(stamp)), 'invalid or future cut-off');
        check(['daily','weekend','holiday'].includes(e.mode),'unknown edition type');
        if ([6,0].includes(new Date(date).getUTCDay())) check(e.mode!=='daily','weekend needs a recap');
        const all = new Set(), leads = new Set();
        for (const topic of topics) {
            const items = e.topics[topic];
            check(Array.isArray(items) && items.length===3,topic+' needs three stories');
            for (const [i,s] of items.entries()) {
                check(words(s.name,55) && words(s.asof,85) && words(s.headline,125),'missing story details');
                const metrics = Object.entries(s.figures);
                check(metrics.length>=1 && metrics.length<=3 && metrics.every(([k,v])=>words(k,34)&&words(v,32)),'invalid figures');
                check(Array.isArray(s.sources) && s.sources.length>0 && s.sources.length<=3,'missing source');
                for (const id of s.sources) {
                    const src=e.sources[id];
                    check(src && validDay(src.date) && src.date<=day(stamp) &&
                        src.date>=offset(date,e.mode==='daily'?-2:-5),'stale or future source');
                    const u = new URL(src.url);
                    check(words(src.name,65) && u.protocol==='https:' && !u.username && !u.password && words(src.url,700),'invalid source');
                    if (!i) leads.add(u.hostname);
                }
                for (const level of levels) {
                    const q=s[level];
                    check(words(q.prompt,290) && words(q.why,480) && !all.has(q.prompt),'empty or repeated question');
                    all.add(q.prompt);
                    check(Array.isArray(q.options) && q.options.length===4 && q.options.every(a=>words(a,130))
                        && new Set(q.options.map(a=>a.trim().toLowerCase())).size===4,'invalid options');
                }
            }
        }
        check(leads.size>=3,'check source variety');
        return e;
    }
    function preferences(p) {
        return {level:levels.includes(p?.level)?p.level:'standard',
            focus:topics.filter(t=>Array.isArray(p?.focus)&&p.focus.includes(t))};
    }
    // Stable order across pages, including after a reload midway through an answer.
    function shuffled(arr,key) {
        let state = 2166136261;
        for (const c of key) state=Math.imul(state^c.charCodeAt(0),16777619)>>>0;
        const a=arr.slice();
        for (let i=a.length-1;i>0;i--) {
            state=(Math.imul(state,1664525)+1013904223)>>>0;
            const j=state%(i+1);
            [a[i],a[j]]=[a[j],a[i]];
        }
        return a;
    }
    function build(e,p) {
        const {level,focus}=preferences(p);
        const preferred=focus.length?focus:topics;
        const order = shuffled(preferred,e.day+' focus');
        const other = shuffled(topics.filter(t=>!preferred.includes(t)),e.day+' extra');
        const plan=[];
        for (let i=0;plan.length<5;i++) {
            for (const t of order) {
                if (plan.length<5) plan.push([t,i]);
            }
            if (order.length===1 && i<2) plan.push([other[i],0]);
        }
        return plan.map(([topic,index])=>{
            const story=e.topics[topic][index], q=story[level];
            const answers=shuffled(q.options,e.day+q.prompt);
            return {topic,story,q,answers,correct:answers.indexOf(q.options[0])};
        });
    }
    const api={topics,levels,day,offset,validDay,validate,preferences,build};
    if (typeof module!=='undefined' && module.exports) module.exports=api;
    else root.MarketEdition=api;
})(globalThis);
