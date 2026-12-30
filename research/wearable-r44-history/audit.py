"""Recompute signed path strain, in percentage points, from raw geometry."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
from capture import plans

def need(ok,msg):
    if not ok:
        raise ValueError(msg)

def paths(x,n):
    w=24*n
    return [sum(math.dist(x[j*n*w+(s*n+k)%w],x[j*n*w+(s*n+k+1)%w])
                for k in range(n)) for j in (2,3,4) for s in range(24)]

def sub(a,b):
    return [x-y for x,y in zip(a,b,strict=True)]

def summary(delta):
    k=max(range(len(delta)),key=lambda i:abs(delta[i]))
    return [round(delta[k],6),1+k//72,2+k%72//24,k%24,sum(abs(x)>5 for x in delta)]

def read(file,n,q,bits,plan):
    raw=file.read_bytes()
    h,data=raw.split(b'\n',1)
    h=json.loads(h)
    c=h['case']
    need(h['build']=='5f2fd03c4701' and h['blender']==[5,2,5] and h['fps']==24 and h['units_m']==1,'runtime')
    need(c['id']==f'relief-{n}-{q}-{bits}' and c['mesh']==n and c['forces']==bits and c['plan']==plan and c['rim']==('corrected' if (q,bits)==('12','111') else 'direct'),'case')
    need(h['settings']['quality']==int(q) and h['collision'] and h['collider'],'settings')
    w=24*n
    v=w*(10*n+1)
    faces=[[i,i-i%w+(i+1)%w,i-i%w+(i+1)%w+w,i+w] for i in range(v-w)]
    need(h['faces']==faces and len(h['pins'])==w,'topology')
    count=36 if plan=='08' else 72
    stride=4+12*(720+v)+len(faces)
    need(len(data)==stride*count,'size')
    strain=[]; support=[]; pins=[]
    for i in range(count):
        block=data[i*stride:(i+1)*stride]
        need(struct.unpack_from('<I',block)[0]==i+1 and max(block[-len(faces):])<=1,'frame')
        pts=list(struct.iter_unpack('<fff',block[4:-len(faces)]))
        need(all(math.isfinite(z) for p in pts for z in p),'finite')
        skin,x=pts[:720],pts[720:]
        if not i:
            rest=paths(x,n)
            base=x
            radius=[math.hypot(*p[:2]) for p in skin]
        amp=int(plan[0 if count==72 and i<36 else 1])*int(bits[1])
        actual=max(math.hypot(*p[:2])-r for p,r in zip(skin,radius))
        need(abs(actual*1000-amp*math.sin(math.pi*(i%36)/36)**2)<.0001,'pulse')
        if i>=count-36:
            support.extend(skin)
            pins.extend(x[k] for k in h['pins'])
            strain.extend(100*(a/b-1) for a,b in zip(paths(x,n),rest,strict=True))
    return dict(p=strain,s=support,r=pins,x=base,pid=c['pid'],sha=hashlib.sha256(raw).hexdigest(),
                payload=hashlib.sha256(data).hexdigest(),settings=h['settings'])

def gap(a,b):
    return max(math.dist(x,y) for x,y in zip(a,b,strict=True))

def audit(lane,root):
    q,bits=lane.split('-')
    rows={}; report={'lane':lane,'cases':{},'mesh':{},'change':{}}
    for plan in plans(bits):
        for n in (2,3):
            key=f'{n}-{plan}'
            row=read(root/f'relief-{n}-{q}-{bits}-{plan}.bin',n,q,bits,plan)
            rows[n,plan]=row
            report['cases'][key]={k:row[k] for k in ('sha','pid','payload')}
            ref=rows[n,'68']
            need(row['x']==ref['x'] and row['settings']==ref['settings'],'rest or settings')
            if plan not in ('66','86'):
                need(gap(row['s'],ref['s'])<1e-7 and gap(row['r'],ref['r'])<1e-6,'matched boundary')
        need(rows[2,plan]['s']==rows[3,plan]['s'],'support across mesh')
        report['mesh'][plan]=summary(sub(rows[2,plan]['p'],rows[3,plan]['p']))
    need(len({r['pid'] for r in rows.values()})==len(rows),'process reuse')
    if bits!='000':
        for a,b in [('68r','68'),('88','68'),('68','08'),('88','08'),('86','66')]:
            changes=[]
            for n in (2,3):
                x,y=rows[n,a],rows[n,b]
                need(gap(x['s'],y['s'])<1e-7 and gap(x['r'],y['r'])<1e-6,'command')
                changes.append(sub(x['p'],y['p']))
            report['change'][a+'-'+b]=[summary(z) for z in changes+[sub(*changes)]]
    return report

if __name__=='__main__':
    print(json.dumps(audit(sys.argv[1],Path(sys.argv[2])),sort_keys=True,allow_nan=False))
