/* Personal milestones. The underlying completion log and member league are unchanged. */
((root)=>{
    'use strict';
    const key='sethiway.streak-rewards.v1';
    const launch=Date.UTC(2026,11,29)/86400000;
    // Lifetime awards. A broken streak does not take back prizes or award them twice.
    const prizes=[
        {days:1,double:1}, {days:5,freeze:1}, {days:10,double:2},
        {days:20,triple:1,freeze:1}, {days:30,freeze:2},
        {days:50,triple:2,freeze:1}, {days:100,triple:3,freeze:2},
        {days:200,triple:4,freeze:3}, {days:365,triple:5,freeze:5}
    ];
    function calculate(base,today,spent={}) {
        const daily=new Map(base), timers={2:0,3:0}, used={}, frozen=new Set(), earned={};
        let streak=0, best=0, last=null, freezes=0, bonus=0;
        function bridge(until){
            if(last===null || last+1>=until) return;
            let d=last+1;
            while(d>=launch && d<until && freezes>0){
                frozen.add(d++);
                freezes--;
            }
            if(d<until) streak=0;
        }
        for(const d of [...base.keys()].filter(d=>d<=today && base.get(d)>0).sort((a,b)=>a-b)){
            bridge(d);
            last=d;
            streak++;
            if(streak>best){
                best=streak;
                const reward=prizes.find(p=>p.days===streak);
                if(reward){
                    earned[streak]=d;
                    timers[2]+=reward.double||0;
                    timers[3]+=reward.triple||0;
                    freezes+=reward.freeze||0;
                }
            }
            const m=spent?.[d];
            if((m===2||m===3) && timers[m]>0){
                timers[m]--;
                used[d]=m;
                bonus+=base.get(d)*(m-1);
                daily.set(d,base.get(d)*m);
            }
        }
        bridge(today); // An unfinished day is never a missed day.
        return {streak,best,daily,timers,used,bonus,freezes,frozen,earned,baseToday:base.get(today)||0};
    }
    if(typeof module!=='undefined' && module.exports){module.exports={calculate,prizes};return;}
    const $=id=>document.getElementById(id);
    let session;
    function read(){
        if(session) return session;
        try {return JSON.parse(localStorage.getItem(key))||{};} catch {return {};}
    }
    function rewards(base,today){return calculate(base,today,read());}
    const snow='<svg viewBox="0 0 24 24" aria-hidden="true" width="17" height="17" stroke="currentColor" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2v20M3.34 7l17.32 10M3.34 17 20.66 7M9 4l3 3 3-3M9 20l3-3 3 3M4 11l4-1-1-4m10 12-1-4 4-1M4 13l4 1-1 4m10-12-1 4 4 1"/></svg>';
    function prize(p) {
        return [p.double?`${p.double} double XP token${p.double===1?'':'s'}`:'',p.triple?`${p.triple} triple XP token${p.triple===1?'':'s'}`:'',
            p.freeze?`${p.freeze} freeze${p.freeze>1?'s':''}`:''].filter(Boolean).join(' + ');
    }
    function draw(stats,today) {
        const {best,streak,used,timers,freezes,earned,baseToday,frozen}=stats;
        const next=prizes.find(p=>p.days>best);
        const message=next?`${next.days-streak} more active day${next.days-streak===1?'':'s'} to your next prize`:'All nine milestones unlocked';
        const latest=prizes.find(p=>earned[p.days]===today);
        $('streak').classList.toggle('new-prize',!!latest);
        $('streak').title=latest?'Unlocked today · '+prize(latest):'Streak rewards · '+message;
        $('streak').setAttribute('aria-label',`${streak} day streak. View streak rewards`);
        $('streak-panel').innerHTML=`<div class="sw-fire-hero"><div>
            <strong>${streak} day${streak===1?'':'s'}</strong><span>Personal best · ${best}</span></div>
            <svg viewBox="0 0 24 26" width="50" height="56" aria-hidden="true">${$('streak').querySelector('svg').innerHTML}</svg>
            </div>
            <div class="sw-fire-caption">${latest?'Unlocked today · '+prize(latest):frozen.has(today-1)?'A freeze protected your streak yesterday.':message}</div>
            <div class="sw-wallet">
               <div class="sw-ice"><b>${snow} ${freezes}</b><span>Freeze${freezes===1?'':'s'}</span></div>
               ${[2,3].map(n=>`<button type="button" data-spend="${n}" ${!timers[n]||used[today]||!baseToday?'disabled':''}><b>${n}× XP · ${timers[n]}</b><span>${used[today]===n?'Active today':!timers[n]?'No tokens':used[today]?'Tomorrow':baseToday?'Use today':'Play first'}</span></button>`).join('')}
            </div>
            <p id="token-description" role="status">${used[today]?`${used[today]}× XP until local midnight. You have earned ${baseToday*(used[today]-1)} bonus XP today.`:'Use one token to boost all personal XP earned today, including earlier rounds.'}</p>
            <h3>Streak milestones</h3>
            <ol class="sw-journey">${prizes.map(p=>{
                const won=best>=p.days;
                return `<li class="${won?'won':p===next?'target':''}">
                  <span class="sw-step" aria-hidden="true">${won?'✓':p===next?'◆':'•'}</span>
                  <div><strong>${p.days} day${p.days===1?'':'s'}</strong><span>${prize(p)}</span></div>
                  <small>${won?'Earned':p===next?'Next':'Locked'}</small>
                </li>`;
            }).join('')}</ol>
            <p>Each prize unlocks once on this browser. A freeze automatically covers one missed day. It keeps your streak alive without adding a day or XP. A gap without a freeze resets the streak.</p>
            <p>Daily Markets, lessons, practice and games all count. Your streak follows local midnight. Daily Markets refreshes at UK midnight. Member league scores exclude personal bonuses.</p>`;
    }
    function init({data,today,refresh,confetti}) {
        const dialog=$('scorecard');
        function view(streak){
            $('streak-panel').hidden=!streak;
            $('xp-panel').hidden=streak;
            $('streak-view').setAttribute('aria-pressed',String(streak));
            $('xp-view').setAttribute('aria-pressed',String(!streak));
            $('score-title').textContent=streak?'Streak rewards':'Your progress';
            dialog.scrollTop=0;
        }
        function open(streak){
            refresh();
            view(streak);
            if(!dialog.open) dialog.showModal();
            dialog.scrollTop=0;
        }
        $('streak-view').onclick=()=>view(true);
        $('xp-view').onclick=()=>view(false);
        $('streak').onclick=()=>open(true);
        $('daily').addEventListener('click',e=>{
            if(e.target.closest('[data-dm="rewards"]')) open(true);
        });
        $('xp').onclick=()=>open(false);
        $('streak-panel').addEventListener('click',event=>{
            const b=event.target.closest('button[data-spend]');
            if(!b || b.disabled) return;
            const d=today(),n=Number(b.dataset.spend);
            function spend(){
                const s=data();
                if(d!==today() || s.used[d] || !s.timers[n] || !s.baseToday) return refresh();
                const updated={...s.used,[d]:n};
                try {localStorage.setItem(key,JSON.stringify(updated));session=null;}
                catch {session=updated;$('save-warning').textContent='Storage unavailable. Progress lasts for this visit only.';}
                refresh();
                $('token-description').setAttribute('tabindex','-1');
                $('token-description').focus({preventScroll:true});
                confetti(20);
            }
            if(navigator.locks?.request) navigator.locks.request(key,spend);
            else spend();
        });
        window.addEventListener('storage',e=>{if(!e.key||e.key===key)refresh();});
        let date=today();
        function rollover(){
            if(date!==today()){date=today();refresh();}
        }
        setInterval(rollover,15000);
        document.addEventListener('visibilitychange',rollover);
        return {open};
    }
    root.SethiStreak={init,rewards,draw};
})(globalThis);
