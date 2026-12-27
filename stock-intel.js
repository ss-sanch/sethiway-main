/* SW-75. A research panel scoped to a single completed stock search. */
(() => {
    'use strict';
    const root = document.querySelector('#intel');
    if (!root) return;
    const tabs = ['Company','Financials','Compare','SethiScore','Earnings'];
    const series = {revenue:'Revenue',operating:'Operating profit',net:'Net income',fcf:'Free cash flow',net_margin:'Net margin',debt:'Debt'};
    const businesses = {
        AMZN:['Amazon','aws_revenue advertising_services_revenue international_revenue','Shared fulfilment infrastructure can bring down the cost of each delivery as volumes grow.','Will cloud and advertising profits cover higher spending on data centres and logistics?'],
        MSFT:['Microsoft','intelligent_cloud_revenue gaming_revenue microsoft_cloud_revenue','Integration across Windows, Office and Azure can make switching expensive for businesses.','Will extra cloud revenue keep pace with the cost of adding computing capacity?'],
        AAPL:['Apple','iphone_revenue services_revenue wearables_home_accessories_revenue','A large installed base gives Apple a direct route to sell subscriptions and accessories.','Can services growth offset a slower iPhone replacement cycle?'],
        NVDA:['Nvidia','data_center_revenue gaming_revenue automotive_revenue','Developers who build around CUDA have a reason to stay with Nvidia hardware.','How sensitive is demand to fewer orders from large cloud providers?'],
        GOOGL:['Alphabet','google_search_revenue youtube_ads_revenue google_cloud_revenue','Search and YouTube bring advertisers access to audiences with different buying intentions.','Can AI search cover higher computing costs without reducing advertising income?'],
        META:['Meta','family_of_apps_revenue reality_labs_revenue','Advertisers can run campaigns across several large social networks at once.','How much cash can the apps business generate after AI investment and Reality Labs losses?'],
        TSLA:['Tesla','automotive_revenue','Manufacturing scale can spread factory costs over more vehicles.','Can margins hold up if competitors cut prices?']
    };
    const esc = v => String(v ?? '').replace(/[&<>"']/g, ch => '&#' + ch.charCodeAt(0) + ';');
    const num = v => v != null && v !== '' && Number.isFinite(+v) ? +v : null;
    const fmt = (v,suffix='',digits=1) => num(v)==null ? '—' : (+v).toFixed(digits)+suffix;
    const pct = v => fmt(v,'%');
    const money = (v,unit='$') => num(v)==null ? '—' : (v<0?'−':'')+unit+new Intl.NumberFormat('en-GB',{notation:'compact',maximumFractionDigits:2}).format(Math.abs(v));
    const date = v => !v || isNaN(Date.parse(v)) ? 'Unknown' : new Date(v).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
    const unit = d => d.financials?.currency || d.financial_currency || (d.ticker.includes('.') ? '' : '$');
    const last = (d,k) => d.financials?.[k]?.at(-1);
    const growth = (v,p) => num(v)==null || !(num(p)>0) ? null : (v/p-1)*100;
    const change = (d,k) => growth(last(d,k), d.financials?.[k]?.at(-2));
    const tile = (label,value) => '<div class="ix-tile"><span>'+esc(label)+'</span><strong>'+esc(value)+'</strong></div>';
    const block = (title,text) => '<div class="ix-note"><b>'+esc(title)+'</b><p>'+esc(text)+'</p></div>';
    const table = (headers,rows) => '<div class="ix-scroll" tabindex="0"><table><thead><tr>'+headers.map(x=>'<th scope="col">'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map((x,i)=>i?'<td>'+esc(x)+'</td>':'<th scope="row">'+esc(x)+'</th>').join('')+'</tr>').join('')+'</tbody></table></div>';
    const button = (action,label,attr='') => '<button type="button" data-do="'+action+'" '+attr+'>'+esc(label)+'</button>';
    let active;
    function reset() {
        active?.controller.abort();
        active = null;
        root.querySelector('dialog')?.close();
        document.querySelector('.ix-links').hidden=true;
        document.querySelector('.company-note').hidden=false;
        root.hidden=true;
        root.replaceChildren();
    }
    window.addEventListener('sethistock:analysis-start',reset);
    const panel = () => root.querySelector('.ix-body');
    function show(data,quote) {
        reset();
        const d = {...data,ticker:String(data.ticker || state.ticker).toUpperCase()};
        active = {d,quote,tab:0,key:'revenue',controller:new AbortController(),peers:new Map(),drivers:new Map()};
        root.hidden=false;
        document.querySelector('.ix-links').hidden=false;
        document.querySelector('.company-note').hidden=true;
        root.innerHTML='<div class="ix-head"><h2>'+esc(d.ticker)+' research</h2><div class="ix-tabs" role="group" aria-label="Research views">'+tabs.map((x,i)=>button('tab',x,'data-i="'+i+'"')).join('')+'</div></div><div class="ix-body"></div><div class="ix-foot"></div><dialog aria-label="Expanded financial history"></dialog>';
        const day = chartDay(d.chart_preview);
        const stamp = d.analysis_updated_at || d._meta?.analysis_updated_at;
        root.querySelector('.ix-foot').textContent = 'Quote time '+(quote.timestamp?formatMarketTimestamp(quote.timestamp):'unknown')+'   ·   Chart through '+date(day)+'   ·   Analysis '+(isCachedOrStalePayload(d)?'cached':'received')+(stamp?' on '+date(stamp):', date unknown')+(unit(d)?'':'   ·   Reporting currency unavailable');
        render();
    }
    function render() {
        const a = active;
        root.querySelectorAll('[data-do="tab"]').forEach((b,i)=>b.setAttribute('aria-pressed',i===a.tab));
        panel().innerHTML = [company,financials,compare,score,earnings][a.tab](a);
    }
    function company(a) {
        const {d}=a, brand=businesses[d.ticker];
        const rev=last(d,'revenue'), net=last(d,'net'), cash=last(d,'fcf');
        const margin=rev>0 && num(net)!=null ? 100*net/rev : null;
        const watch=margin==null ? 'How much of the next increase in sales can the company retain as profit?' : 'Can the business sustain a net margin of '+pct(margin)+' if costs rise faster than sales?';
        const business=brand?.[2] || 'What keeps customers from switching to a cheaper rival? Compare margins and revenue growth across peers.';
        const summary=String(d.summary || 'Company profile unavailable.');
        const excerpt=summary.length>330 ? summary.slice(0,325).replace(/\s+\S*$/,'')+'…':summary;
        return '<div class="ix-split"><div><h3>'+esc(brand?.[0] || d.ticker)+'</h3><p>'+esc(excerpt)+'</p>'+
            (summary!==excerpt?'<details><summary>Full profile</summary>'+esc(summary)+'</details>':'')+
            '<div class="ix-tiles">'+tile('Revenue · FY '+(last(d,'years') || '—'),money(rev,unit(d)))+tile('Net margin',pct(margin))+tile('Free cash flow',money(cash,unit(d)))+'</div>'+
            (brand?button('drivers',a.drivers.size?'Hide revenue drivers ↑':'Explore revenue drivers →','aria-expanded="'+!!a.drivers.size+'"'):'')+
            '</div><div>'+block(brand?'Competitive advantage':'Competitive position',business)+block('Risk to watch',brand?.[3]||watch)+'</div></div>'+
            (a.drivers.size?'<div class="ix-drivers">'+driverRows(a)+'</div>':'');
    }
    function driverRows(a) {
        return '<p>Selected annual figures can overlap. Each link opens the filing behind the figure.</p><div class="ix-tiles">'+Array.from(a.drivers,([key,x])=>{
            const label=key.replaceAll('_',' ');
            const title=label[0].toUpperCase()+label.slice(1);
            if (!x?.row) return tile(title,x===null?'Loading…':'No verified history');
            const r=x.row;
            const link=/^https:\/\/www\.sec\.gov\/Archives\//i.test(r.source_url) ? '<a target="_blank" rel="noopener noreferrer" href="'+esc(r.source_url)+'">View filing ↗</a>' : '';
            return '<div class="ix-tile"><span>'+esc(x.title)+'</span><strong>'+esc(money(r.value))+'</strong>Year to '+date(r.end)+' · '+link+'</div>';
        }).join('')+'</div>';
    }
    async function drivers(a) {
        if(a.drivers.size) {a.drivers=new Map();render();return;}
        const map=a.drivers, t=a.d.ticker;
        const keys=businesses[t][1].split(' ');
        keys.forEach(k=>map.set(k,null));
        render();
        for(const k of keys) {
            if(active!==a || map!==a.drivers) return;
            try {
                const x=await fetchJsonWithDeadline(API_URL+'/api/drivers/'+t+'/history/'+k+'?filings=16&period=annual&limit=40',{signal:a.controller.signal},28000);
                const row=x.verified && x.ticker===t && x.observations.filter(o=>o.period_type==='annual' && num(o.value)!=null && /^usd$/i.test(o.unit_ref)).sort((l,r)=>Date.parse(r.end)-Date.parse(l.end))[0];
                map.set(k,{row,title:x.metric_label});
            } catch {map.set(k,{});}
            if(active===a && a.tab===0 && map===a.drivers) root.querySelector('.ix-drivers').innerHTML=driverRows(a);
        }
    }
    function chart(a,expanded=false) {
        const {d,key}=a, f=d.financials||{}, years=f.years || [];
        const points=years.map((year,i)=>({year,v:num(f[key]?.[i]),i})).filter(p=>p.v!=null && !(p.i===0 && f.revenue?.[0]===0 && f.net?.[0]===0));
        if(!points.length) return '<p>No annual figures available for this metric.</p>';
        const format = key==='net_margin'?pct:v=>money(v,unit(d));
        const values=points.map(p=>p.v),hi=Math.max(0,...values),lo=Math.min(0,...values),span=hi-lo||1;
        const line=100*hi/span;
        const detail=p=>'FY '+p.year+' · '+format(p.v)+' · Annual change '+pct(growth(p.v,f[key][p.i-1]));
        return '<div class="ix-chart"><div class="ix-row"><h3>'+series[key]+'</h3>'+button(expanded?'close':'expand',expanded?'Close ×':'Expand ↗')+'</div><p class="ix-readout" aria-live="polite">'+esc(detail(points.at(-1)))+'</p>'+
            '<div class="ix-bars" style="--zero:'+line+'%">'+points.map(p=>'<button type="button" data-point="'+esc(detail(p))+'" aria-label="'+esc(detail(p))+'"><b>'+esc(format(p.v))+'</b><span><i style="top:'+(line-100*Math.max(p.v,0)/span)+'%;height:'+100*Math.abs(p.v)/span+'%"></i></span>'+esc(p.year)+'</button>').join('')+'</div>'+
            (expanded?table(['Fiscal year',series[key],'Annual change'],points.map(p=>[p.year,format(p.v),pct(growth(p.v,f[key][p.i-1]))])):'')+'</div>';
    }
    function financials(a) {
        return '<div class="ix-actions">'+Object.entries(series).map(([k,l])=>button('metric',l,'data-key="'+k+'" aria-pressed="'+(k===a.key)+'"')).join('')+'</div>'+chart(a)+'<p>Annual change is relative to a positive prior year. A dash indicates an unavailable comparison.</p>';
    }
    function compare(a) {
        const ds=[a.d,...Array.from(a.peers.values()).filter(x=>x?.ticker)];
        const names=[...new Set([...(Array.isArray(a.d.peers)?a.d.peers:[]),'MSFT','NVDA','AAPL','AMZN'])].filter(x=>typeof x==='string'&&x!==a.d.ticker&&!a.peers.has(x)&&/^[A-Z0-9.-]{1,15}$/.test(x)).slice(0,4);
        const row=(title,fn)=>[title,...ds.map(fn)];
        return '<form class="ix-actions" id="ix-compare"><input aria-label="Comparison ticker" placeholder="Enter ticker" maxlength="15" required><button>Add stock</button>'+names.map(n=>button('peer','+ '+n,'data-symbol="'+n+'"')).join('')+'</form>'+
            '<div class="ix-actions" role="status">'+Array.from(a.peers,([t,r])=>button('remove',t+(r===null?' · loading':r?.ticker?'':' · unavailable')+' ×','data-symbol="'+t+'"')).join('')+'<span class="ix-error"></span></div>'+
            table(['Measure',...ds.map(d=>d.ticker)],[
                row('Chart through',d=>date(chartDay(d.chart_preview))), row('Analysis',d=>isCachedOrStalePayload(d)?'Cached':'Received'),
                row('Fiscal year',d=>last(d,'years') || '—'),row('Revenue growth',d=>pct(change(d,'revenue'))),row('Net margin',d=>pct(last(d,'net_margin'))),
                row('ROE',d=>d.stats?.roe??'—'),row('P/E',d=>fmt(d.stats?.pe,'×')),row('FCF yield',d=>d.stats?.fcf_yield??'—'),row('SethiScore',d=>fmt(d.stats?.sethi_score,'/100',0))
            ])+'<p>Add up to three stocks. Fiscal year ends may differ. Growth and margin use annual accounts.</p>';
    }
    async function addPeer(a,t) {
        const error = text=>root.querySelector('.ix-error').textContent=text;
        if(!/^[A-Z0-9][A-Z0-9.-]{0,14}$/.test(t)) return error('Enter a ticker, for example MSFT.');
        if(t===a.d.ticker||a.peers.has(t)) return error('Already included.');
        if(a.peers.size>=3) return error('Remove a stock first.');
        const request=new AbortController();
        a.controller.signal.addEventListener('abort',()=>request.abort(),{once:true});
        a.requests ??= new Map();
        a.requests.set(t,request);
        a.peers.set(t,null);
        render();
        let d;
        try {
            d=await fetchJsonWithDeadline(API_URL+'/api/stock/'+encodeURIComponent(t),{signal:request.signal},FULL_ANALYSIS_TIMEOUT_MS,1);
        } catch {}
        if(active!==a || request.signal.aborted) return;
        a.peers.set(t,d?.ticker===t && d.stats && currentMarketPayload(d,t)?d:false);
        if(a.tab===2) {
            const input=panel().querySelector('input'), value=input.value, focused=input===document.activeElement;
            render();
            const next=panel().querySelector('input');
            next.value=value;
            if(focused) next.focus();
        }
    }
    function score(a) {
        const s=a.d.stats || {}, value=num(s.sethi_score);
        const groups={'Profitability':[],Growth:[],Valuation:[],'Financial health':[],'Other checks':[]};
        for(const [k,v] of Object.entries(s.sethi_score_breakdown||{})) {
            if(typeof v!=='boolean') continue;
            const group=/net income|margin|return on equity/i.test(k)?'Profitability':/growth/i.test(k)?'Growth':/ratio < (5|25)|yield|^P\//i.test(k)?'Valuation':/debt|cash flow|dividend/i.test(k)?'Financial health':'Other checks';
            groups[group].push([k,v]);
        }
        return '<div class="ix-score"><div><div class="ix-ring" style="--score:'+Math.min(100,Math.max(0,value||0))+'%"><strong>'+fmt(value,'',0)+'<small> / 100</small></strong></div><p>Original SethiScore</p></div><div>'+
            Object.entries(groups).filter(([,g])=>g.length).map(([k,g])=>{
                const pass=g.filter(([,v])=>v).length;
                return '<details><summary>'+k+' <span>'+pass+' of '+g.length+'</span><progress value="'+pass+'" max="'+g.length+'"></progress></summary>'+g.map(([label,v])=>'<p>'+(v?'✓ Passed':'× Missed')+' · '+esc(label)+'</p>').join('')+'</details>';
            }).join('')+'<p>Open a category to see each check. Momentum is shown separately and does not change the score.</p></div></div>'+
            '<div class="ix-tiles">'+tile('14-day RSI',fmt(s.rsi_14))+tile('vs 200-day average',s.sma_200_pct??'—')+tile('vs 52-week high',s.dist_52w_high??'—')+'</div>';
    }
    function earnings(a) {
        const s=a.d.stats||{};
        const top='<div class="ix-tiles">'+tile('Next announcement',upcomingEarnings(s.next_earnings)?date(s.next_earnings):'Unconfirmed')+tile('Trailing EPS',fmt(s.eps,'',2))+tile('Forward EPS estimate',fmt(s.forward_eps,'',2))+'</div>';
        if(a.events===undefined) {
            if(!a.loading) {
                a.loading=true;
                const t=a.d.ticker;
                const fetcher=a.d.research?.earnings_reaction?.events?.length?Promise.resolve(a.d.research):window.getSethiStockResearch(t);
                let timer;
                Promise.race([fetcher,new Promise((_,reject)=>timer=setTimeout(reject,30000))]).then(r=>{
                    if(r.ticker && r.ticker!==t) throw Error();
                    a.events=[...(r.earnings_reaction?.events||[])].filter(x=>Date.parse(x.earnings_date)<=Date.now()).sort((l,r)=>Date.parse(r.earnings_date)-Date.parse(l.earnings_date));
                }).catch(()=>{a.events=[];}).finally(()=>{
                    clearTimeout(timer);
                    a.loading=false;
                    if(active===a && a.tab===4) render();
                });
            }
            return top+'<p role="status">Loading earnings history…</p>';
        }
        if(!a.events.length) return top+'<p>Earnings history unavailable.</p>'+button('retry','Retry earnings');
        const rows=a.events.slice(0,a.all?undefined:4);
        return top+'<h3>Reported earnings</h3>'+table(['Announcement','EPS estimate','Actual EPS','Surprise','1-day move','5-day move'],rows.map(x=>[date(x.earnings_date),fmt(x.eps_estimate,'',2),fmt(x.reported_eps,'',2),pct(x.surprise_pct),pct(x.move_1d_pct),pct(x.move_5d_pct)]))+
            (a.events.length>4?button('more',a.all?'Show latest four':'Show all results'):'');
    }
    root.addEventListener('submit',e=>{
        if(e.target.id!=='ix-compare') return;
        e.preventDefault();
        addPeer(active,e.target.querySelector('input').value.trim().toUpperCase());
    });
    for(const name of ['focusin','pointerover']) root.addEventListener(name,e=>{
        const b=e.target.closest('[data-point]');
        if(b) b.closest('.ix-chart').querySelector('.ix-readout').textContent=b.dataset.point;
    });
    root.addEventListener('click',e=>{
        const b=e.target.closest('[data-do]'), a=active;
        if(!b || !a) return;
        const {symbol,key,i}=b.dataset;
        const dialog=root.querySelector('dialog');
        switch(b.dataset.do) {
            case 'tab': a.tab=Number(i);break;
            case 'metric': a.key=key;render();panel().querySelector('[aria-pressed=true]').focus({preventScroll:true});return;
            case 'drivers': return drivers(a);
            case 'peer': return addPeer(a,symbol);
            case 'remove': a.requests.get(symbol)?.abort();a.peers.delete(symbol);break;
            case 'expand': dialog.innerHTML=chart(a,true);dialog.showModal();return;
            case 'close': dialog.close();return;
            case 'more': a.all=!a.all;break;
            case 'retry': window.SethiStockResearchPromises?.delete(a.d.ticker);a.events=undefined;break;
        }
        render();
    });
    window.StockIntel={show,open(index){
        if(!active) return false;
        active.tab=index;
        render();
        root.scrollIntoView({block:'start'});
        root.querySelector('[aria-pressed=true]').focus({preventScroll:true});
        return true;
    }};
})();
