"""Run with python tests/test_filing_cache.py /path/to/chromium"""
from playwright.sync_api import sync_playwright
import sys
from pathlib import Path
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=sys.argv[1],args=['--no-sandbox'])
    p=browser.new_page()
    p.route('https://offline.test/**',lambda r:r.fulfill(body='<html></html>',content_type='text/html'))
    p.goto('https://offline.test/')
    for repeat in [False, True]:
        p.reload()
        p.add_script_tag(path=Path('filing-cache.js'))
        calls=p.evaluate("""async () => {
            let calls=0;
            const urls=['drivers/AMZN','drivers/AMZN/coverage','drivers/AMZN/history/aws_revenue?period=quarterly','sec/AMZN/fundamentals/series?period=annual&metrics=revenue'];
            const records=[{metrics:[1]},{metrics:[2]},{metric:'aws_revenue',period:'quarterly',verified:true,observations:[1]},{period:'annual',metrics:{revenue:{series:[1]}}}];
            for(const [i,path] of urls.entries()){
                const saved={ticker:'AMZN',...records[i]};
                const value=await readFiling('https://sethistock-api.onrender.com/api/'+path,async()=>{calls++;return saved;});
                if(JSON.stringify(value)!==JSON.stringify(saved))throw Error(path);
            }
            return calls;
        }""")
        assert calls==(0 if repeat else 4),calls
        print('Repeat' if repeat else 'First',calls,'API calls')
    import base64,gzip,json
    for symbol in ('AMZN','AAPL'):
        file=Path('snapshots',symbol+'.txt')
        payload=json.loads(gzip.decompress(base64.b64decode(file.read_bytes())))
        p.route('https://offline.test/snapshots/'+symbol+'.txt',lambda r:r.fulfill(path=file))
        p.reload()
        p.add_script_tag(path='filing-cache.js')
        paths=[k for k,v in payload['data'].items() if v.get('observations',[1])]
        p.evaluate("""async ([now,paths])=>{
            Date.now=()=>now;
            for(const path of paths) {
                await readFiling('https://sethistock-api.onrender.com/api/'+path,async()=>{throw Error('unexpected lookup '+path)});
            }
        }""",[payload['at']+500,paths])
        print(symbol,len(paths),'warm requests served from the bundle')
    browser.close()
