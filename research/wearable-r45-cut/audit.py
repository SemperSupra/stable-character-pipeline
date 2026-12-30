import json,sys
from pathlib import Path
from cuts import CUTS,HISTORY,PLANS
from audit import read,need,summary,sub,gap
sys.path.insert(0,str(HISTORY.parent/'wearable-r40-isolation'))
import factors
cut,root=sys.argv[1:]
factors.EASE=CUTS[cut]
result={'cut':cut,'mm':factors.EASE,'mesh':{},'sha':{}}
rows={}
for p in PLANS:
    for n in (2,3):
        k=f'{cut}-{n}-{p}'
        r=read(Path(root)/(k+'.bin'),n,'24','010',p)
        c=next(x for x in factors.plan(f'relief-{n}-24') if x['forces']=='010')
        rest,faces,pins=factors.mesh(c)
        need(gap(r['x'],rest)<1e-7,'cut')
        rows[n,p]=r
        result['sha'][k]=r['sha']
        need(gap(rows[n,'08']['s'],r['s'])<1e-7 and gap(rows[n,'08']['r'],r['r'])<1e-6,'command')
    result['mesh'][p]=summary(sub(rows[2,p]['p'],rows[3,p]['p']))
print(json.dumps(result,sort_keys=True))
