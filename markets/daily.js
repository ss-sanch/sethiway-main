(() => {
    'use strict';
    const E=window.MarketEdition;
    const root=document.getElementById('daily');
    const cards=[...document.querySelectorAll('[data-daily-card]')];
    const prefix='sethiway.daily.v1.';
    const memory=new Map();
    let volatile=false;
    const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const nice=(d,options={day:'numeric',month:'short'})=>new Date(d+'T12:00:00Z').toLocaleDateString('en-GB',{timeZone:'Europe/London',...options});
    const longDate=d=>nice(d,{weekday:'short',day:'numeric',month:'long',year:'numeric'});
    const cut=e=>nice(E.day(new Date(e.cutoff)))+' · '+new Date(e.cutoff).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit',timeZone:'Europe/London',timeZoneName:'short'});
    const key=d=>prefix+d;
    function read(k) {
        let v;
        try { v=memory.get(k)??localStorage.getItem(k); } catch {volatile=true;}
        try {return JSON.parse(v);} catch {return null;}
    }
    function save(k,value) {
        const text=JSON.stringify(value);
        try {localStorage.setItem(k,text);memory.delete(k);}
        catch {volatile=true;memory.set(k,text);}
    }
    function record(d) {
        const r=read(key(d));
        if (r?.day!==d || !Array.isArray(r.picks) || r.picks.length>5 ||
            !r.picks.every(n=>Number.isInteger(n)&&n>=0&&n<4) ||
            !Number.isInteger(r.score) || r.score<0 || r.score>r.picks.length ||
            !Number.isInteger(r.step) || r.step<0 || r.step>r.picks.length || r.picks.length-r.step>1 ||
            !E.levels.includes(r.level) || !Array.isArray(r.focus)) return null;
        return r;
    }
    function history() {
        const dates=new Set(memory.keys());
        try {for(let i=0;i<localStorage.length;i++) {
            const k=localStorage.key(i);
            if(k?.startsWith(prefix)) dates.add(k);
        }} catch {volatile=true;}
        return [...dates].map(k=>k.slice(prefix.length)).filter(d=>E.validDay(d)&&d<=E.day()).sort()
            .map(record).filter(r=>r?.picks.length===5 && Number.isInteger(r.localDay) &&
                Math.abs(Date.parse(r.day)/86400000-r.localDay)<=1);
    }
    const prefKey=prefix+'preferences';
    const preferences=()=>E.preferences(read(prefKey));
    let current=E.day(), edition, archive, loading=false, practice=null, generation=0;
    let lastCheck=0, lastBadge='';
    const isOpen=()=>root && location.hash==='#daily';
    const run=()=>practice || record(current);
    const playing=()=>practice && practice.day!==current ? archive : edition;
    const practiceLabel=()=>practice?.day===current?'Practice':'Archive practice';
    const mode=e=>({daily:'Daily edition',weekend:'Weekend recap',holiday:'Holiday recap'})[e.mode];
    const progress=finished=>window.dispatchEvent(new CustomEvent('markets:progress',{detail:{finished}}));
    const localDay=()=>{const d=new Date();return Date.UTC(d.getFullYear(),d.getMonth(),d.getDate())/86400000;};
    function stats(){
        const h=history(), days=new Set(h.map(r=>r.day));
        let streak=0;
        for(let d=days.has(current)?current:E.offset(current,-1);days.has(d);d=E.offset(d,-1)) streak++;
        const average=h.length?Math.round(h.reduce((n,r)=>n+r.score,0)*20/h.length)+'%':'—';
        return {streak,average,h};
    }
    const icon=(name,size=20)=>`<svg aria-hidden="true" viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="${{
        Equities:'M3 4v16h18M6 15l5-6 4 3 6-8M16 4h5v5',Rates:'M3 9l9-6 9 6H3m3 3v5m6-5v5m6-5v5M3 20h18',
        FX:'M3 8h18l-4-4M21 16H3l4 4',Commodities:'M12 2C9 7 5 10 5 14a7 7 0 0 0 14 0c0-4-4-8-7-12ZM9 14q0 3 3 3',
        Macro:'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M3 12h18M12 3q-8 9 0 18 8-9 0-18',
        General:'M3 5h7v6H3zM14 5h7v6h-7zM3 15h7v5H3zM14 15h7v5h-7z',
        paper:'M6 5V3h15v16a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8h4v11a2 2 0 0 1-2 2M10 7h7v4h-7zM10 15h7',
        arrow:'M4 12h16m-6-6 6 6-6 6',back:'M20 12H4m6-6-6 6 6 6',tick:'M4 13l5 5L20 6',wrong:'M6 6l12 12M6 18 18 6',
        link:'M8 16 20 4m-9 0h9v9M6 6H3v15h15v-3',clock:'M12 3a9 9 0 1 0 .001 0ZM12 7v5l4 2',
        bolt:'M14 2 4 14h7l-1 8 10-12h-7z',copy:'M8 8h12v13H8zM4 16H3V3h12v1'
    }[name]}"/></svg>`;
    const btn=(action,label,cls='',step=null)=>`<button type="button" class="dm-btn ${cls}" data-dm="${action}"${step===null?'':` data-step="${step}"`}>${label}</button>`;
    function badges(){
        const badge=document.getElementById('home-quiz-run');
        if(badge) badge.textContent=stats().streak+' day quiz streak on this browser';
        const r=record(current), n=r?.picks.length||0;
        const status=n===5?`${r.score}/5 correct · 10 XP earned`:r?`${n} of 5 answered · ${r.level}`:edition?'5 questions · 2 min · +10 XP':loading?'5 questions · 2 min':'Edition pending';
        const label=r?.step===5?'Recap':r?'Resume':!edition&&!loading?'Check edition':'Play now';
        const next=`<a class="dm-strap" href="sethigames.html#daily"><span class="dm-mark">${icon('paper',25)}</span><span class="dm-info"><strong>Daily Markets</strong><small>${nice(current)} · ${status}</small></span><span class="dm-go">${label} ${icon('arrow',17)}</span></a>`;
        const spot=document.querySelector('.dm-spot');
        if (spot) {
            spot.querySelector('.dm-spot-date').textContent='SethiGames   /   '+longDate(current);
            spot.querySelector('p').textContent=n===5?status:r?status:'Five questions on the stories moving markets.';
            spot.querySelector('a').textContent=label+' →';
            spot.querySelectorAll('i').forEach((item,i)=>item.classList.toggle('done',i<n));
        }
        if (lastBadge!==next) {
            cards.forEach(c=>{
                const focused=c.contains(document.activeElement);
                c.innerHTML=next;
                if(focused) c.querySelector('a').focus({preventScroll:true});
            });
            lastBadge=next;
        }
    }
    async function load(d) {
        const controller=new AbortController();
        const timeout=setTimeout(()=>controller.abort(),7500);
        try {
            const res=await fetch('markets/'+d+'.json',{signal:controller.signal,cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer'});
            if (!res.ok) throw Error('missing');
            const data=await res.text();
            if (data.length>110000) throw Error('oversized');
            return E.validate(JSON.parse(data),d);
        } finally {clearTimeout(timeout);}
    }
    async function update(force=false){
        const d=E.day();
        if (current!==d) {
            current=d; generation++; edition=archive=practice=null; loading=false; lastCheck=0;
            progress(false);
        }
        if (loading || edition || (!force && Date.now()-lastCheck<120000)) return;
        const id=++generation;
        loading=true; lastCheck=Date.now();
        if(!practice) draw();
        let next, previous;
        try {next=await load(d);}
        catch {
            if(root && !archive) {
                try {previous=await load(E.offset(d,-1));}
                catch { /* A missing edition never inherits another date. */ }
            }
        }
        if(generation!==id || current!==E.day()) return;
        loading=false; edition=next; archive=previous||archive;
        if (!practice) draw(); else badges();
    }
    // Resolve one action against the latest stored state. Web Locks serialise tabs.
    function act(fn){
        if (E.day()!==current) return update(true);
        if (navigator.locks?.request) {
            const date=current;
            return navigator.locks.request('sw-daily-'+date,()=>date===E.day() && date===current ? fn() : update(true));
        }
        return fn();
    }
    function start(){
        const e=playing();
        if (!e || (!practice && record(current))) return draw(true);
        const r={...preferences(),day:e.day,cutoff:e.cutoff,picks:[],step:0,score:0};
        if (practice) practice=r;
        else save(key(current),r);
        draw(true);
    }
    function choose(n,index,version){
        const r=run(),e=playing();
        if (!r || !e || e.cutoff!==version || E.day()!==current || r.step!==index || index!==r.picks.length || index>=5) return draw();
        const item=E.build(e,r)[index];
        r.picks.push(n);
        if(n===item.correct) r.score++;
        const finished=r.picks.length===5;
        if(finished) r.localDay=localDay();
        if (!practice) {
            save(key(current),r);
            if(finished) progress(true);
        }
        draw(true);
    }
    function advance(index){
        const r=run();
        if(r && r.step===index && r.picks.length===index+1 && index<5) {
            r.step++;
            if(!practice) save(key(current),r);
        }
        draw(true);
    }

    function art(){
        return `<svg class="dm-art" viewBox="0 0 390 230" aria-hidden="true">
          <defs>
           <radialGradient id="orb" cx=".3" cy=".2" r=".84"><stop stop-color="#997eff"/><stop offset=".55" stop-color="#6847f5"/><stop offset="1" stop-color="#272090"/></radialGradient>
           <linearGradient id="light" x2="0" y2="1"><stop stop-color="#acfbee"/><stop offset="1" stop-color="#55cee2"/></linearGradient>
          </defs>
          <g fill="none" stroke="#bbb2ff" opacity=".55"><ellipse cx="205" cy="119" rx="175" ry="63" transform="rotate(-17 205 119)"/><circle cx="205" cy="114" r="108" stroke-dasharray="2 6"/></g>
          <circle cx="205" cy="114" r="94" fill="url(#orb)" stroke="#ccbfff" stroke-width="1.6"/>
          <g stroke="#dfd9ff" opacity=".4" fill="none" transform="rotate(-19 205 114)">
            <ellipse cx="205" cy="114" rx="46" ry="94"/><ellipse cx="205" cy="114" rx="80" ry="94"/>
            <path d="M111 114h188M205 20v188M119 77Q205 56 291 77M119 151Q205 172 291 151M145 42Q205 29 265 42M145 186Q205 199 265 186"/></g>
          <g fill="#bdb0ff" opacity=".75" transform="rotate(-10 205 114)">
            <path d="M130 69l21-19 20 3 12-10 20 5-6 14-14 2-5 10-17 6-3 12-9 3 2 8 19 11 4 14-25-17-10-21zM175 119l15 1 22 16-5 14-10 4-12 27-8-7 1-26-10-14zM222 91l15-11-7-12 10-8-2-7 11-8 18 11 5 13 14 12-5 9-20 6-13-9-6 9 19 6 9 14-15 34-14 4-6-27-19-5-4-16z"/></g>
          <g transform="translate(54,38) rotate(-8 80 81)"><rect y="20" width="138" height="111" rx="13" fill="#17104d" opacity=".34"/>
            <rect y="14" width="138" height="111" rx="13" fill="#f7faff" stroke="#dedbff" stroke-width="3"/>
            <rect x="12" y="26" width="114" height="19" rx="4" fill="#272361"/>
            <text x="69" y="40" text-anchor="middle" font-size="12" font-weight="900" fill="#fff" letter-spacing="3">MARKETS</text>
            <rect x="12" y="55" width="59" height="42" rx="4" fill="#dcd6ff"/>
            <path d="m18 87 12-13 10 7 11-17 13 6" stroke="#673ce4" stroke-linecap="round" fill="none" stroke-width="4"/>
            <path d="M82 57h39M82 68h33M82 80h39M82 92h28M15 109h106" stroke="#9b9ac0" stroke-width="5" stroke-linecap="round"/>
          </g>
          <g transform="translate(220 88) scale(.72)"><use href="#pip"/></g>
          <path d="M49 47v24M37 59h24M318 36v20M308 46h20M199 183v14M192 190h14" stroke="#fff3a9" stroke-linecap="round" stroke-width="4"/>
          <circle cx="81" cy="194" r="6" fill="url(#light)"/><circle cx="346" cy="77" r="6" fill="#ffce63"/>
        </svg>`;
    }
    function intro(e) {
        const p=preferences(), {streak,average,h}=stats();
        const topics=['General',...E.topics].map(t=>{
            const on=t==='General'?!p.focus.length:p.focus.includes(t);
            return `<button type="button" aria-pressed="${on}" data-topic="${t}">${icon(t,17)}${t}</button>`;
        }).join('');
        const levels=E.levels.map(l=>`<button type="button" data-level="${l}" aria-pressed="${p.level===l}">${l==='standard'?'Standard':'Advanced'}</button>`).join('');
        return `<header class="dm-hero"><div>
            <div class="dm-issue"><i></i>${practice?practiceLabel():mode(e)} &nbsp; / &nbsp; ${longDate(e.day)}</div>
            <h2 tabindex="-1">Daily <span>Markets</span></h2>
            <p>Five questions on the stories moving markets.</p>
            <div class="dm-perks"><span>${icon('clock',17)} 2 min</span><span>${icon('bolt',17)} ${practice?'No XP':'+10 XP'}</span></div>
            </div>${art()}</header>
            <div class="dm-columns">
             <section class="dm-box dm-settings">
              <div class="dm-line"><h3>Choose your mix</h3><div class="dm-switch" role="group" aria-label="Difficulty">${levels}</div></div>
              <div class="dm-choices" role="group" aria-label="Market focus">${topics}</div>
              <p class="dm-soft">${!p.focus.length?'One question from each market.':p.focus.length===1?'Three on '+p.focus[0]+', plus two other markets.':'Five questions across your chosen markets.'} ${p.level==='advanced'?'Includes calculations and trade analysis.':'Focus on the headlines and what they mean.'}</p>
              ${btn('start',(practice?'Start practice ':'Start today’s quiz ')+icon('arrow'),'dm-primary')}
             </section>
             <aside class="dm-box dm-stats">
              <h3>My daily record</h3><div class="dm-numbers"><div><b>${streak}</b>Quiz streak</div><div><b>${h.length}</b>Played</div><div><b>${average}</b>Accuracy</div></div>
              <div class="dm-week">${Array.from({length:7},(_,i)=>{
                const d=E.offset(current,i-6),r=h.find(v=>v.day===d);
                return `<span class="${r?'played':i===6?'today':''}" title="${nice(d)} · ${r?r.score+'/5':'No score'}">${nice(d,{weekday:'short'})}<b>${r?r.score+'/5':+d.slice(-2)}</b></span>`;
              }).join('')}</div>
             </aside>
            </div>
            <div class="dm-note">News cut-off &nbsp;${cut(e)} &nbsp;·&nbsp; New edition at midnight UK time. One scored round per day on this browser.</div>`;
    }
    function report(e,item){
        const s=item.story;
        return `<div class="dm-data">${Object.entries(s.figures).map(([k,v])=>`<span>${esc(k)}<b>${esc(v)}</b></span>`).join('')}</div>
            <p class="dm-why">${esc(item.q.why)}</p>
            <div class="dm-sources">${s.sources.map(k=>{const src=e.sources[k];return `<a target="_blank" rel="noopener noreferrer" href="${esc(src.url)}">${esc(src.name)} · ${nice(src.date)} ${icon('link',13)}</a>`;}).join('')}</div>`;
    }
    function dots(r,list){
        return `<div class="dm-dots" aria-hidden="true">${list.map((item,i)=>`<i class="${i<r.picks.length?r.picks[i]===item.correct?'dm-yes':'dm-no':r.step===i?'dm-now':''}"></i>`).join('')}</div>`;
    }
    function question(e,r,list) {
        const i=r.step,item=list[i],answered=i<r.picks.length,n=r.picks[i],ok=item.correct===n;
        return `<div class="dm-line dm-roundtop"><strong>Daily Markets</strong><span>${nice(e.day)} · ${r.level==='advanced'?'Advanced':'Standard'} · ${i+1} / 5</span></div>
            ${dots(r,list)}
            <div class="dm-playing ${answered?'reveal':''}"><section class="dm-box dm-ask">
            <div class="dm-kicker">${icon(item.topic)}${item.topic} <span> / </span> ${esc(item.story.name)}</div>
            <h2 tabindex="-1">${esc(item.q.prompt)}</h2><p class="dm-soft">${esc(item.story.asof)}</p>
            <div class="dm-options">${item.answers.map((a,j)=>{
                const mark=answered&&j===item.correct?'tick':answered&&n===j?'wrong':'';
                return `<button data-answer="${j}" data-index="${i}" data-version="${e.cutoff}" ${answered?'disabled':''} class="${mark}"><span>${'ABCD'[j]}</span>${esc(a)}${mark?icon(mark):''}</button>`;
            }).join('')}</div>
            ${!answered?`<p class="dm-keys">Choose an answer to reveal the story &nbsp; · &nbsp; A–D or 1–4</p>`:''}
            </section>
            ${answered?`<aside class="dm-box dm-report" tabindex="-1" role="status">
                <div class="dm-verdict ${ok?'win':'miss'}">${icon(ok?'tick':'wrong')} ${ok?'Correct':'Not quite'} · ${r.score} / ${r.picks.length} so far</div>
                <h3>${esc(item.story.headline)}</h3>${report(e,item)}
                ${btn('next', (i===4?'See my recap':'Next question')+' '+icon('arrow'),'dm-primary',i)}
                </aside>`:''}</div>`;
    }

    function recap(e,r,list){
        const h=stats();
        return `<section class="dm-finish">
           <div class="dm-ring" style="--value:${r.score*20}%"><strong>${r.score}<small>/5</small></strong></div>
           <div><div class="dm-issue">${longDate(e.day)} · ${r.level}</div>
           <h2 tabindex="-1">${['A day to review','Keep at it','Getting there','Good read','Sharp calls','A perfect five'][r.score]}</h2>
           <p>${practice?practiceLabel()+' · No XP':`+10 XP · ${h.streak} day quiz streak · ${h.average} overall accuracy`}</p></div>
           ${!practice?btn('share',icon('copy',17)+' Copy score','dm-copy'):''}
        </section><div role="status" id="dm-copy-result"></div>
        ${practice?'':btn('rewards','View streak rewards '+icon('arrow',16),'dm-milestones')}
        <div class="dm-line dm-review-head"><h3>Your market recap</h3><span>${5-r.score} to review</span></div>
        ${list.map((item,i)=>{
            const ok=r.picks[i]===item.correct;
            return `<details class="dm-box dm-review"><summary><span class="${ok?'win':'miss'}">${icon(ok?'tick':'wrong')}</span>
              <span><small>${item.topic} · ${esc(item.story.asof)}</small><strong>${esc(item.story.headline)}</strong></span></summary>
              <section><p>${esc(item.q.prompt)}</p>
              ${!ok?`<p class="dm-soft">You chose ${esc(item.answers[r.picks[i]])}</p>`:''}
              <p class="win">Correct answer · ${esc(item.answers[item.correct])}</p>
              ${report(e,item)}</section></details>`;
        }).join('')}
        ${practice?btn('exit','Return to Daily Markets','dm-primary'):btn('extra','Try another mix · Practice only','dm-primary')}
        <div class="dm-note">${practice?'Practice leaves your daily score unchanged.':'Your next round unlocks at midnight UK time. Daily XP counts towards personal rewards only.'}</div>`;
    }
    function draw(focus=false){
        badges();
        if(!isOpen()) return;
        const r=run(), e=playing();
        let view;
        if(!e) {
            view=`<section class="dm-box dm-wait" role="status"><h2 tabindex="-1">${loading?'Checking the edition…':'Today’s edition is pending'}</h2>
              <p>${longDate(current)} · ${loading?'Looking for the latest verified round.':'We couldn’t load a verified set for this date. Try again in a few minutes.'}</p>
              ${loading?'':btn('retry','Check again','dm-primary')+(archive?btn('practice','Practise '+longDate(archive.day)+' · No XP'):'')}</section>`;
        } else if(!r || practice?.setup) view=intro(e);
        else if(r.cutoff!==e.cutoff) view='<section class="dm-box">This edition has changed. Your saved score is safe. A fresh round opens tomorrow.</section>';
        else {
            const list=E.build(e,r);
            const marks=list.filter((x,i)=>x.correct===r.picks[i]).length;
            if(marks!==r.score) view='<section class="dm-box">Unable to verify this attempt. Your next round opens tomorrow.</section>';
            else view=(r.step===5?recap:question)(e,r,list);
        }
        root.innerHTML=`<div class="dm-shell ${r&&!r.setup?'dm-round':''}">
          <div class="dm-bar"><a href="#games">${icon('back',16)} All games</a>
          ${practice?btn('exit',practiceLabel()+' · Leave'):r&&e?`<span>Cut-off · ${cut(e)}</span>`:''}</div>
          ${volatile?'<p class="dm-warn" role="alert">Storage unavailable. Progress lasts for this visit only.</p>':''}
          ${view}</div>`;
        if(focus) {
            const target=root.querySelector('.dm-report, h2');
            target?.focus({preventScroll:true});
            if(target) {
                const rect=target.getBoundingClientRect();
                if (target.matches('.dm-report') && innerWidth<=760 && rect.bottom>innerHeight) {
                    target.scrollIntoView({block:'start'});
                } else if (!target.matches('.dm-report') || rect.top<40) window.scrollTo(0,0);
            }
        }
    }
    async function share(){
        const r=run();
        if(!r||r.step!==5||practice) return;
        const line=E.build(edition,r).map((item,i)=>item.correct===r.picks[i]?'🟩':'⬜').join('');
        const s=`SethiGames · Daily Markets · ${longDate(current)}\n${line}  ${r.score}/5 · ${r.level} · ${r.focus.join(' + ')||'General'}`;
        const result=document.getElementById('dm-copy-result');
        try {await navigator.clipboard.writeText(s);result.textContent='Score copied without spoilers.';}
        catch {result.textContent=s;}
    }
    root?.addEventListener('click',event=>{
        const el=event.target.closest('button');
        if(!el || el.disabled) return;
        const a=el.dataset;
        if(a.topic || a.level) {
            const p=preferences();
            if(a.level) p.level=a.level;
            else p.focus=a.topic==='General'?[]:p.focus.includes(a.topic)?p.focus.filter(t=>t!==a.topic):[...p.focus,a.topic];
            save(prefKey,p);
            draw();
            root.querySelector(a.level?`[data-level="${a.level}"]`:`[data-topic="${a.topic}"]`)?.focus({preventScroll:true});
        } else if (a.answer!==undefined) act(()=>choose(+a.answer,+a.index,a.version));
        else if(a.dm==='next') {
            const index=+el.dataset.step;
            act(()=>advance(index));
        } else if(a.dm==='retry') update(true);
        else if(a.dm==='start') act(()=>start());
        else if(a.dm==='practice' || a.dm==='extra') {
            practice={day:a.dm==='extra'?current:archive.day,setup:true};
            draw(true);
        }
        else if(a.dm==='exit'){practice=null;draw(true);}
        else if(a.dm==='share') share();
    });
    document.addEventListener('keydown',event=>{
        if(!isOpen() || event.repeat || event.ctrlKey||event.altKey||event.metaKey||document.querySelector('dialog[open],:popover-open')
            || event.target.closest('input,select,textarea,[contenteditable]')) return;
        const i='abcd1234'.indexOf(event.key.toLowerCase());
        let el;
        if(i>=0 && event.key.length===1) el=root.querySelector(`[data-answer="${i%4}"]:not(:disabled)`);
        else if(event.key==='Enter'&&!event.target.closest('button,a,summary')) el=root.querySelector('[data-dm="next"]');
        if(el){event.preventDefault();el.click();}
    });
    window.addEventListener('storage',event=>{
        if(event.key===null||event.key?.startsWith(prefix)){progress(false);draw();}
    });
    function check() {
        if (document.visibilityState!=='hidden' && (E.day()!==current || !edition)) update();
    }
    window.addEventListener('pageshow',event=>{check();if(event.persisted){progress(false);draw();}else badges();});
    document.addEventListener('visibilitychange',check);
    window.addEventListener('online',()=>update(true));
    setInterval(check,15000);
    window.DailyMarkets={open(){check();draw();},awards:()=>history().map(r=>r.localDay)};
    update();
})();
