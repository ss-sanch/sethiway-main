// SethiStock research calculations. Statement amounts use raw reporting units.
(function(root) {
    'use strict';
    const valid = Number.isFinite;
    const ratio = (a,b) => valid(a) && valid(b) && b>0 ? a/b : null;
    const diff = (a,b) => valid(a) && valid(b) ? a-b : null;
    const pct = (a,b) => ratio(a,b) == null ? null : a/b*100;
    function metrics(row) {
        const r = {...row};
        for (const k of ['capex','dividends','buybacks','repaid']) {
            if (valid(r[k])) r[k] = Math.abs(r[k]);
        }
        r.gross_margin ??= pct(r.gross,r.revenue);
        r.op_margin ??= pct(r.operating,r.revenue);
        r.net_margin ??= pct(r.net,r.revenue);
        r.fcf ??= diff(r.ocf,r.capex);
        r.cashMargin = pct(r.fcf,r.revenue);
        r.netDebt = diff(r.debt,r.cash);
        r.liquidity = ratio(r.currentAssets,r.currentLiabilities);
        r.conversion = ratio(r.ocf,r.net);
        r.reinvest = pct(r.capex,r.ocf);
        r.leverage = ratio(r.netDebt,r.ebitda);
        r.sbcRate = pct(r.sbc,r.revenue);
        r.fcfShare = ratio(r.fcf,r.shares);
        return r;
    }
    function comparable(rows, row) {
        return rows.find(x=>Math.abs((Date.parse(row.end)-Date.parse(x.end))/86400000-365.25)<23);
    }
    function change(value,old,points=false) {
        if(!valid(value)||!valid(old)) return null;
        return points ? value-old : old>0 ? 100*(value/old-1) : null;
    }
    function median(values) {
        const a=values.filter(valid).sort((a,b)=>a-b);
        return a.length ? (a[Math.floor((a.length-1)/2)]+a[Math.floor(a.length/2)])/2 : null;
    }
    // Project a cash-flow proxy per share with a fixed share count. All rates in percent.
    function dcf(start, {years,growth,rate,method,multiple,terminal}) {
        if (!(valid(start)&&start>0&&Number.isInteger(years)&&years>=1&&years<=15&&
            valid(growth)&&growth>-100&&valid(rate)&&rate>0)) return null;
        if(method==='perpetuity') {
            if(!valid(terminal)||terminal<=-100||rate<=terminal) return null;
        } else if(method!=='exit'||!valid(multiple)||multiple<=0) return null;
        const flows=Array.from({length:years},(_,i)=>start*(1+growth/100)**(i+1));
        const pv=flows.map((f,i)=>f/(1+rate/100)**(i+1));
        const tail=method==='exit'?multiple:(100+terminal)/(rate-terminal);
        const terminalPV=pv.at(-1)*tail;
        const price=pv.reduce((a,b)=>a+b,0)+terminalPV;
        return valid(price)&&price>0?{price,terminalPV,pv,flows}:null;
    }
    function reverse(start,model,price) {
        let lo=-80, hi=150;
        const value=growth=>dcf(start,{...model,growth})?.price;
        if(!valid(price)||!(price>=value(lo)&&price<=value(hi)))return null;
        for(let i=0;i<64;i++) {
            const mid=(hi+lo)/2;
            if(value(mid)>price)hi=mid;
            else lo=mid;
        }
        return (hi+lo)/2;
    }
    function annualised(first,last,from,to) {
        const years=(Date.parse(to)-Date.parse(from))/(86400000*365.25);
        if(!valid(first)||!valid(last)||first<=0||last<=0||!(years>0.9))return null;
        const value=100*(Math.pow(last/first,1/years)-1);
        return valid(value)?value:null;
    }
    // Intersect actual trading days before rebasing. Do not forward-fill missing sessions.
    function indexed(series) {
        if(!series.length)return [];
        const dates=[...series[0].keys()].filter(d=>series.every(m=>valid(m.get(d))&&m.get(d)>0)).sort();
        return dates.map(date=>({date,levels:series.map(m=>100*m.get(date)/m.get(dates[0]))}));
    }
    // A tie shares the midpoint of the available ranks. The group includes the subject.
    function rank(values,v,lowWins=false) {
        const a=values.filter(valid);
        if(!valid(v)||a.length<2||!a.includes(v))return null;
        const below=a.filter(n=>n<v).length, ties=a.filter(n=>n===v).length;
        const pct=100*(below+(ties-1)/2)/(a.length-1);
        return lowWins?100-pct:pct;
    }
    const api={annualised,indexed,rank,metrics,comparable,change,median,ratio,dcf,reverse};
    if(typeof module==='object'&&module.exports)module.exports=api;
    else root.StockCalculations=api;
})(globalThis);
