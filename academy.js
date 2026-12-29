(() => {
    'use strict';
    const $ = id => document.getElementById(id);
    const games = [
        ['grow','Money Tree','See how interest earns interest.','M12 21V9M12 15Q2 15 3 6Q12 6 12 15M12 11Q12 2 21 3Q21 11 12 11','#017c60','#ccfae7'],
        ['chart','Chart Detective','Spot trends, recoveries and drawdowns.','M3 4V20H21M6 14L11 9L15 12L21 5M16 5H21V10','#2457d6','#deebff'],
        ['company','Profit Puzzle','Turn sales, costs and cash into answers.','M4 21V5H13V21M13 10H20V21M2 21H22M8 9H9M8 13H9M8 17H9M16 14H17M16 17H17','#a15406','#ffedbb'],
        ['risk','Risk Mixer','Size a position to limit a potential loss.','M12 2L21 6V11Q21 18 12 22Q3 18 3 11V6ZM8 12L11 15L16 9','#ac3950','#ffe2e9'],
        ['replay','Market Replay','Invest £100,000 through three quarterly reports.','M10 5A8 8 0 1 1 5 9M3 4V10H9M11 10L16 13L11 16Z','#693ad1','#ebe3ff']
    ];
    const symbol = i => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${games[i][3]}"/></svg>`;
    const guide = (friend='pip') => `<svg class="guide" viewBox="${friend==='pip'?'0 0 220 190':'0 0 93 85'}" aria-hidden="true"><use href="#${friend}"/></svg>`;
    const key = 'sethiway.learn.v1';
    const day = date => Math.floor(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate())/86400000);
    const today = () => day(new Date());
    let memory = {};
    function read() {
        try {
            const record = JSON.parse(localStorage.getItem(key) || '{}');
            if (!record || Array.isArray(record) || typeof record!=='object') throw Error();
            return record;
        } catch {
            $('save-warning').textContent = 'Storage unavailable. Progress lasts for this visit only.';
            return memory;
        }
    }
    const learning = window.createLearning({$,games,guide,line,shuffle,confetti,today,complete,refresh});
    function data() {
        const log = {...read(),...memory};
        const date = today();
        const totals = games.map(()=>0);
        const daily = new Map();
        let courses = 0;
        for (const [d,entry] of Object.entries(log)) {
            if (!/^\d{1,7}$/.test(d) || +d>date || !entry || typeof entry!=='object') continue;
            let earned = 0;
            games.forEach(([id],i)=>{
                if (entry[id]===true) { totals[i]+=10; earned+=10; }
            });
            for (const id of Object.keys(entry)) if (entry[id]===true && learning.points.has(id)) {
                const xp = learning.points.get(id);
                courses+=xp;
                earned+=xp;
            }
            if (earned) daily.set(+d,earned);
        }
        // Daily editions use London dates. Count each award on the local day it was earned.
        const markets = window.DailyMarkets?.awards() || [];
        for (const localDay of markets) daily.set(localDay,(daily.get(localDay)||0)+10);
        const marketXP = markets.length*10;
        const done = games.map(([id]) => log[date]?.[id]===true);
        const active = d => daily.has(d);
        const rewards = window.SethiStreak.rewards(daily,date);
        return {...rewards,done,totals,marketXP,total:totals.reduce((a,b)=>a+b,courses+marketXP+rewards.bonus),active,courses};
    }
    // All games share the same completion record. Persist once per game and local date.
    function complete(i) {
        const date = today();
        const id = typeof i==="string" ? i : games[i][0];
        const log = {...read(),...memory};
        const xp = log[date]?.[id]===true ? 0 : (learning.points.get(id) || 10);
        log[date] = {...log[date],[id]:true};
        try {
            localStorage.setItem(key, JSON.stringify(log));
            memory = {};
        } catch {
            memory = log;
            $('save-warning').textContent = 'Progress could not be saved. Keep this tab open to retain it.';
        }
        refresh();
        if (xp) learning.award(id);
        return {game:id,day:date,xp,completed:true};
    }

    function refresh() {
        const stats = data();
        const {done,streak,total,totals,active} = stats;
        const count = done.filter(Boolean).length;
        $('xp').querySelector('span').textContent = total+' XP';
        $('streak').querySelector('span').textContent = streak+' day'+(streak===1?'':'s');
        window.SethiStreak.draw(stats,today());
        learning.draw(stats);
        $('count').textContent = count+' / 5 today';
        $('course-bar').firstElementChild.style.width = (count*20)+'%';
        $('lessons').innerHTML = games.map(([id,name,desc,path,colour,wash],i)=>
            `<button class="lesson" style="--tint:${wash};--pen:${colour}" data-game="${i}">
              <span class="token">${symbol(i)}</span><span class="info"><small>0${i+1}  /  ${i===4?'SIMULATION':'LESSON'}</small>
              <strong>${name}</strong><span>${desc}</span></span>
              <span class="reward">${done[i]?'✓ Done':'+10 XP'}</span><span class="go" aria-hidden="true">›</span></button>`).join('');
        $('breakdown').innerHTML = `<p>${streak} day${streak===1?'':'s'} in a row · ${total} XP</p>
          <div class="week">${Array.from({length:7},(_,i)=>{
            const date = new Date();
            date.setDate(date.getDate()+i-6);
            if (stats.frozen.has(day(date))) return `<span>${date.toLocaleDateString('en-GB',{weekday:'short'})}<b title="Streak freeze used">❄</b></span>`;
            return `<span class="${active(day(date))?'achieved':''}">${date.toLocaleDateString('en-GB',{weekday:'short'})}<b>${active(day(date))?'✓':date.getDate()}</b></span>`;
          }).join('')}</div><p>${active(today())?'Today’s streak is safe. Play again tomorrow.':'Finish any game to earn today’s streak.'}</p>` +
          `<p>Streak bonuses · ${stats.bonus} XP</p><p>Daily Markets · ${stats.marketXP} XP</p><p>Courses and practice · ${stats.courses} XP</p>` + games.map((g,i)=>`<div class="xp-row">${g[1]}<strong>${totals[i]} XP</strong></div>`).join('');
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
    const facts = pairs => '<div class="facts">'+pairs.map(([k,v])=>`<div><small>${k}</small><b>${v}</b></div>`).join('')+'</div>';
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
    let current=0, questions=[], step=0, correct=0, locked=false, choice=null;
    const round = $('round');
    function route() {
        const name = location.hash.slice(1);
        if(name!=='progress' && $('scorecard').open)$('scorecard').close();
        current = games.findIndex(g=>g[0]===name);
        const studying=learning.handles(name);
        const replay = current===4;
        $('replay').hidden=!replay;
        const markets = name==='daily';
        $('daily').hidden=!markets;
        $('lobby').hidden=markets||studying||current>=0;
        if (markets) window.DailyMarkets?.open();
        round.hidden=!studying&&(current<0||replay);
        refresh();
        if(studying) learning.play(name);
        else if(current>=0&&!replay) {
            questions=lesson(current);
            step=correct=0;
            showQuestion();
        } else if(name==='progress'&&!$('scorecard').open) rewards.open(false);
        window.scrollTo(0,0);
    }
    const openGame = i => {location.hash=games[i][0];};

    $('lessons').onclick=e=>{
        const button=e.target.closest('[data-game]');
        if(button)openGame(Number(button.dataset.game));
    };
    $('leave-replay').onclick=()=>location.hash='games';
    function showQuestion() {
        const q=questions[step];
        locked=false;
        choice=null;
        const options=q.choices ? shuffle(q.choices) : [];
        round.innerHTML=`<div class="round-top"><button class="back">← All games</button><strong>${games[current][1]}</strong><span>${step+1} / 3</span></div>
        <div class="steps">${questions.map((_,i)=>'<i class="'+(i<=step?'lit':'')+'"></i>').join('')}</div>
        <div class="coach">${guide(current%2?'mint':'pip')}<p>${q.hint}</p></div>
        <h2 tabindex="-1">${q.title}</h2>${q.display}
        ${q.choices?`<div class="answers">${options.map((opt,i)=>`<button aria-pressed="false"><small>${i+1}</small>${opt}</button>`).join('')}</div>`:
        '<label for="allocation" id="amount"></label><input id="allocation" type="range" min="0" max="100" value="50" step="5"><div class="mix" aria-hidden="true"><i></i></div><p id="exposure"></p>'}
        <div id="answer-info" role="status"></div><button class="cta" id="check" disabled>Check answer</button>`;
        round.querySelector('h2').focus({preventScroll:true});
        round.querySelector('.back').onclick=()=>location.hash='games';
        const buttons=[...round.querySelectorAll('.answers button')];
        const check=$('check');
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
    document.addEventListener('keydown',event=>{
        if(current<0||round.hidden||locked||event.altKey||event.ctrlKey||event.metaKey||$('scorecard').open)return;
        if(/^[123]$/.test(event.key))round.querySelectorAll('.answers button')[Number(event.key)-1]?.click();
    });
    window.addEventListener('sethiway:replay-finished',()=>{
        const result=complete(4);
        $('replay-award').textContent=result.xp?'Market Replay complete · +10 XP':'Practice complete · XP already earned today';
        $('resultLabel').textContent=$('replay-award').textContent;
        confetti(55);
    });
    const rewards=window.SethiStreak.init({data,today,refresh,confetti});
    $('hide-score').onclick=()=>$('scorecard').close();
    $('scorecard').onclose=()=>{if(location.hash==='#progress')history.replaceState(null,'','#games');};
    window.addEventListener('hashchange',route);
    window.addEventListener('markets:progress',e=>{
        refresh();
        if(e.detail?.finished && !$('daily').hidden) confetti(36);
    });
    window.addEventListener('storage',e=>{if(e.key===key)refresh();});
    window.addEventListener('focus',()=>{if(today()!==date)refresh();});
    let date=today();
    setInterval(()=>{if(today()!==date){date=today();refresh();}},15000);
    route();
})();
