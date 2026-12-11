"""R34-C: original R33 native observation byte replay plus independent interval geometry.
A one-ULP envelope is a challenge hypothesis, NOT a proved prospective Blender bound.
"""
import base64, gzip, hashlib, json, math, sys
from fractions import Fraction as Q
from pathlib import Path

ARCHIVE_SHA='9812f0b1d99a86bb8995f59d54e9d86548cd0760c18908b43058e196a6e13b4e'
IDS=[101,102,103,104,105]
TETS=((0,1,2,3),(0,2,1,4))
MODES=('uniform_shear','region_redistribution')

def need(ok,why):
    if not ok: raise ValueError(why)

def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def digest(x):return sha(b'scp.native.material.capture.v1\0'+canon(x))

def interval(a,b):
    need(a<=b,'invalid interval')
    return (a,b)

def add(a,b):return (a[0]+b[0],a[1]+b[1])
def sub(a,b):return (a[0]-b[1],a[1]-b[0])
def mul(a,b):
    p=[x*y for x in a for y in b];return (min(p),max(p))
def negative(a):return (-a[1],-a[0])
def det3(a,b,c):
    return add(sub(mul(a[0],sub(mul(b[1],c[2]),mul(b[2],c[1]))),mul(a[1],sub(mul(b[0],c[2]),mul(b[2],c[0])))),mul(a[2],sub(mul(b[0],c[1]),mul(b[1],c[0]))))
def det_bound(points,tet):
    a,b,c,d=(points[i] for i in tet)
    x=[sub(b[i],a[i]) for i in range(3)]
    y=[sub(c[i],a[i]) for i in range(3)]
    z=[sub(d[i],a[i]) for i in range(3)]
    return det3(x,y,z)

def ulp32(v):
    # Conservative engineering envelope; zero gets a deliberately generous absolute floor.
    if v==0:return Q(1,2**24)
    return Q(2)**(math.frexp(abs(float(v)))[1]-24)

def expected(mode,tick):
    t=Q(tick,16)
    b=[(Q(0),Q(0),Q(0)),(Q(1,4),Q(0),Q(0)),(Q(0),Q(1,4),Q(0)),(Q(0),Q(0),Q(1,8)),(Q(0),Q(0),Q(-1,8))]
    if mode=='uniform_shear':return [(x+z*t/4,y,z) for x,y,z in b]
    if mode=='region_redistribution':return b[:3]+[(Q(0),Q(0),(1+t/2)/8),(Q(0),Q(0),(-1+t/2)/8)]
    raise ValueError('bad mode')

def audit(records):
    need(type(records) is list and len(records)==34,'original census')
    prev='';nonexact=0;half_fail=0;full_fail=0;positive=0;clock=0
    for rec,(mode,tick) in zip(records,((m,t) for m in MODES for t in range(17))):
        need(type(rec) is dict and set(rec)=={'prev','observation','sha256'},'chain schema')
        need(rec['prev']==prev and rec['sha256']==digest({'prev':prev,'observation':rec['observation']}),'chain integrity')
        prev=rec['sha256'];row=rec['observation']
        need(row['fixture']==mode and row['tick']==tick and row['fps']==24 and row['seconds']==str(Q(tick,192)),'physical clock')
        need(row['source_ids']==IDS and row['scope']=='evaluated_local_geometry','geometry/source identity')
        got=[tuple(Q(v) for v in x) for x in row['vertices']]
        want=expected(mode,tick)
        need(len(got)==5 and all(len(x)==3 for x in got),'vertex schema')
        pts=[]
        for p,q in zip(got,want):
            bound=[]
            for actual,authored in zip(p,q):
                delta=abs(actual-authored);rad=ulp32(actual)
                nonexact+=delta!=0;half_fail+=delta>rad/2;full_fail+=delta>rad
                bound.append(interval(actual-rad,actual+rad))
            pts.append(bound)
        for tet in TETS:
            lo,hi=det_bound(pts,tet)
            need(lo>0,'unproved local orientation/volume')
            positive+=1
        clock+=1
    need(full_fail==0 and nonexact==8 and positive==68,'original observation regression')
    # Designed geometry with nominally positive J cannot be certified near collapse.
    small=[[(v,v) for v in p] for p in expected('uniform_shear',0)]
    small[3][2]=interval(Q(1,10**9)-ulp32(0),Q(1,10**9)+ulp32(0))
    a,b=det_bound(small,TETS[0]);need(a<0<b,'uncertain collapse falsely certified')
    # Deliberately inverted orientation must be rejected even with uncertainty.
    inverted=[[(v,v) for v in p] for p in expected('uniform_shear',0)]
    inverted[3][2]=interval(Q(-1,8),Q(-1,8))
    a,b=det_bound(inverted,TETS[0]);need(b<0,'inversion not detected')
    return dict(records=clock,vertices=5*clock,local_tets=positive,nonexact_coordinates=nonexact,half_ulp_failures=half_fail,one_ulp_failures=full_fail,near_collapse='UNKNOWN',orientation_flip='NEGATIVE',final_chain_sha256=prev)

def synthetic():
    points=[[(v-ulp32(v),v+ulp32(v)) for v in x] for x in expected('uniform_shear',0)]
    need(all(det_bound(points,t)[0]>0 for t in TETS),'positive test')
    print(json.dumps(dict(lane='observation',synthetic_intervals=2,scope='not native evidence'),sort_keys=True))

def main():
    if len(sys.argv)==2 and sys.argv[1]=='--synthetic':return synthetic()
    need(len(sys.argv)==2,'supply pinned original R33 .gz.b64')
    encoded=Path(sys.argv[1]).read_text().strip()
    archive=base64.b64decode(encoded,validate=True)
    need(sha(archive)==ARCHIVE_SHA,'original archive SHA mismatch')
    raw=gzip.decompress(archive);records=json.loads(raw)
    need(canon(records)==raw,'original raw canonical-byte mismatch')
    result=audit(records)
    print(json.dumps(dict(lane='observation',archive_sha256=sha(archive),raw_sha256=sha(raw),**result),sort_keys=True))
if __name__=='__main__':main()
