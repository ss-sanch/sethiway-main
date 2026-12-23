(() => {
    'use strict';
    const $ = id => document.getElementById(id);
    const F = window.SethiFoundations;
    if (!F) throw new Error('academy-foundations.js must load before academy.js');

    const games = [
        ['grow','Money Tree','See how interest earns interest.','M12 21V9M12 15Q2 15 3 6Q12 6 12 15M12 11Q12 2 21 3Q21 11 12 11','#017c60','#ccfae7'],
        ['chart','Chart Detective','Spot trends, recoveries and drawdowns.','M3 4V20H21M6 14L11 9L15 12L21 5M16 5H21V10','#2457d6','#deebff'],
        ['company','Profit Puzzle','Turn sales, costs and cash into answers.','M4 21V5H13V21M13 10H20V21M2 21H22M8 9H9M8 13H9M8 17H9M16 14H17M16 17H17','#a15406','#ffedbb'],
        ['risk','Risk Mixer','Size a position to limit a potential loss.','M12 2L21 6V11Q21 18 12 22Q3 18 3 11V6ZM8 12L11 15L16 9','#ac3950','#ffe2e9'],
        ['replay','Market Replay','Invest £100,000 through three quarterly reports.','M10 5A8 8 0 1 1 5 9M3 4V10H9M11 10L16 13L11 16Z','#693ad1','#ebe3ff']
    ];
    const topicMeta = new Map(F.TOPICS.map(t => [t.id, t]));
    const esc = s => String(s ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
    const isPlainObj = v => Boolean(v) && typeof v === 'object' && !Array.isArray(v);
    const symbol = i => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${games[i][3]}"/></svg>`;
    const topicSymbol = topic => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${topicMeta.get(topic)?.path || ''}"/></svg>`;
    const guide = (friend='pip') => `<svg class="guide" viewBox="${friend==='pip'?'0 0 220 190':'0 0 93 85'}" aria-hidden="true"><use href="#${friend}"/></svg>`;
    const key = 'sethiway.learn.v1';
    const day = date => Math.floor(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate())/86400000);
    const today = () => day(new Date());
    let memory = null;

    function read() {
        try {
            const raw = localStorage.getItem(key);
            if (!raw) return memory ? structuredCloneSafe(memory) : {};
            const record = JSON.parse(raw);
            if (!isPlainObj(record)) throw Error();
            return memory ? mergeLogs(record, memory) : record;
        } catch {
            $('save-warning').textContent = 'Storage unavailable. Progress lasts for this visit only.';
            return memory ? structuredCloneSafe(memory) : {};
        }
    }
    function structuredCloneSafe(obj) {
        try { return JSON.parse(JSON.stringify(obj)); } catch { return {}; }
    }
    function mergeLogs(base, extra) {
        const merged = {...base};
        for (const [k, v] of Object.entries(extra)) {
            if (k === 'foundations') {
                merged.foundations = F.sanitiseFoundations(v);
            } else if (isPlainObj(v) && isPlainObj(merged[k])) {
                merged[k] = {...merged[k], ...v};
            } else {
                merged[k] = v;
            }
        }
        return merged;
    }
    function write(log) {
        try {
            localStorage.setItem(key, JSON.stringify(log));
            memory = null;
        } catch {
            memory = structuredCloneSafe(log);
            $('save-warning').textContent = 'Progress could not be saved. Keep this tab open to retain it.';
        }
    }
    function updateFoundations(mutator) {
        const log = read();
        const f = F.sanitiseFoundations(log.foundations);
        const result = mutator(f, log);
        log.foundations = f;
        write(log);
        refresh();
        return result;
    }

    function data() {
        const log = read();
        const date = today();
        const totals = games.map(([id]) => Object.keys(log).filter(d => Number(d)<=date && Number.isInteger(Number(d)) && isPlainObj(log[d]) && log[d][id]===true).length*10);
        const done = games.map(([id]) => isPlainObj(log[date]) && log[date][id]===true);
        const active = d => isPlainObj(log[d]) && (games.some(([id])=>log[d][id]===true) || log[d]._f===true);
        let streak = 0;
        for (let d=active(date)?date:date-1;active(d);d--) streak++;
        const foundations = F.sanitiseFoundations(log.foundations);
        const foundationsDoneCount = Object.keys(foundations.completed).length;
        const foundationsXP = foundationsDoneCount * 10;
        const coreTotal = totals.reduce((a,b)=>a+b,0);
        return {
            streak,
            done,
            totals,
            coreTotal,
            foundations,
            foundationsDoneCount,
            foundationsXP,
            total: coreTotal + foundationsXP,
            active
        };
    }

    // All daily games share the same completion record. Persist once per game and local date.
    function complete(i) {
        const date = today();
        const id = games[i][0];
        const log = read();
        const dayEntry = isPlainObj(log[date]) ? {...log[date]} : {};
        const xp = dayEntry[id]===true ? 0 : 10;
        dayEntry[id] = true;
        log[date] = dayEntry;
        write(log);
        refresh();
        return {game:id,day:date,xp,completed:true};
    }

    // Guided lessons award 10 XP once per lesson (lifetime). Replays update best score only.
    function completeFoundationLesson(lessonId, score) {
        const date = today();
        return updateFoundations((f, log) => {
            const prev = f.completed[lessonId];
            const xp = prev ? 0 : 10;
            f.completed[lessonId] = prev
                ? { day: prev.day, xp: 10, best: Math.max(prev.best, score), attempts: prev.attempts + 1 }
                : { day: date, xp: 10, best: score, attempts: 1 };
            const dayEntry = isPlainObj(log[date]) ? {...log[date]} : {};
            dayEntry._f = true;
            log[date] = dayEntry;
            if (f.resume?.lessonId === lessonId) f.resume = null;
            return { lessonId, day: date, xp, alreadyCompleted: Boolean(prev), completed: true };
        });
    }

    function recordMistake(qId, chosen) {
        const info = F.getQuestion(qId);
        if (!info) return;
        const date = today();
        updateFoundations(f => {
            const idx = f.mistakes.findIndex(m => m.qId === qId);
            if (idx >= 0) {
                const prev = f.mistakes[idx];
                f.mistakes.splice(idx, 1);
                f.mistakes.unshift({
                    qId,
                    lessonId: info.lesson.id,
                    topic: info.lesson.topic,
                    lastChosen: String(chosen).slice(0, 140),
                    wrongCount: prev.wrongCount + 1,
                    day: date
                });
            } else {
                f.mistakes.unshift({
                    qId,
                    lessonId: info.lesson.id,
                    topic: info.lesson.topic,
                    lastChosen: String(chosen).slice(0, 140),
                    wrongCount: 1,
                    day: date
                });
                if (f.mistakes.length > F.MAX_MISTAKES) f.mistakes.length = F.MAX_MISTAKES;
            }
        });
    }

    function clearMistake(qId) {
        updateFoundations(f => {
            f.mistakes = f.mistakes.filter(m => m.qId !== qId);
        });
    }

    function clearAllMistakes() {
        updateFoundations(f => { f.mistakes = []; });
    }

    function saveResume(state) {
        const date = today();
        updateFoundations(f => {
            f.resume = state ? {...state, updatedDay: date} : null;
        });
    }

    let selected = 0;
    let activeTopic = 'All';

    function renderFoundationsLobby(state) {
        const f = state.foundations;
        const totalLessons = F.LESSONS.length;
        const doneCount = state.foundationsDoneCount;
        const nextLesson = F.LESSONS.find(l => !f.completed[l.id]) || null;
        const mistakeCount = f.mistakes.length;

        const countEl = $('foundations-count');
        const barEl = $('foundations-bar');
        if (countEl) countEl.textContent = `${doneCount} / ${totalLessons} complete`;
        if (barEl) {
            barEl.setAttribute('aria-valuenow', String(doneCount));
            barEl.setAttribute('aria-valuemax', String(totalLessons));
            barEl.firstElementChild.style.width = `${Math.round((doneCount / totalLessons) * 100)}%`;
        }

        const actionsEl = $('foundations-actions');
        if (actionsEl) {
            const pathLabel = nextLesson
                ? `${doneCount ? 'Continue path' : 'Start path'}: Lesson ${String(nextLesson.order).padStart(2,'0')} →`
                : 'All 12 complete · Review Lesson 01 →';
            const pathTarget = nextLesson ? nextLesson.id : F.LESSONS[0].id;
            actionsEl.innerHTML =
                `<button type="button" class="f-action-primary" data-open-lesson="${esc(pathTarget)}">${esc(pathLabel)}</button>` +
                `<button type="button" class="f-action-secondary${mistakeCount ? ' has-mistakes' : ''}" id="open-mistakes">` +
                `Review mistakes<span class="mistake-pill">${mistakeCount}</span></button>`;
        }

        const resumeEl = $('foundations-resume');
        if (resumeEl) {
            const pausedLesson = f.resume ? F.getLesson(f.resume.lessonId) : null;
            if (pausedLesson) {
                const qNum = f.resume.step + 1;
                resumeEl.innerHTML = `<div class="resume-card" role="region" aria-label="Paused lesson">
                    <div class="resume-copy">
                        <span class="eyebrow">RESUME WHERE YOU LEFT OFF</span>
                        <strong>Lesson ${String(pausedLesson.order).padStart(2,'0')} · ${esc(pausedLesson.title)}</strong>
                        <span>${esc(pausedLesson.topic)} · Question ${qNum} of ${pausedLesson.questions.length} · ${esc(pausedLesson.levelLabel)}</span>
                    </div>
                    <div class="resume-buttons">
                        <button type="button" class="f-resume-go" data-open-lesson="${esc(pausedLesson.id)}">Resume →</button>
                        <button type="button" class="f-resume-reset" data-restart-lesson="${esc(pausedLesson.id)}">Start over</button>
                    </div>
                </div>`;
            } else {
                resumeEl.innerHTML = '';
            }
        }

        const filtersEl = $('topic-filters');
        if (filtersEl) {
            const labels = ['All', ...F.TOPICS.map(t => t.id)];
            filtersEl.innerHTML = labels.map(label => {
                const count = label === 'All'
                    ? totalLessons
                    : F.LESSONS.filter(l => l.topic === label).length;
                return `<button type="button" class="topic-chip" data-topic="${esc(label)}" aria-pressed="${String(activeTopic === label)}">${esc(label)}<span>${count}</span></button>`;
            }).join('');
        }

        const listEl = $('foundations-list');
        if (listEl) {
            const visible = activeTopic === 'All'
                ? F.LESSONS
                : F.LESSONS.filter(l => l.topic === activeTopic);
            const blocks = F.STAGES.map(stage => {
                const items = visible.filter(l => l.stage === stage.id);
                if (!items.length) return '';
                const stageDone = items.filter(l => Boolean(f.completed[l.id])).length;
                return `<div class="stage-block">
                    <div class="stage-head">
                        <div><h3>${esc(stage.title)}</h3><p>${esc(stage.subtitle)}</p></div>
                        <span class="stage-meta">${esc(stage.levelRange)} · ${stageDone}/${items.length}</span>
                    </div>
                    <div class="foundations-grid">${items.map(item => {
                        const meta = topicMeta.get(item.topic) || { pen: '#693de2', wash: '#f1ecff' };
                        const completed = Boolean(f.completed[item.id]);
                        const paused = f.resume?.lessonId === item.id;
                        const isNext = !paused && nextLesson?.id === item.id;
                        const rewardText = paused
                            ? `Q${f.resume.step + 1}/3`
                            : (completed ? '✓ Done' : '+10 XP');
                        const bestNote = completed ? ` · Best ${f.completed[item.id].best}/3` : '';
                        return `<button type="button" class="f-card${completed ? ' is-done' : ''}${isNext ? ' is-next' : ''}${paused ? ' is-paused' : ''}" style="--tint:${meta.wash};--pen:${meta.pen}" data-open-lesson="${esc(item.id)}">
                            <span class="f-token">${topicSymbol(item.topic)}</span>
                            <span class="f-info">
                                <small>${String(item.order).padStart(2,'0')} / ${esc(item.topic.toUpperCase())} · ${esc(item.levelLabel)} · ${item.minutes} min${esc(bestNote)}</small>
                                <strong>${esc(item.title)}</strong>
                                <span class="f-summary">${esc(item.summary)}</span>
                            </span>
                            <span class="reward${completed ? ' done-pill' : ''}">${esc(rewardText)}</span>
                        </button>`;
                    }).join('')}</div>
                </div>`;
            }).join('');
            listEl.innerHTML = blocks || '<p class="foundations-empty">No lessons match that topic.</p>';
        }
    }

    function refresh() {
        const state = data();
        const {done,streak,total,totals,active,foundationsDoneCount,foundationsXP} = state;
        const count = done.filter(Boolean).length;
        selected = done.indexOf(false);
        if (selected<0) selected = today()%4;
        $('xp').querySelector('span').textContent = total+' XP';
        $('streak').querySelector('span').textContent = streak+' day'+(streak===1?'':'s');
        $('unit').textContent = count===5?'DAILY GOAL COMPLETE':count?'KEEP GOING  ·  NEXT UP':'TODAY’S PRACTICE  ·  3 MIN';
        $('mission').textContent = count===5?'Five out of five!':games[selected][1];
        $('pitch').textContent = count===5?'Come back tomorrow to extend your streak.':games[selected][2];
        $('begin').textContent = (count===5?'Practise again':count?'Continue':'Start playing')+'   →';
        $('count').textContent = count+' / 5 today';
        $('course-bar').firstElementChild.style.width = (count*20)+'%';
        $('lessons').innerHTML = games.map(([id,name,desc,path,colour,wash],i)=>
            `<button class="lesson" style="--tint:${wash};--pen:${colour}" data-game="${i}">
              <span class="token">${symbol(i)}</span><span class="info"><small>0${i+1}  /  ${i===4?'SIMULATION':'LESSON'}</small>
              <strong>${name}</strong><span>${desc}</span></span>
              <span class="reward">${done[i]?'✓ Done':'+10 XP'}</span><span class="go" aria-hidden="true">›</span></button>`).join('');
        renderFoundationsLobby(state);
        $('breakdown').innerHTML = `<p>${streak} day${streak===1?'':'s'} in a row · ${total} XP</p>
          <div class="week">${Array.from({length:7},(_,i)=>{
            const date = new Date();
            date.setDate(date.getDate()+i-6);
            return `<span class="${active(day(date))?'achieved':''}">${date.toLocaleDateString('en-GB',{weekday:'short'})}<b>${active(day(date))?'✓':date.getDate()}</b></span>`;
          }).join('')}</div><p>${active(today())?'Today’s streak is safe. Play again tomorrow.':'Finish any game or lesson to earn today’s streak.'}</p>` +
          games.map((g,i)=>`<div class="xp-row">${g[1]}<strong>${totals[i]} XP</strong></div>`).join('') +
          `<div class="foundations-score-row">Guided lessons (${foundationsDoneCount} / ${F.LESSONS.length})<strong>${foundationsXP} XP</strong></div>`;
    }

    function confetti(n) {
        if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        for (let i=0;i<n;i++) {
            const bit = document.createElement('i');
            bit.className='burst';
            bit.style.background=['#835aed','#13d5a1','#ffb81d','#ff6489','#4298ff'][i%5];
            document.body.append(bit);
            const dx = (Math.random()-.5)*Math.min(innerWidth,940);
            const dy = -60 - Math.random()*200;
            const effect = bit.animate([
                {transform:'translate(0,0) rotate(0)',opacity:1},
                {transform:`translate(${dx*.55}px,${dy}px) rotate(270deg)`,opacity:1,offset:.38},
                {transform:`translate(${dx}px,${innerHeight*.55}px) rotate(800deg)`,opacity:0}
            ],{duration:900+Math.random()*780,easing:'ease-out'});
            effect.onfinish = () => bit.remove();
        }
    }
    const pounds = x => '£'+Number(x.toFixed(2)).toLocaleString('en-GB',{maximumFractionDigits:2});
    const facts = pairs => '<div class="facts">'+pairs.map(([k,v])=>`<div><small>${esc(k)}</small><b>${esc(v)}</b></div>`).join('')+'</div>';
    function tree(year) {
        const branches = [[29,30],[61,23],[37,10]];
        return `<svg class="money-tree" viewBox="0 0 90 76" aria-hidden="true">
            <ellipse cx="45" cy="69" rx="32" ry="5" fill="#498889" opacity=".16"/>
            <path d="M45 63V15M45 50L30 32M45 40L59 26" stroke="#996040" stroke-width="5" stroke-linecap="round" fill="none"/>
            <path d="M45 51Q46 29 80 34Q74 55 45 51" fill="#19ba85"/>
            <path d="M45 43Q16 44 11 16Q40 15 45 43" fill="#67d696"/>
            <path d="M28 53H62L58 70H32" fill="#df6a41"/><rect x="25" y="50" width="40" height="7" rx="3" fill="#fc976a"/>
            ${branches.slice(0,year).map(([x,y])=>`<g class="fruit"><circle cx="${x}" cy="${y}" r="9" fill="url(#coin)" stroke="#e29324" stroke-width="1.6"/><text x="${x}" y="${y+4}" text-anchor="middle" fill="#834100" font-size="11" font-weight="800">£</text></g>`).join('')}
        </svg>`;
    }
    function line(values) {
        const min = Math.min(...values), span = Math.max(...values)-min;
        const y = v => 117-(v-min)/span*88;
        const points = values.map((v,i)=>[35+i*82,y(v)]);
        return `<svg class="practice-chart" viewBox="0 0 398 156" role="img" aria-label="Prices Monday to Friday in pounds: ${values.join(', ')}">
        <path d="M15 30H383M15 74H383M15 118H383" stroke="var(--line)" fill="none"/>
        <polyline pathLength="1" points="${points.join(' ')}" fill="none" stroke="currentColor" stroke-width="4" stroke-linejoin="round"/>
        ${points.map(([x,h],i)=>`<circle class="price-dot" cx="${x}" cy="${h}" r="5" fill="currentColor"/><text x="${x}" y="${h-12}">£${values[i]}</text><text x="${x}" y="149">${['Mon','Tue','Wed','Thu','Fri'][i]}</text>`).join('')}</svg>`;
    }
    function shuffle(items) {
        const copy=items.slice();
        for(let i=copy.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[copy[i],copy[j]]=[copy[j],copy[i]];}
        return copy;
    }
    function lesson(i) {
        const base = (1+Math.floor(Math.random()*4))*100;
        const scale = 1+Math.floor(Math.random()*3);
        if(i===0) return [1,2,3].map(year=>{
            const rate=scale*.05;
            const start=base*(1+rate)**(year-1), end=start*(1+rate);
            return {
                title:year===1?'How much will you have after one year?':`What’s the balance at the end of year ${year}?`,
                display:'<div class="saving">'+tree(year)+facts([['Starting balance',pounds(start)],['Annual interest',scale*5+'%']])+'</div>',
                hint:year===1?'The bank adds interest once a year. Keep all your money in the account.':'Interest stays in the account and earns more interest next year.',
                choices:[end,start*rate,year===1?base*(1-rate):start+base*rate].map(pounds),
                why:`${scale*5}% of ${pounds(start)} is ${pounds(start*rate)}. Add that to the balance to get ${pounds(end)}.`+(year===3?` That’s ${pounds(end-base*(1+3*rate))} more than simple interest over three years.`:'')
            };
        });
        if(i===1) {
            const [peak,mid,low,last] = shuffle([[120,108,96,110],[125,105,100,105],[120,102,90,95],[110,105,88,90]])[0];
            const display=line([100,peak,mid,low,last].map(v=>v*scale));
            const change=Math.abs(last-100);
            const wed=(peak-mid)*100/peak, thu=(mid-low)*100/mid;
            const draw=Math.round((peak-low)*100/peak);
            return [
                {title:'Did the price finish up or down this week?',display,hint:'Compare Monday’s close with Friday’s close.',
                    choices:[(last>100?'Up ':'Down ')+change+'%',(last>100?'Down ':'Up ')+change+'%','Up 15%'],
                    why:`The price moved from £${100*scale} to £${last*scale}. Divide the £${change*scale} ${last>100?'gain':'loss'} by the starting price to get ${change}%.`},
                {title:'Which day had the largest percentage fall?',display,hint:'Measure each fall against the previous close. Pick a day on the chart or use the buttons.',
                    days:['Monday','Tuesday','Wednesday','Thursday','Friday'],
                    choices:[wed>thu?'Wednesday':'Thursday',wed>thu?'Thursday':'Wednesday','Friday'],
                    why:`Wednesday fell ${wed.toFixed(1)}% from Tuesday’s close. Thursday fell ${thu.toFixed(1)}% from Wednesday’s close. Friday rose.`},
                {title:'How far did the price fall from its peak to the next low?',display,hint:'This is called a drawdown. Use the peak as the starting point.',
                    choices:[draw+'%',(draw-5)+'%',(draw+5)+'%'],
                    why:`The drop was £${(peak-low)*scale} from a peak of £${peak*scale}. That’s ${draw}%. It takes a ${Number(((peak-low)*100/low).toFixed(1))}% rise from the low to recover.`}
            ];
        }
        if(i===2) {
            const margin=20+5*scale, pe=6+base/50, earnings=scale+1, cash=720+base;
            return [
                {title:'What is the bakery’s gross profit margin?',display:facts([['Sales',pounds(base*1000)],['Cost of goods',pounds(base*10*(100-margin))]]),
                    hint:'Gross profit is sales less the cost of goods sold. Margin expresses it as a share of sales.',
                    choices:[margin+'%',(100-margin)+'%',(margin+5)+'%'],
                    why:`The bakery keeps ${pounds(base*10*margin)} before overheads. That’s ${margin}p of every £1 of sales.`},
                {title:'How many times earnings is this share trading at?',display:facts([['Share price',pounds(pe*earnings)],['Earnings per share',pounds(earnings)]]),
                    hint:'The price-to-earnings ratio compares a share’s price with its annual earnings per share.',
                    choices:[pe+'×',(pe+4)+'×',(pe-4)+'×'],
                    why:`${pounds(pe*earnings)} ÷ ${pounds(earnings)} = ${pe}. Investors are paying £${pe} per £1 of annual earnings.`},
                {title:'How much free cash flow did the courier generate?',display:facts([['Operating cash',pounds(cash)+'k'],['New vans','£270k'],['Dividends','£100k']]),
                    hint:'Use operating cash flow less capital expenditure. The vans were the only capital purchase.',
                    choices:[cash-270,cash-370,cash-100].map(x=>pounds(x)+'k'),
                    why:`${pounds(cash)}k − £270k = ${pounds(cash-270)}k. Dividends distribute cash to shareholders, so they do not reduce this measure.`}
            ];
        }
        const weights=shuffle([10,15,20,25,30,35,40]);
        return shuffle([20,40,25]).map((drop,j)=>{
            const limit=drop*weights[j];
            return {
            title:`What’s the largest share allocation that keeps the loss at or below ${pounds(limit)}?`,
            hint:'Split £10,000 between one company and cash. Assume cash stays flat. Set the company weight in 5% steps.',
            display:facts([['Share price falls',drop+'%'],['Loss limit',pounds(limit)]]),
            drop,limit,answer:limit/drop,
            why:`Each 1% invested is £100, losing £${drop} in this scenario. ${pounds(limit)} ÷ £${drop} gives a maximum weight of ${limit/drop}%.`
            };
        });
    }

    let mode = 'game'; // 'game' | 'lesson' | 'retry' | 'mistakes'
    let current = 0;
    let activeLesson = null;
    let questions = [];
    let step = 0;
    let correct = 0;
    let locked = false;
    let choice = null;
    let lessonFinished = false;
    let sessionWrongIds = [];
    let sessionWrongChoices = {};
    let clearConfirmArmed = false;
    let reviewCleared = 0;
    const round = $('round');

    function route() {
        const name = location.hash.slice(1);
        if (name !== 'progress' && $('scorecard').open) $('scorecard').close();

        if (name === 'mistakes') {
            $('replay').hidden = true;
            $('lobby').hidden = true;
            round.hidden = false;
            mode = 'mistakes';
            clearConfirmArmed = false;
            reviewCleared = 0;
            refresh();
            startMistakesQueue();
            window.scrollTo(0, 0);
            return;
        }

        if (name.startsWith('lesson/')) {
            const parts = name.split('/');
            const lessonId = parts[1];
            const restart = parts[2] === 'restart';
            const found = F.getLesson(lessonId);
            if (found) {
                $('replay').hidden = true;
                $('lobby').hidden = true;
                round.hidden = false;
                mode = 'lesson';
                activeLesson = found;
                lessonFinished = false;
                const saved = data().foundations.resume;
                if (restart) {
                    if (saved?.lessonId === found.id) saveResume(null);
                    step = 0;
                    correct = 0;
                    sessionWrongIds = [];
                    sessionWrongChoices = {};
                    history.replaceState(null, '', '#lesson/' + found.id);
                } else if (saved?.lessonId === found.id) {
                    step = saved.step;
                    correct = saved.correct;
                    sessionWrongIds = saved.wrongIds.slice();
                    sessionWrongChoices = {...saved.wrongChoices};
                } else {
                    step = 0;
                    correct = 0;
                    sessionWrongIds = [];
                    sessionWrongChoices = {};
                }
                questions = found.questions;
                refresh();
                showFoundationQuestion();
                window.scrollTo(0, 0);
                return;
            }
        }

        current = games.findIndex(g => g[0] === name);
        const replay = current === 4;
        $('replay').hidden = !replay;
        $('lobby').hidden = current >= 0;
        round.hidden = current < 0 || replay;
        refresh();
        if (current >= 0 && !replay) {
            mode = 'game';
            activeLesson = null;
            questions = lesson(current);
            step = correct = 0;
            lessonFinished = false;
            showQuestion();
        } else if (name === 'progress' && !$('scorecard').open) {
            $('scorecard').showModal();
        }
        window.scrollTo(0, 0);
    }

    const openGame = i => { location.hash = games[i][0]; };
    const openLesson = (id, restart = false) => { location.hash = `lesson/${id}${restart ? '/restart' : ''}`; };

    $('begin').onclick = () => openGame(selected);
    $('lessons').onclick = e => {
        const button = e.target.closest('[data-game]');
        if (button) openGame(Number(button.dataset.game));
    };
    $('foundations').onclick = e => {
        const restartBtn = e.target.closest('[data-restart-lesson]');
        if (restartBtn) {
            openLesson(restartBtn.dataset.restartLesson, true);
            return;
        }
        const openBtn = e.target.closest('[data-open-lesson]');
        if (openBtn) {
            openLesson(openBtn.dataset.openLesson);
            return;
        }
        if (e.target.closest('#open-mistakes')) {
            location.hash = 'mistakes';
            return;
        }
        const filterBtn = e.target.closest('[data-topic]');
        if (filterBtn) {
            activeTopic = filterBtn.dataset.topic;
            renderFoundationsLobby(data());
        }
    };
    $('leave-replay').onclick = () => { location.hash = 'games'; };

    function showQuestion() {
        const q = questions[step];
        locked = false;
        choice = null;
        const options = q.choices ? shuffle(q.choices) : [];
        round.innerHTML = `<div class="round-top"><button class="back">← All games</button><strong>${games[current][1]}</strong><span>${step+1} / 3</span></div>
        <div class="steps">${questions.map((_,i)=>'<i class="'+(i<=step?'lit':'')+'"></i>').join('')}</div>
        <div class="coach">${guide(current%2?'mint':'pip')}<p>${q.hint}</p></div>
        <h2 tabindex="-1">${q.title}</h2>${q.display}
        ${q.choices?`<div class="answers">${options.map((opt,i)=>`<button aria-pressed="false"><small>${i+1}</small>${opt}</button>`).join('')}</div>`:
        '<label for="allocation" id="amount"></label><input id="allocation" type="range" min="0" max="100" value="50" step="5"><div class="mix" aria-hidden="true"><i></i></div><p id="exposure"></p>'}
        <div id="answer-info" role="status"></div><button class="cta" id="check" disabled>Check answer</button>`;
        round.querySelector('h2').focus({preventScroll:true});
        round.querySelector('.back').onclick = () => { location.hash = 'games'; };
        const buttons = [...round.querySelectorAll('.answers button')];
        const check = $('check');
        buttons.forEach((button,i)=>button.onclick=()=>{
            if(locked)return;
            choice=options[i];
            buttons.forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
            check.disabled=false;
            if(q.days) round.querySelectorAll('.price-dot').forEach((dot,index)=>{
                dot.classList.toggle('picked',q.days[index]===choice);
            });
        });
        if(q.days) {
            const plot = round.querySelector('.practice-chart');
            plot.classList.add('interactive');
            plot.onclick = e=>{
                const x = new DOMPoint(e.clientX,e.clientY).matrixTransform(plot.getScreenCTM().inverse()).x;
                const index = Math.round((x-35)/82);
                buttons[options.indexOf(q.days[index])]?.click();
            };
        }
        if(!q.choices){
            const range=$('allocation');
            range.oninput=()=>{
                choice=Number(range.value);
                round.querySelector('.mix i').style.width=choice+'%';
                $('amount').textContent=`Company ${choice}% · Cash ${100-choice}%`;
                $('exposure').textContent=`${pounds(choice*100)} in shares · ${pounds((100-choice)*100)} in cash`;
                check.disabled=false;
            };
            range.oninput();
        }
        check.onclick=()=>{
            if(locked) {
                if(++step===questions.length) finish();
                else showQuestion();
                window.scrollTo(0,0);
                return;
            }
            if(choice===null)return;
            locked=true;
            const right=q.choices?q.choices[0]:q.answer;
            const ok=choice===right;
            if(ok) {correct++;confetti(13);}
            if(q.days) round.querySelectorAll('.price-dot').forEach((dot,index)=>{
                dot.classList.remove('picked');
                if(q.days[index]===right)dot.classList.add('solution');
            });
            if(current===0) round.querySelector('.money-tree').classList.add('cheer');
            buttons.forEach((b,i)=>{
                b.disabled=true;
                if(options[i]===right)b.classList.add('right');
                else if(choice===options[i])b.classList.add('wrong');
            });
            if(!q.choices)$('allocation').disabled=true;
            const info=$('answer-info');
            info.className=ok?'right':'wrong';
            info.innerHTML=`<b>${ok?'Exactly right!':'Answer · '+right+(q.choices?'':'%')}</b>
                ${q.choices?'':'Your allocation would lose '+pounds(choice*q.drop)+'. '}${q.why}`;
            round.querySelector('.guide').classList.add(ok?'cheer':'think');
            check.textContent=step===2?'See results →':'Continue →';
            check.scrollIntoView({block:'nearest'});
        };
    }

    function renderWorkedFeedback(ok, rightText, steps, takeaway, extraNote) {
        return `<b>${ok ? '✓ Exactly right!' : '✗ Not quite · Answer: ' + esc(rightText)}</b>` +
            `<ol class="worked-steps">${steps.map(s => `<li>${esc(s)}</li>`).join('')}</ol>` +
            `<p class="worked-takeaway">${esc(takeaway)}</p>` +
            (extraNote ? `<p class="worked-note">${esc(extraNote)}</p>` : '');
    }

    function showFoundationQuestion() {
        const q = questions[step];
        const isRetry = mode === 'retry';
        const isMistakeMode = mode === 'mistakes';
        const metaLesson = isMistakeMode ? q._lesson : activeLesson;
        locked = false;
        choice = null;
        clearConfirmArmed = false;
        const options = shuffle(q.choices);
        const totalSteps = questions.length;
        const headerTitle = isMistakeMode
            ? `Review mistakes`
            : `${isRetry ? 'Retry · ' : ''}${metaLesson.title}`;
        const badgeLine = isMistakeMode
            ? `${metaLesson.topic} · Lesson ${String(metaLesson.order).padStart(2,'0')} · Practice only (0 XP)`
            : `${metaLesson.topic} · ${metaLesson.levelLabel}${isRetry ? ' · Practice only (0 XP)' : ''}`;
        const prevChoiceBanner = isMistakeMode && q._lastChosen
            ? `<p class="prev-mistake">Previously picked: <strong>${esc(q._lastChosen)}</strong></p>`
            : '';

        round.innerHTML = `<div class="round-top"><button type="button" class="back">← All games</button><strong>${esc(headerTitle)}</strong><span>${step+1} / ${totalSteps}</span></div>
        <div class="lesson-meta-bar"><span class="level-pill">${esc(badgeLine)}</span><span class="diff-pill">${esc(q.difficulty)}</span></div>
        <div class="steps">${questions.map((_,i)=>'<i class="'+(i<=step?'lit':'')+'"></i>').join('')}</div>
        <div class="coach">${guide(q.friend || 'pip')}<p>${esc(q.hint)}</p></div>
        <h2 tabindex="-1">${esc(q.title)}</h2>
        ${prevChoiceBanner}
        ${facts(q.facts)}
        <div class="answers">${options.map((opt,i)=>`<button type="button" aria-pressed="false"><small>${i+1}</small><span>${esc(opt)}</span></button>`).join('')}</div>
        <div id="answer-info" role="status" aria-live="polite"></div>
        <button type="button" class="cta" id="check" disabled>Check answer</button>
        ${isMistakeMode ? `<div class="round-sub-actions"><button type="button" class="link-danger" id="clear-mistakes">${clearConfirmArmed ? 'Confirm clear all mistakes' : 'Clear mistakes list'}</button></div>` : ''}`;

        round.querySelector('h2').focus({preventScroll:true});
        round.querySelector('.back').onclick = () => { location.hash = 'games'; };

        const clearBtn = $('clear-mistakes');
        if (clearBtn) {
            clearBtn.onclick = () => {
                if (!clearConfirmArmed) {
                    clearConfirmArmed = true;
                    clearBtn.textContent = 'Confirm clear all mistakes';
                    return;
                }
                clearConfirmArmed = false;
                clearAllMistakes();
                renderMistakesEmpty();
            };
        }

        const buttons = [...round.querySelectorAll('.answers button')];
        const check = $('check');
        buttons.forEach((button, i) => button.onclick = () => {
            if (locked) return;
            choice = options[i];
            buttons.forEach(b => b.setAttribute('aria-pressed', String(b === button)));
            check.disabled = false;
        });

        check.onclick = () => {
            if (locked) {
                step += 1;
                if (step >= questions.length) {
                    if (isMistakeMode) finishMistakesReview();
                    else if (isRetry) finishRetryRound();
                    else finishFoundation();
                } else {
                    showFoundationQuestion();
                }
                window.scrollTo(0, 0);
                return;
            }
            if (choice === null) return;
            locked = true;
            const right = q.choices[0];
            const ok = choice === right;
            let extraNote = '';

            if (isMistakeMode) {
                if (ok) {
                    clearMistake(q.id);
                    reviewCleared += 1;
                    extraNote = 'Cleared from your mistakes list (practice only · 0 XP).';
                    confetti(13);
                } else {
                    recordMistake(q.id, choice);
                    extraNote = 'Kept in your mistakes list so you can revisit it later.';
                }
            } else if (isRetry) {
                if (ok) {
                    clearMistake(q.id);
                    correct += 1;
                    extraNote = 'Cleared from your mistakes list (practice only · 0 XP).';
                    confetti(13);
                } else {
                    recordMistake(q.id, choice);
                    sessionWrongIds.push(q.id);
                    sessionWrongChoices[q.id] = choice;
                }
            } else {
                if (ok) {
                    correct += 1;
                    confetti(13);
                } else {
                    if (!sessionWrongIds.includes(q.id)) sessionWrongIds.push(q.id);
                    sessionWrongChoices[q.id] = choice;
                    recordMistake(q.id, choice);
                }
                const nextStep = step + 1;
                if (nextStep < questions.length) {
                    saveResume({
                        lessonId: activeLesson.id,
                        step: nextStep,
                        correct,
                        wrongIds: sessionWrongIds.slice(),
                        wrongChoices: {...sessionWrongChoices}
                    });
                }
            }

            buttons.forEach((b, i) => {
                b.disabled = true;
                if (options[i] === right) b.classList.add('right');
                else if (choice === options[i]) b.classList.add('wrong');
            });

            const info = $('answer-info');
            info.className = ok ? 'right' : 'wrong';
            info.innerHTML = renderWorkedFeedback(ok, right, q.steps, q.takeaway, extraNote);
            round.querySelector('.guide').classList.add(ok ? 'cheer' : 'think');
            check.textContent = step === questions.length - 1 ? 'See results →' : 'Continue →';
            check.scrollIntoView({block:'nearest'});
        };
    }

    function startMistakesQueue() {
        const list = data().foundations.mistakes;
        if (!list.length) {
            renderMistakesEmpty();
            return;
        }
        questions = list.map(m => {
            const info = F.getQuestion(m.qId);
            return info ? { ...info.question, _lesson: info.lesson, _lastChosen: m.lastChosen } : null;
        }).filter(Boolean);
        if (!questions.length) {
            renderMistakesEmpty();
            return;
        }
        step = 0;
        correct = 0;
        showFoundationQuestion();
    }

    function renderMistakesEmpty() {
        round.innerHTML = `<div class="round-top"><button type="button" class="back">← All games</button><strong>Review mistakes</strong><span>0 saved</span></div>
        <div class="mistakes-empty">
            ${guide('mint')}
            <h2 tabindex="-1">No mistakes to review yet</h2>
            <p>Whenever you miss a guided lesson question, it is saved here with worked steps so you can practise it again.</p>
            <button type="button" class="cta" id="back-to-foundations">Explore guided lessons →</button>
        </div>`;
        round.querySelector('h2').focus({preventScroll:true});
        round.querySelector('.back').onclick = () => { location.hash = 'games'; };
        $('back-to-foundations').onclick = () => { location.hash = 'games'; };
    }

    function finish() {
        const result=complete(current);
        round.innerHTML=`<div class="victory">${guide()}<div class="eyebrow">LESSON COMPLETE</div>
            <div class="stars" aria-label="${correct} of 3 stars">${[0,1,2].map(i=>`<span style="--n:${i}" aria-hidden="true">${i<correct?'★':'☆'}</span>`).join('')}</div>
            <h2 tabindex="-1">${correct===3?'Perfect round!':correct+' out of 3 correct'}</h2>
            <p>${result.xp?'+10 XP · Today’s streak is safe.':'Practice complete. You already earned today’s XP for this game.'}</p>
            <button class="cta" id="more">All games →</button><button class="back" id="again">Practise again</button></div>`;
        round.querySelector('h2').focus({preventScroll:true});
        $('more').onclick=()=>location.hash='games';
        $('again').onclick=route;
        confetti(55);
    }

    function finishFoundation() {
        if (lessonFinished) return;
        lessonFinished = true;
        const result = completeFoundationLesson(activeLesson.id, correct);
        const nextLesson = F.LESSONS.find(l => l.order === activeLesson.order + 1) || null;
        const wrongItems = sessionWrongIds
            .map(id => F.getQuestion(id))
            .filter(Boolean);

        const mistakesHtml = wrongItems.length
            ? `<section class="mistake-summary" aria-labelledby="lesson-mistakes-title">
                <h3 id="lesson-mistakes-title">Review your mistakes (${wrongItems.length})</h3>
                ${wrongItems.map(({question: qItem}) => `
                    <article class="mistake-item">
                        <strong>${esc(qItem.title)}</strong>
                        <p class="mistake-picked">You picked: <span>${esc(sessionWrongChoices[qItem.id] || '—')}</span> · Right answer: <b>${esc(qItem.choices[0])}</b></p>
                        <ol class="worked-steps">${qItem.steps.map(s => `<li>${esc(s)}</li>`).join('')}</ol>
                    </article>`).join('')}
                <button type="button" class="f-action-secondary retry-missed-btn" id="retry-missed">Retry missed questions (0 XP)</button>
            </section>`
            : '';

        round.innerHTML = `<div class="victory">
            ${guide(correct === 3 ? 'pip' : 'mint')}
            <div class="eyebrow">LESSON ${String(activeLesson.order).padStart(2,'0')} COMPLETE · ${esc(activeLesson.topic.toUpperCase())}</div>
            <div class="stars" aria-label="${correct} of 3 stars">${[0,1,2].map(i=>`<span style="--n:${i}" aria-hidden="true">${i<correct?'★':'☆'}</span>`).join('')}</div>
            <h2 tabindex="-1">${correct===3 ? 'Perfect lesson!' : `${correct} out of 3 correct`}</h2>
            <p>${result.xp ? '+10 XP earned once for this lesson · Today’s streak is safe.' : 'Practice complete. You already earned XP for this lesson (0 duplicate XP).'}</p>
            ${mistakesHtml}
            ${nextLesson ? `<button type="button" class="cta" id="next-lesson">Next: ${esc(nextLesson.title)} →</button>` : '<button type="button" class="cta" id="more">Back to all games →</button>'}
            <div class="victory-links">
                ${nextLesson ? '<button type="button" class="back" id="more">All games</button>' : ''}
                <button type="button" class="back" id="again">Practise again</button>
            </div>
        </div>`;

        round.querySelector('h2').focus({preventScroll:true});
        if ($('next-lesson')) $('next-lesson').onclick = () => openLesson(nextLesson.id);
        $('more').onclick = () => { location.hash = 'games'; };
        $('again').onclick = () => openLesson(activeLesson.id, true);
        if ($('retry-missed')) {
            $('retry-missed').onclick = () => {
                mode = 'retry';
                questions = wrongItems.map(w => w.question);
                sessionWrongIds = [];
                sessionWrongChoices = {};
                step = 0;
                correct = 0;
                showFoundationQuestion();
                window.scrollTo(0, 0);
            };
        }
        confetti(55);
    }

    function finishRetryRound() {
        const totalRetry = questions.length;
        const remaining = data().foundations.mistakes.length;
        round.innerHTML = `<div class="victory">
            ${guide(correct === totalRetry ? 'pip' : 'mint')}
            <div class="eyebrow">MISTAKE RETRY COMPLETE</div>
            <h2 tabindex="-1">${correct} out of ${totalRetry} cleared</h2>
            <p>Practice only (0 XP). ${remaining ? `${remaining} question${remaining===1?'':'s'} remain in your mistakes list.` : 'Your mistakes list is clear.'}</p>
            ${remaining ? '<button type="button" class="cta" id="review-all-mistakes">Open mistakes list →</button>' : '<button type="button" class="cta" id="more">All games →</button>'}
            <div class="victory-links">${remaining ? '<button type="button" class="back" id="more">All games</button>' : ''}</div>
        </div>`;
        round.querySelector('h2').focus({preventScroll:true});
        if ($('review-all-mistakes')) $('review-all-mistakes').onclick = () => { location.hash = 'mistakes'; };
        $('more').onclick = () => { location.hash = 'games'; };
    }

    function finishMistakesReview() {
        const remaining = data().foundations.mistakes.length;
        round.innerHTML = `<div class="victory">
            ${guide(remaining === 0 ? 'pip' : 'mint')}
            <div class="eyebrow">REVIEW SESSION COMPLETE</div>
            <h2 tabindex="-1">${reviewCleared} mistake${reviewCleared===1?'':'s'} cleared</h2>
            <p>Practice only (0 XP). ${remaining ? `${remaining} question${remaining===1?'':'s'} still saved for another look.` : 'You cleared every saved mistake.'}</p>
            ${remaining ? '<button type="button" class="cta" id="review-again">Review remaining →</button>' : '<button type="button" class="cta" id="more">All games →</button>'}
            <div class="victory-links">${remaining ? '<button type="button" class="back" id="more">All games</button>' : ''}</div>
        </div>`;
        round.querySelector('h2').focus({preventScroll:true});
        if ($('review-again')) $('review-again').onclick = startMistakesQueue;
        $('more').onclick = () => { location.hash = 'games'; };
    }

    document.addEventListener('keydown',event=>{
        if(round.hidden||locked||event.altKey||event.ctrlKey||event.metaKey||$('scorecard').open||$('rules').open||$('confirm-reset').open)return;
        if(/^[123]$/.test(event.key))round.querySelectorAll('.answers button')[Number(event.key)-1]?.click();
    });
    window.addEventListener('sethiway:replay-finished',()=>{
        const result=complete(4);
        $('replay-award').textContent=result.xp?'Market Replay complete · +10 XP':'Practice complete · XP already earned today';
        $('resultLabel').textContent=$('replay-award').textContent;
        confetti(55);
    });
    $('streak').onclick=$('xp').onclick=()=>{refresh();$('scorecard').showModal();};
    $('hide-score').onclick=()=>$('scorecard').close();
    $('scorecard').onclose=()=>{if(location.hash==='#progress')history.replaceState(null,'','#games');};
    window.addEventListener('hashchange',route);
    window.addEventListener('storage',e=>{if(e.key===key)refresh();});
    window.addEventListener('focus',()=>{if(today()!==date)refresh();});
    let date=today();
    setInterval(()=>{if(today()!==date){date=today();refresh();}},15000);
    route();
})();
