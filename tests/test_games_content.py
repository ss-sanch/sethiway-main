"""Check each numeric answer against the case inputs in the same units as the question."""
import json
import subprocess
from math import floor, isclose
from pathlib import Path

source = 'global.window=global;require("./courses.js");console.log(JSON.stringify(SethiCourses))'
courses=json.loads(subprocess.check_output(['node','-e',source]))
bank=[l for c in courses for u in c['units'] for l in u['lessons']]
assert len(courses)==6 and all(len(c['units'])==3 for c in courses)
assert all(len(u['lessons'])==4 for c in courses for u in c['units'])
assert len({l['id'] for l in bank})==72
assert all(len(l['questions'])==5 for l in bank)
qs=[q for l in bank for q in l['questions']]
assert len({q['title'] for q in qs})==360
assert all(q['why'] and (q['kind']=='number' or len(set(q['options']))==len(q['options'])>=3) for q in qs)
sql=Path('games-league.sql').read_text()
for l in bank:
    assert sql.count("'learn-"+l['id']+"'")==1,l['id']
expected=[
    # Money
    1800-300,1500-600,550+20+180+50,180*.1,480-120,360/6,(480*.9-120)/6,
    25*3,110+45+75,floor((260-110-85)/3),
    500*.04,500*.04*3,90/3/500*100,200*1.1,220*.1,200*1.1**2,110-100,110-105,110-100,
    1000*1.1,1000*1.05**2,1000*1.05**2-1100,12*55,12*55+12,12*55+12-600,500*.02,500*1.02-60,450*.02,
    100-400+600-60,400-100,90*12,15*12-160,90*12-800-15*12,
    # Markets
    45-40,4/40*100,20/100*100,20/80*100,5/50*100,12/200*100,10-8,11/110*100,108-100,
    (10.1-9.9)*100,(10.1+9.9)/2,50*.2,40,40*10+60*11,1060/100,50,80-50,50*16+30*18+4,
    39+3-40,2/40*100,3/40*100,12*4,80/4,.4/2*100,.1/2.5*100,20*4,20*1,80+20-10,
    # Company
    200*3,200*1,600/2.5,2000-800,1200/2000*100,1200-900,15-9,180/6,40*6-180,180/5,100*.8,80*10,80*6-420,
    900,300,900-300,400+250-150,400+250-200,900-350,900-350-200+150,60+50-20,100-90,
    20+60+40,50+10,120-60,10+30+60,100/50,40/50,50-10,24/6,75-15,3*6,20-8,12/3,8+10-14,
    # Economics
    110-100,5.5/110*100,115.5-100,.4*10,.4*10+0,.4*10+.6*5,100*200,110*220,10/100*100,
    100/2000*100,2000/100,2100/105,110*20,4.25-4,.25*100,4.25-.75,.5*100,.25*100,
    120000*.04/12,120000*.05/12,100/400*100,100*1.32,.12/1.2*100,660/1.32,1500/1.25,1500/1.5,
    12000/1.2,12000/1.25,12000-10000,24000/2,12000/1.2,10000+12000,
    # Risk
    3000+1500+500,3000/5000*100,500/5000*100,.6*10,.6*10-.4*5,2000*.04,.5*20,.3*10,10+3+20,
    5000*.2,3000*.1,10000+1000-300,4000*.25,600/.25,2400/20000*100,2000/100000*100,100-95,
    25000*.12,15000*.04,10000*.05,3000+600-500,7200/12000*100,12000/2,7200-4800,10000/5000,9000-5000,
    5000/10000*100,12-4,(12-4)/20,(8-4)/8,8000/40000*100,8000-.15*40000,6000*.3,
    # Valuation
    12/6,30/2,30/4,10*8,30-10,80+30-10,120/20,150/30,15*8,120-30,90/6,3/12*100,
    121/1.1,121/1.1**2,110/1.1,110/1.1+121/1.1**2,200-180,8-2,6/.06,6/.05,90+30,6/120*100,8-5,
    100*.06,6/120*100,100+5,105/1.05,2*.5,10000*.005*8,.6*2+.4*7,4*.25,40000*7*.0025
]
actual=[q for q in qs if q['kind']=='number']
for q, answer in zip(actual,expected,strict=True):
    assert isclose(q['answer'],answer), (q,answer)
print(len(actual),'numeric answers, 360 distinct prompts, 72 unique lesson IDs and league coverage passed')
