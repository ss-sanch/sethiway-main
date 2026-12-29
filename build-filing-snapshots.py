"""Build compressed public filing bundles before deployment. Refresh with no arguments."""
import sys, json, gzip, base64, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
from urllib.parse import urlencode
METRICS='revenue,net_income,ebitda,gross_margin,operating_margin,net_margin,operating_cash_flow,free_cash_flow,capex,cash,debt,shares'
def load(path):
    if '--offline' in sys.argv:
        return json.loads((Path('filings')/(path.replace('/','_').replace('?','_')+'.json')).read_text())
    with urlopen('https://sethistock-api.onrender.com/api/'+path,timeout=90) as r:
        return json.load(r)
for ticker,keys in [('AMZN',['aws','advertising_services','international']),('AAPL',['iphone','services','wearables_home_accessories'])]:
    base='drivers/'+ticker
    paths=[base,base+'/coverage']
    for period in ['quarterly','annual']:
        paths.extend('sec/'+ticker+'/fundamentals/series?'+urlencode(dict(period=period,metrics=m,limit=n)) for m,n in [(METRICS,200),('revenue',40),('ebitda',5)] if not ('--offline' in sys.argv and m=='ebitda'))
        paths.extend(base+'/history/'+k+'_revenue?filings=16&period='+period+'&limit=40' for k in keys)
    with ThreadPoolExecutor(3) as pool:
        data=dict(zip(paths,pool.map(load,paths)))
    assert all(v.get('ticker')==ticker for v in data.values())
    packed=json.dumps(dict(at=int(time.time()*1000),data=data),separators=(',',':')).encode()
    Path('snapshots').mkdir(exist_ok=True)
    Path('snapshots',ticker+'.txt').write_text(base64.b64encode(gzip.compress(packed,mtime=0)).decode()+'\n')
