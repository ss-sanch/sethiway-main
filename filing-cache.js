// Share public SEC responses across visits. No account information, quotes or portfolios.
(() => {
    const active = new Map();
    const hour = 3600000;
    const bundles=new Map();
    async function bundle(ticker) {
        if(!['AAPL','AMZN'].includes(ticker)||!window.DecompressionStream)return null;
        if(!bundles.has(ticker)) bundles.set(ticker,(async()=>{
            const response=await fetch('snapshots/'+ticker+'.txt',{signal:AbortSignal.timeout(1800)});
            if(!response.ok)return null;
            const bytes=Uint8Array.from(atob(await response.text()),ch=>ch.charCodeAt(0));
            const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
            return new Response(stream).json();
        })().catch(()=>null));
        return bundles.get(ticker);
    }
    async function get(url, load) {
        const u = new URL(url);
        const match = u.pathname.match(/^\/api\/(drivers|sec)\/([A-Z0-9.-]+)(?:\/|$)/);
        if (!match || u.origin !== 'https://sethistock-api.onrender.com') return load();
        const valid = data => data?.ticker === match[2] && (
            match[1]==='sec' ? data.period===u.searchParams.get('period') &&
                u.searchParams.get('metrics').split(',').every(m=>data.metrics?.[m]?.series?.length) :
            u.pathname.includes('/history/') ? data.metric===u.pathname.split('/').pop() &&
                data.period===u.searchParams.get('period') && data.verified && data.observations?.length :
            Array.isArray(data.metrics) && data.metrics.length);
        let cache;
        try {
            cache = await caches.open('sw-filings-v1');
            const response = await cache.match(url);
            if(response) {
                const age = Date.now()-Number(response.headers.get('x-saved'));
                const data = await response.json();
                if(age>=0 && age<6*hour && valid(data)) {
                    if(age>hour) refresh().catch(()=>{});
                    return data;
                }
            }
        } catch { /* Storage may be disabled. */ }
        const seed=await bundle(match[2]);
        const item=seed?.data?.[u.pathname.slice(5)+u.search];
        if(seed && Date.now()>=seed.at && Date.now()-seed.at<24*hour && valid(item)) {
            if(Date.now()-seed.at>6*hour)refresh().catch(()=>{});
            return item;
        }
        return refresh();

        async function refresh() {
            const data = await load();
            if (cache && valid(data)) {
                try {
                    await cache.put(url,new Response(JSON.stringify(data),{headers:{'x-saved':String(Date.now())}}));
                    const keys=await cache.keys();
                    await Promise.all(keys.slice(0,Math.max(0,keys.length-80)).map(k=>cache.delete(k)));
                } catch { /* Return the network result even when storage is full. */ }
            }
            return data;
        }
    }
    window.readFiling = (url,load,signal) => {
        if (signal?.aborted) return Promise.reject(signal.reason);
        const prior=active.get(url);
        if(prior && !prior.signal?.aborted && !prior.signal) return prior.promise;
        const item={signal};
        item.promise=get(url,load).finally(()=>{if(active.get(url)===item)active.delete(url);});
        active.set(url,item);
        return item.promise;
    };
})();
