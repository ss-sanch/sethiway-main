'use strict';
// Stable lesson IDs are also used for resume, practice, XP and league credit.
window.createLearning = function ({$,games,guide,line,shuffle,confetti,today,complete,refresh}) {
    const courses = window.SethiCourses;
    const points = new Map([['mix',5],['review',5]]);
    const lessons = new Map(), bank = new Map();
    const tracks = courses.map((c,ci)=>c.units.flatMap((u,ui)=>u.lessons.map((l,i)=>{
        const entry = {...l,ci,ui,i,caseStudy:i===3};
        entry.keys = l.questions.map((q,j)=>{
            const key = l.id+'.'+j;
            bank.set(key,{...q,lesson:entry,key});
            return key;
        });
        lessons.set(l.id,entry);
        points.set('learn-'+l.id,entry.caseStudy?20:10);
        return entry;
    })));
    // Two original diagnostics per course, in rising difficulty. No XP or lesson credit.
    const test = [
        ['£800 comes in and £650 goes out. What is left?', '£150|£250|£1,450','£800 − £650 = £150.'],
        ['£100 earns 10% a year, compounded annually. What is the balance after two years?', '£121|£120|£110','£100 × 1.10 × 1.10 = £121.'],
        ['A share falls from £50 to £40. How big is the percentage fall?', '20%|10%|25%','Divide the £10 fall by the original £50.'],
        ['A share is quoted £6.20 bid and £6.30 ask. What price is offered to an immediate buyer?', '£6.30|£6.20|£6.25','The cheapest seller offers the ask of £6.30.'],
        ['Sales are £500 and direct costs are £350. What is gross margin?', '30%|70%|43%','£150 of gross profit divided by £500 is 30%.'],
        ['A customer settles an outstanding invoice. What changes immediately?', 'Cash rises and receivables fall|Revenue rises again|Cash and debt both rise','Collection converts a receivable into cash.'],
        ['Annual inflation falls from 6% to 2%. What has happened to average prices over the latest year?', 'Up 2%|Down 4%|Down 2%','A positive inflation rate still means higher prices.'],
        ['GBP/USD rises from 1.20 to 1.30. A UK business owes $1,300. How many pounds does it need now?', '£1,000|£1,690|£1,083.33','Divide $1,300 by 1.30 dollars per pound.'],
        ['A fund holds 30% in an asset that drops 20%. Everything else is flat. What is the fund loss?', '6%|10%|20%','30% × 20% = 6%.'],
        ['What does one-day 99% Value at Risk measure in a continuous loss model?', 'A loss threshold exceeded about 1% of days|The largest possible daily loss|Average loss on the worst 1% of days','The tail average is expected shortfall. VaR marks its boundary.'],
        ['Enterprise value is £70m. Debt is £25m and excess cash £5m. With no other claims, what is equity worth?', '£50m|£90m|£40m','£70m − £25m + £5m = £50m.'],
        ['Modified duration is 6. Yields rise 50 basis points. Estimate the bond price move.', 'Down 3%|Up 3%|Down 0.3%','−6 × 0.5 percentage points gives roughly −3%.']
    ].map(([title,s,why],i)=>({title,kind:'one',options:s.split('|'),why,key:'test'+i}));
    const levels=['Starter','Explorer','Analyst','Strategist','Specialist','Expert'];
    const storage='sethiway.paths.v1';
    function load() {
        try {
            const raw=JSON.parse(localStorage.getItem(storage)||'{}');
            if (raw && typeof raw==='object' && !Array.isArray(raw)) return raw;
        } catch { /* Continue in memory. */ }
        return {};
    }
    const record=x=>x && typeof x==='object' && !Array.isArray(x)?x:{};
    function read() {
        const s=load();
        s.ci=Number.isInteger(s.ci)&&courses[s.ci]?s.ci:0;
        s.best=record(s.best);
        s.saved=record(s.saved);
        s.misses=record(s.misses);
        s.entry=record(s.entry);
        const testResult=s.placed;
        if(!testResult || !tracks[testResult.ci]?.some?.(l=>l.id===testResult.id)
            || !Array.isArray(testResult.hits) || testResult.hits.length!==test.length ||
            !testResult.hits.every(h=>typeof h==='boolean')) delete s.placed;
        else s.placed.score=testResult.hits.filter(Boolean).length;
        return s;
    }
    let state=read();
    function save() {
        try {localStorage.setItem(storage,JSON.stringify(state));}
        catch {$('save-warning').textContent='Progress is only available in this tab while browser storage is unavailable.';}
    }
    const club=window.createGameClub({$,today,getState:()=>state,save,refresh});
    const done=l=>Number.isInteger(state.best[l.id]) && state.best[l.id]>=3 && state.best[l.id]<=5;
    const missed=()=>Object.keys(state.misses).filter(k=>bank.has(k));
    const path=tracks.flat();
    function unlocked(l) {
        const n=path.indexOf(l);
        return n===0 || done(l) || done(path[n-1]) || n<=Number(state.unlockedThrough||0);
    }
    function next(ci) {
        const track=tracks[ci];
        if(state.placed?.ci===ci && state.placed.fresh) {
            const placed=track.find(l=>l.id===state.placed.id);
            if(placed && !done(placed)) return placed;
        }
        const index=track.findIndex(l=>l.id===state.entry[ci]);
        return track.find(l=>unlocked(l)&&state.saved[l.id]) || track.slice(Math.max(0,index)).find(l=>!done(l)) || track.find(l=>!done(l));
    }
    const round=$('round');
    const go=slug=>{if(location.hash==='#'+slug) play(slug); else location.hash=slug;};
    const start=l=>go('learn-'+l.id);
    const escapeRound=()=>go('games');
    const scroll=id=>{$(id).focus({preventScroll:true});$(id).scrollIntoView({block:'start'});};
    function select(ci) {
        state.intro=true;
        state.ci=ci;
        save();
        refresh();
        window.scrollTo(0,0);
        $('begin').focus({preventScroll:true});
    }
    const icons={
        lock:'M5 10h14v11H5ZM8 10V7a4 4 0 0 1 8 0v3M12 14v3',
        wallet:'M20 7H5a2 2 0 0 1 0-4h12v4M3 5v13a2 2 0 0 0 2 2h15V7M20 11h-6v5h6',
        chart:games[1][3],shop:games[2][3],shield:games[3][3],
        globe:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM2 12h20M12 2Q3 12 12 22Q21 12 12 2',
        diamond:'M2 9l5-6h10l5 6-10 12ZM2 9h20M12 21 8 9l4-6 4 6Z',
        trophy:'M6 3h12v6a6 6 0 0 1-12 0ZM6 5H2q0 7 5 7M18 5h4q0 7-5 7M12 15v6M7 21h10',
        tick:'M4 12l5 5L20 6',play:'M7 4v16l12-8Z'
    };
    const icon=id=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[id]}"/></svg>`;
    const pill=(n,total)=>`<span class="xp-track"><i style="width:${Math.min(100,100*n/total)}%"></i></span>`;
    function draw(stats) {
        club.draw(stats);
        const ci=state.ci, course=courses[ci], track=tracks[ci], current=next(ci);
        const count=track.filter(done).length, intro=!state.intro;
        const blocked=!intro && current && !unlocked(current);
        const paused=current && state.saved[current.id];
        const first=state.placed?.ci===ci && !!state.placed.fresh;
        $('unit').textContent=intro?'6 COURSES  ·  72 LESSONS':first?`PLACEMENT  ·  ${state.placed.score} / 12  ·  ${levels[ci].toUpperCase()}`:`COURSE ${ci+1} OF 6  ·  ${levels[ci].toUpperCase()}`;
        $('mission').textContent=intro?'Find your level':course.title;
        $('pitch').textContent=intro?'Try 12 questions, from everyday money to bond prices. We’ll pick your starting lesson.':
            current?`${first?'Start here · ':''}Unit ${current.ui+1}  ·  ${current.title}  ·  ${points.get('learn-'+current.id)} XP`:'Course complete! Try a mixed round or pick another course.';
        $('begin').textContent=intro?(state.saved.place?'Resume test →':'Take the test →'):current?(paused?'Resume lesson →':'Start lesson →'):'Mixed practice →';
        if(blocked){
            $('pitch').textContent='Complete the previous course or take the placement test to skip ahead.';
            $('begin').textContent='Take the test →';
        }
        $('begin').onclick=()=>intro||blocked?go('place'):current?start(current):go('mix');
        $('skip-place').hidden=!intro&&!first;
        $('skip-place').textContent=intro?'Start from scratch':'View test results';
        $('skip-place').onclick=intro?()=>select(0):placementResults;
        const todayXP=stats.daily.get(today())||0;
        $('path-list').innerHTML=`<div class="daily"><h3>Daily goal</h3><b>${todayXP} / 30 XP ${todayXP>=30?'✓':''}</b></div>${pill(todayXP,30)}
          <h3>Courses</h3>${courses.map((c,i)=>`<button class="course-pick hue-${i}" data-course="${i}" aria-pressed="${i===ci}">
          <span>${icon(c.icon)}</span><strong>${c.title}<small>${levels[i]}</small></strong><b>${tracks[i].filter(done).length}/12</b></button>`).join('')}
          <button class="back" data-action="place">${state.saved.place?'Resume':state.placed?'Retake':'Take'} placement test →</button>`;
        $('map').className='hue-'+ci;
        $('map').innerHTML=`<div class="map-head"><div><div class="eyebrow">COURSE ${ci+1}  ·  ${levels[ci]}</div>
          <h2>${course.title}</h2></div><strong>${count} / 12</strong></div>
          <div class="small-goal">Daily goal · ${todayXP} / 30 XP ${pill(todayXP,30)}</div><label class="mobile-switch">Change course<select aria-label="Change course">${courses.map((c,i)=>`<option value="${i}" ${ci===i?'selected':''}>${c.title} · ${tracks[i].filter(done).length}/12</option>`).join('')}</select></label>
          ${course.units.map((u,ui)=>`<div class="unit-block unit-${ui}">
          <h3><span>Unit ${ui+1}</span> ${u.title}</h3>
          <div class="snake" data-row="${ui}">
            <svg class="trail" viewBox="0 0 400 100" preserveAspectRatio="none" aria-hidden="true"><path d="M50 30 C95 30 105 70 150 70 S205 30 250 30 S305 70 350 70"/></svg>
            ${track.slice(ui*4,ui*4+4).map(l=>{
                const progress=done(l)?'passed':l===current?'here':'';
                const id=ui*4+l.i+1;
                const locked=!unlocked(l);
                const label=locked?'Locked':state.saved[l.id]?'Resume':done(l)?`${state.best[l.id]}/5 best`:l===current?'Start':l.caseStudy?'Case study':`+${points.get('learn-'+l.id)} XP`;
                return `<button class="stop ${progress} ${l.caseStudy?'final-stop':''}" data-lesson="${l.id}" ${locked?'disabled':''} ${l===current?'aria-current="step"':''}>
                  <span class="medal">${locked?icon('lock'):done(l)?icon('tick'):l.caseStudy?icon('trophy'):l===current?icon('play'):id}</span>
                  <b>${l.title}</b><small>${label}</small></button>`;
            }).join('')}
          </div></div>`).join('')}
          <button class="back mobile-test" data-action="place">Placement test →</button>`;
        $('map').querySelector('select').onchange=e=>select(Number(e.target.value));
        $('drills').innerHTML=`<h3>Practice</h3>
            <button data-action="mix">${state.saved.mix?'Resume':'Start'} mixed practice <span>→</span></button>
            <button data-action="review" ${missed().length||state.saved.review?'':'disabled'}>${state.saved.review?'Resume review':'Review mistakes'} <span>${missed().length}</span></button>
            <p>${missed().length?'Missed questions stay here until you solve them in review.':'Five questions from your lessons. Missed questions will appear here.'}</p>`;
    }
    $('lobby').addEventListener('click',e=>{
        const btn=e.target.closest('button');
        if (!btn) return;
        const {action,course,lesson}=btn.dataset;
        if (course!==undefined) select(+course);
        if (lesson) start(lessons.get(lesson));
        if (action==='path'||action==='games') scroll(action==='path'?'map':'quick');
        else if (['mix','review','place'].includes(action)) go(action);
        else if (action) club.open(action);
    });

    // A consistent gap (both items missed) takes priority over isolated slips.
    function placementResults() {
        const {hits,score,ci,id}=state.placed;
        const l=lessons.get(id);
        $('club-title').textContent=`Your placement · ${score} / 12`;
        $('club-body').innerHTML=`<p>We suggest ${courses[ci].title}, unit ${l.ui+1}. Each pair of questions tests a course. Missing both puts that course first for practice if your score would take you past it.</p>
            ${courses.map((c,i)=>`<details class="test-detail"><summary>${c.title} · ${hits.slice(i*2,i*2+2).filter(Boolean).length}/2</summary>
            ${test.slice(i*2,i*2+2).map((q,j)=>`<p><b>${hits[i*2+j]?'Correct':'Review'} · ${q.title}</b></p><p>${q.why}</p>`).join('')}</details>`).join('')}`;
        $('club').showModal();
    }
    function placement(hits) {
        const score=hits.filter(Boolean).length;
        const gap=courses.findIndex((_,i)=>!hits[i*2]&&!hits[i*2+1]);
        const ci=Math.min(5,Math.floor(score/2),gap<0?5:gap);
        const unit=ci===5 && score===12 ? 2 : hits[ci*2] ? 1 : 0;
        return {ci,id:tracks[ci][unit*4].id,score,hits,fresh:true};
    }
    const handles=name=>['place','mix','review'].includes(name) || (name.startsWith('learn-')&&lessons.has(name.slice(6)));
    let session=null;
    function play(name) {
        const lesson=lessons.get(name.slice(6));
        const mode=lesson?lesson.id:name;
        if(lesson&&!unlocked(lesson)) {
            state.ci=lesson.ci;
            state.intro=true;
            return escapeRound();
        }
        if (lesson) {
            state.intro=true;
            state.ci=lesson.ci;
            if(state.placed) state.placed.fresh=false;
        }
        const stored=record(state.saved[mode]);
        let keys;
        if (lesson) keys=lesson.keys;
        else if(name==='place') keys=test.map(q=>q.key);
        else if (Array.isArray(stored.keys) && stored.keys.length && stored.keys.length<=5 && stored.keys.every(k=>bank.has(k))) keys=stored.keys;
        else if (name==='review') keys=missed().slice(0,5);
        else {
            const studied=[...lessons.values()].filter(done);
            const pool=studied.length?studied.flatMap(l=>l.keys):path.filter(unlocked).flatMap(l=>l.keys);
            keys=shuffle(pool).slice(0,5);
        }
        if (!keys.length) return escapeRound();
        const hits=Array.isArray(stored.hits) && stored.hits.length<keys.length && stored.hits.every(h=>typeof h==='boolean')?stored.hits:[];
        session={mode,name,lesson,keys,hits};
        state.saved[mode]={keys,hits};
        save();
        show();
    }
    function show() {
        const {mode,keys,hits}=session;
        const n=hits.length, placing=mode==='place';
        const q=placing?test[n]:bank.get(keys[n]);
        const l=q.lesson;
        const stage=placing?'Placement test':mode==='mix'?'Mixed practice':mode==='review'?'Mistake review':l.title;
        const data=l?.exhibit;
        const visual=!data?'':Array.isArray(data)?line(data):`<div class="exhibit">${data.split('|').map((s,i)=>i?`<span>${s}</span>`:`<b>${s}</b>`).join('')}</div>`;
        const instructions={one:'Choose one answer',two:'Choose two answers',order:'Tap each item in order',number:'Enter a number'};
        const choices=shuffle(q.options||[]);
        if (q.kind==='order'&&choices.every((v,i)=>v===q.options[i])) choices.push(choices.shift());
        const money=['£','$'].includes(q.unit);
        round.innerHTML=`<div class="round-top"><button class="back">← Map</button><strong>${stage}</strong><span>${n+1} / ${keys.length}</span></div>
          <div class="steps" title="${placing?'Placement test':'Get at least half right to earn XP'}">${keys.map((_,i)=>`<i class="${i<n?(hits[i]?'correct-step':'missed-step'):i===n?'lit':''}"></i>`).join('')}</div>
          <div class="question-mode">${guide(n%2?'mint':'pip')}<div><div class="eyebrow">${placing?levels[Math.floor(n/2)]:l.caseStudy?'CASE STUDY · '+l.title:courses[l.ci].title}</div>
          <p>${instructions[q.kind]}</p></div>${placing?'':'<button id="hint" class="back" aria-expanded="false">Hint</button>'}</div>
          ${placing?'':`<p id="tip" hidden>${l.tip}</p>`}
          ${visual}<h2 tabindex="-1">${q.title}</h2>
          ${q.kind==='number'?`<label class="entry">${money?q.unit:''}<input id="number" type="text" inputmode="decimal" autocomplete="off" maxlength="18" aria-label="Answer in ${q.unit}" placeholder="Your answer">${money?'':q.unit}</label>`:
            `<div class="answers study-answers">${choices.map((v,i)=>`<button aria-pressed="false"><small>${i+1}</small><span>${v}</span><b></b></button>`).join('')}</div>`}
          <div id="answer-info" role="status"></div>
          <div class="check-row"><button id="unsure" class="back">I’m not sure</button><button class="cta" id="check" disabled>Check answer</button></div>`;
        window.scrollTo(0,0);
        round.querySelector('h2').focus({preventScroll:true});
        round.querySelector('.back').onclick=escapeRound;
        if(!placing) $('hint').onclick=()=>{
            $('tip').hidden=!$('tip').hidden;
            $('hint').setAttribute('aria-expanded',String(!$('tip').hidden));
            $('hint').textContent=$('tip').hidden?'Hint':'Hide hint';
        };
        const buttons=[...round.querySelectorAll('.answers button')];
        const input=$('number'), check=$('check');
        let selected=[], locked=false;
        const needed=q.kind==='order'?choices.length:q.kind==='two'?2:1;
        buttons.forEach((b,i)=>b.onclick=()=>{
            if(locked)return;
            const v=choices[i];
            if(selected.includes(v)) selected=selected.filter(x=>x!==v);
            else if(needed===1) selected=[v];
            else if(selected.length<needed) selected.push(v);
            buttons.forEach((btn,j)=>{
                const index=selected.indexOf(choices[j]);
                btn.setAttribute('aria-pressed',String(index>=0));
                btn.querySelector('b').textContent=index>=0 && q.kind==='order'?index+1:'';
            });
            check.disabled=selected.length!==needed;
        });
        if(input) input.oninput=()=>{check.disabled=!/^(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?$/.test(input.value.trim());};
        function mark(skip) {
            if(locked)return;
            locked=true;
            const right=q.options?.slice(0,needed);
            const ok=!skip && (input?Number(input.value.replaceAll(',',''))===q.answer:
                right.every((v,i)=>q.kind==='two'?selected.includes(v):selected[i]===v));
            const solution=input?(money?q.unit+q.answer:q.answer+' '+q.unit):right.join(q.kind==='order'?' → ':' and ');
            if (input) input.disabled=true;
            buttons.forEach((btn,i)=>{
                btn.disabled=true;
                if(q.kind==='order')btn.querySelector('b').textContent=right.indexOf(choices[i])+1;
                else if(right.includes(choices[i]))btn.classList.add('right');
                else if(selected.includes(choices[i]))btn.classList.add('wrong');
            });
            $('unsure').hidden=true;
            const info=$('answer-info');
            info.className=ok?'right':'wrong';
            info.innerHTML=`<b>${ok?'Correct!':'Answer · '+solution}</b>${q.why}`;
            round.querySelector('.guide').classList.add(ok?'cheer':'think');
            if (!placing) {
                if (!ok) {
                    delete state.misses[q.key];
                    state.misses[q.key]=today();
                }
                else if(mode==='review') delete state.misses[q.key];
            }
            hits.push(ok);
            const last=hits.length===keys.length;
            if(last) {
                delete state.saved[mode];
                if(placing) {
                    const result=placement(hits);
                    state.placed=result;
                    state.unlockedThrough=Math.max(Number(state.unlockedThrough||0),path.indexOf(lessons.get(result.id)));
                    state.intro=true;
                    state.ci=result.ci;
                    state.entry[result.ci]=result.id;
                } else if(session.lesson && hits.filter(Boolean).length>=3) {
                    state.best[mode]=Math.max(done(l)?state.best[mode]:0,hits.filter(Boolean).length);
                }
            }
            save();
            if(last&&!placing) {
                session.before=club.total();
                session.passed=hits.filter(Boolean).length>=Math.ceil(keys.length/2);
                session.xp=session.passed?complete(session.name).xp:0;
            }
            check.disabled=false;
            check.textContent=last?(placing?'See my course →':'See results →'):'Continue →';
            check.focus({preventScroll:true});
            check.scrollIntoView({block:'nearest'});
            check.onclick=()=>last?finish():show();
        }
        $('unsure').onclick=()=>mark(true);
        check.onclick=()=>mark(false);
    }

    function finish() {
        const {mode,lesson:l,hits,xp,passed}=session;
        const score=hits.filter(Boolean).length;
        if (mode==='place') {
            refresh();
            location.hash='games';
            return;
        }
        const current=l && next(l.ci);
        const cleared=l && tracks[l.ci].every(done);
        const follow=!passed && l?l:cleared?next((l.ci+1)%courses.length):current;
        const wrong=hits.length-score;
        const review=missed().length;
        const reward=club.unlocked(session.before);
        const stars=score===hits.length?3:score>=hits.length*.8?2:score>0?1:0;
        round.innerHTML=`<div class="victory">${guide()}<div class="eyebrow">${!passed?'KEEP PRACTISING':cleared?'COURSE COMPLETE':l?'LESSON COMPLETE':'PRACTICE COMPLETE'}</div>
            <div class="stars" aria-label="${stars} of 3 stars">${[0,1,2].map(i=>`<span style="--n:${i}" aria-hidden="true">${i<stars?'★':'☆'}</span>`).join('')}</div>
            <h2 tabindex="-1">${score} out of ${hits.length} correct</h2>
            <p>${!passed?'Get '+Math.ceil(hits.length/2)+' correct in a round to earn XP.':xp?'+'+xp+' XP · Today’s streak is safe.':'You already earned today’s XP for this round.'}</p>
            ${reward?`<button class="back" id="equip-new">New sky · ${reward} →</button>`:''}
            ${review?`<button class="back" data-fix>Review mistakes (${review}) →</button>`:''}
            <button class="cta" id="onward">${follow?(passed?'Next · ':'Retry · ')+follow.title:'Back to map →'}</button>
            ${(follow!==l || !l)&&mode!=='review'?'<button class="back" id="again">Try again</button>':''}
            ${follow?'<button class="back" id="to-map">Course map</button>':''}
            ${!state.asked?'<div class="nudge"><p>Want a reminder to practise tomorrow?</p><button id="yes-remind">Choose a time</button><button class="back" id="no-remind">No thanks</button></div>':''}</div>`;
        round.querySelector('h2').focus();
        window.scrollTo(0,0);
        if(reward) $('equip-new').onclick=()=>club.open('rewards');
        if (review) round.querySelector('[data-fix]').onclick=()=>go('review');
        $('onward').onclick=()=>follow?start(follow):escapeRound();
        if ($('to-map')) $('to-map').onclick=escapeRound;
        if($('again'))$('again').onclick=()=>play(session.name);
        if ($('yes-remind')) {
            const dismiss=()=>{state.asked=true;save();round.querySelector('.nudge').remove();};
            $('yes-remind').onclick=()=>{dismiss();club.open('remind');};
            $('no-remind').onclick=dismiss;
        }
        if (!wrong) confetti(55);
    }
    document.addEventListener('keydown',e=>{
        if (round.hidden||!handles(location.hash.slice(1))||e.altKey||e.ctrlKey||e.metaKey||
            e.repeat||document.querySelector('dialog[open],:popover-open')) return;
        if (e.key==='Enter' && (e.target.tagName!=='BUTTON'||e.target.closest('.study-answers'))) {e.preventDefault();$('check')?.click();}
        else if (/^[1-4]$/.test(e.key)&&!$('number')) round.querySelectorAll('.answers button')[+e.key-1]?.click();
    });
    addEventListener('storage',e=>{
        if(e.key!==storage)return;
        const running=!round.hidden && handles(location.hash.slice(1)) && session;
        state=read();
        if(running && session.hits.length<session.keys.length) state.saved[session.mode]={hits:session.hits,keys:session.keys};
        refresh();
    });
    return {draw,handles,play,points,award:club.award};
};
