'use strict';
// Guest features are fully local. The member client loads only on the hosted game.
window.createGameClub = function ({$,today,getState,save,refresh}) {
    const modal=$('club'), body=$('club-body');
    const themes=[['Violet skyline','violet',0],['Midnight blue','blue',30],['Coral sunset','coral',100],['Northern lights','aurora',250],['Golden hour','gold',500]];
    let stats, panel, request=0, client, member, joined=false;
    const onSite=['sethiway.com','www.sethiway.com'].includes(location.hostname);
    function draw(next) {
        stats=next;
        const chosen=themes.find(([,id,cost])=>id===getState().theme && cost<=stats.total)||themes[0];
        $('academy').dataset.scene=chosen[1];
        const reward=$('activities').querySelector('[data-action=rewards]');
        reward.title='Level '+(1+Math.floor(stats.total/100))+' · '+stats.total+' XP';
    }
    function rewards() {
        const {total}=stats;
        body.innerHTML=`<p>Level ${Math.floor(total/100)+1} · ${total} XP · ${100-total%100} XP to level up</p>
           <p>Unlock new skies for your course map. Your XP stays yours.</p>
           ${themes.map(([title,id,cost])=>`<button class="swatch" data-scene="${id}" ${total<cost?'disabled':''} aria-pressed="${$('academy').dataset.scene===id}">
             <i></i>${title}<b>${total<cost?cost+' XP':$('academy').dataset.scene===id?'In use':'Equip'}</b></button>`).join('')}`;
        body.querySelectorAll('button').forEach(b=>b.onclick=()=>{
            getState().theme=b.dataset.scene;
            save();refresh();rewards();
            body.querySelector('[aria-pressed=true]').focus();
        });
    }
    function calendar() {
        const time=$('alarm').value;
        if(!/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) return $('alarm').reportValidity();
        const date=new Date();
        const [h,m]=time.split(':').map(Number);
        date.setHours(h,m,0,0);
        if(date<=new Date())date.setDate(date.getDate()+1);
        const day=[date.getFullYear(),date.getMonth()+1,date.getDate()].map(n=>String(n).padStart(2,'0')).join('');
        const ics=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//SethiWay//Games//EN','BEGIN:VEVENT',
            'UID:daily-practice@sethiway.com','DTSTAMP:'+new Date().toISOString().replace(/[-:]/g,'').split('.')[0]+'Z',
            'DTSTART:'+day+'T'+time.replace(':','')+'00','DURATION:PT5M','RRULE:FREQ=DAILY','SUMMARY:SethiGames practice',
            'DESCRIPTION:Continue your course at https://sethiway.com/sethigames.html','URL:https://sethiway.com/sethigames.html',
            'BEGIN:VALARM','TRIGGER:PT0M','ACTION:DISPLAY','DESCRIPTION:Time for a SethiGames lesson','END:VALARM',
            'END:VEVENT','END:VCALENDAR',''].join('\r\n');
        const link=document.createElement('a');
        link.href=URL.createObjectURL(new Blob([ics],{type:'text/calendar;charset=utf-8'}));
        link.download='SethiGames-daily.ics';
        link.click();
        setTimeout(()=>URL.revokeObjectURL(link.href),30000);
        getState().asked=true;
        getState().alarm=time;
        save();
        $('cal-note').textContent='Open the downloaded calendar file and confirm the daily event. Change or remove the series in your calendar.';
    }
    function remind() {
        body.innerHTML=`<p>Add a five-minute practice reminder to your calendar. It repeats daily at your local time, even when the game is closed.</p>
          <label for="alarm">Remind me at</label> <input type="time" required id="alarm">
          <button class="primary" id="calendar">Download calendar reminder</button>
          <p role="status" id="cal-note">Import the file to activate it. Check that alerts are enabled in your calendar. No email or browser permission needed.</p>`;
        $('alarm').value=getState().alarm||'18:00';
        $('calendar').onclick=calendar;
    }
    function personal() {
        const monday=d=>d-((d+3)%7);
        const weeks=new Map([[monday(today()),0]]);
        for (const [d,xp] of stats.daily) weeks.set(monday(d),(weeks.get(monday(d))||0)+xp);
        const ordered=[...weeks].sort((a,b)=>b[1]-a[1]||b[0]-a[0]);
        const row=([d,xp],i)=>`<div class="league-row"><b>${ordered.findIndex(w=>w[1]===xp)+1}</b> ${d===monday(today())?'This week':'Week of '+new Date(d*86400000).toLocaleDateString('en-GB',{timeZone:'UTC',day:'numeric',month:'short',year:'numeric'})}<strong>${xp} XP</strong></div>`;
        $('ranks').innerHTML='<p>Your best weeks on this browser, starting on Monday.</p>'+ordered.map((w,i)=>i<10||w[0]===monday(today())?row(w,i):'').join('');
    }
    async function connect() {
        if (!onSite) return;
        if(!window.SethiWayMembers) {
            await new Promise((resolve,reject)=>{
                const script=document.createElement('script');
                script.src='sethiway-members.js?v=77';
                script.onload=resolve;
                script.onerror=reject;
                document.head.append(script);
            });
        }
        if (!window.SethiWayMembers.hasStoredSession())return;
        client=await window.SethiWayMembers.connect();
        member=window.SethiWayMembers.session?.user.id;
        return member;
    }
    function validMember() {
        return member && member===window.SethiWayMembers?.session?.user.id;
    }
    async function api(action,game=null) {
        if(!validMember()) throw Error('Session changed');
        const {data,error}=await client.rpc('sethigames_league',{operation:action,activity:game});
        if(error||!validMember()||!data) throw Error('League unavailable');
        joined=data.joined;
        return data;
    }
    async function award(id) {
        if(!onSite || !window.SethiWayMembers?.hasStoredSession())return;
        try {
            if (!validMember() && !await connect())return;
            if (!joined) await api('status');
            if(joined) await api('earn',id);
        } catch {
            if(joined) $('save-warning').textContent='Your XP is saved here. The weekly board could not confirm this result.';
        }
    }
    async function weekly(action='board') {
        const num=++request;
        const area=$('ranks');
        area.textContent='Checking weekly scores…';
        try {
            if (!await connect()) {
                if(num===request) area.innerHTML=onSite?'<p>Sign in to join the member league.</p><a href="account.html">Go to your account →</a>':'<p>The member league runs on SethiWay with signed-in players. The preview keeps your scores on this device.</p>';
                return;
            }
            const data=await api(action);
            if (num!==request)return;
            area.innerHTML=`<p>Monday to Sunday, UK time. Members see your generated nickname and weekly XP. Only new XP earned after joining counts. You stay enrolled each week until you leave. Leaving removes your score.</p>
                <button id="join">${joined?'Leave league':'Join the weekly league'}</button><div id="standings"></div>`;
            $('join').onclick=()=>weekly(joined?'leave':'join');
            for (const p of data.rows||[]) {
                const el=document.createElement('div');
                el.className='league-row';
                const pos=document.createElement('b'), xp=document.createElement('strong');
                pos.textContent=p.place;
                xp.textContent=p.xp+' XP';
                el.append(pos,p.nickname+(p.me?' (you)':''),xp);
                $('standings').append(el);
            }
            if(!data.rows?.length)$('standings').textContent='No scores yet this week.';
        } catch { if(num===request)area.textContent='The member league is unavailable. Your personal leaderboard still works.'; }
    }
    function board() {
        body.innerHTML='<div class="board-tabs"><button id="personal">My best weeks</button><button id="weekly">Member league</button></div><div id="ranks" role="status"></div>';
        const show=flag=>{
            ++request;
            $('personal').setAttribute('aria-pressed',String(!flag));
            $('weekly').setAttribute('aria-pressed',String(flag));
            if(flag)weekly();else personal();
        };
        $('personal').onclick=()=>show(false);
        $('weekly').onclick=()=>show(true);
        show(onSite && !!window.SethiWayMembers?.hasStoredSession());
    }
    function open(kind) {
        panel=kind;
        $('club-title').textContent={remind:'Daily reminder',board:'Leaderboard',rewards:'XP rewards'}[kind];
        ({remind,board,rewards})[kind]();
        modal.showModal();
    }
    if(onSite) connect().catch(()=>{});
    $('close-club').onclick=()=>modal.close();
    modal.onclose=()=>{request++;panel=null;};
    addEventListener('sethiway:member-change',()=>{
        if(member && !validMember()) {
            joined=false;member=null;
            if(panel==='board') board();
        }
    });
    const unlocked=before=>themes.find(([,id,cost])=>before<cost&&stats.total>=cost)?.[0];
    return {draw,open,award,total:()=>stats.total,unlocked};
};
