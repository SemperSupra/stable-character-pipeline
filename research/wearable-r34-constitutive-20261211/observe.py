"""R34-C corrective: fail-closed original R33 native observation-bound replay.

This original finite 34-record archived fixture can tolerate one IEEE binary32 ULP
*at the exact authored reference* only on a moving shear-tip x coordinate.
The tolerance is retrospective for this fixture, not a Blender-wide guarantee.
An observed-coordinate ULP changes at binade boundaries and is not equivalent.
No physical/material/character acceptance follows.
"""
import base64
import copy
import gzip
import hashlib
import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ARCHIVE_SHA = '9812f0b1d99a86bb8995f59d54e9d86548cd0760c18908b43058e196a6e13b4e'
R33_SOURCE_REVISION = 'd380e975392161c14e9b39b564dfc7b69bf6f942'
IDS = [101, 102, 103, 104, 105]
FACES = [[1,2,3],[0,3,2],[0,1,3],[2,1,4],[0,4,1],[0,2,4]]
TETS = ((0,1,2,3),(0,2,1,4))
MODES = ('uniform_shear','region_redistribution')
FIELDS = {'revision','fixture','tick','fps','seconds','source_ids','faces','vertices','scope'}


def need(ok,why):
    if not ok:
        raise ValueError(why)


def canon(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def sha(x):
    return hashlib.sha256(x).hexdigest()


def digest(x):
    return sha(b'scp.native.material.capture.v1\0'+canon(x))


def attach(rows):
    prior=''
    out=[]
    for r in rows:
        item={'prev':prior,'observation':r}
        h=digest(item)
        out.append({**item,'sha256':h})
        prior=h
    return out


def interval(a,b):
    need(a<=b,'invalid interval')
    return a,b


def add(a,b):return a[0]+b[0],a[1]+b[1]
def sub(a,b):return a[0]-b[1],a[1]-b[0]
def mul(a,b):
    v=[x*y for x in a for y in b]
    return min(v),max(v)

def det3(a,b,c):
    return add(sub(mul(a[0],sub(mul(b[1],c[2]),mul(b[2],c[1]))),mul(a[1],sub(mul(b[0],c[2]),mul(b[2],c[0])))),mul(a[2],sub(mul(b[0],c[1]),mul(b[1],c[0]))))

def det_bound(points,tet):
    a,b,c,d=(points[i] for i in tet)
    x=[sub(b[i],a[i]) for i in range(3)]
    y=[sub(c[i],a[i]) for i in range(3)]
    z=[sub(d[i],a[i]) for i in range(3)]
    return det3(x,y,z)


def ulp32(v):
    # Only nonzero normal powers-of-two in the authored active coordinate set.
    need(v!=0,'zero coordinate tolerance forbidden')
    return Q(2)**(math.frexp(abs(float(v)))[1]-24)


def expected(mode,tick):
    t=Q(tick,16)
    b=[(Q(0),Q(0),Q(0)),(Q(1,4),Q(0),Q(0)),(Q(0),Q(1,4),Q(0)),(Q(0),Q(0),Q(1,8)),(Q(0),Q(0),Q(-1,8))]
    if mode=='uniform_shear':
        return [(x+z*t/4,y,z) for x,y,z in b]
    if mode=='region_redistribution':
        return b[:3]+[(Q(0),Q(0),(1+t/2)/8),(Q(0),Q(0),(-1+t/2)/8)]
    raise ValueError('bad mode')


def signed6(v,tet):
    pts=[[(u,u) for u in p] for p in v]
    a,b=det_bound(pts,tet)
    need(a==b,'point determinant not exact')
    return a


def audit(records,require_original_census=True):
    need(type(records) is list and len(records)==34,'original census')
    prev='';nonexact=0;half_fail=0;old_ulp_misses=0;positive=0;global_false=0
    old_binade_examples=[]
    for rec,(mode,tick) in zip(records,((m,t) for m in MODES for t in range(17))):
        need(type(rec) is dict and set(rec)=={'prev','observation','sha256'},'chain schema')
        need(rec['prev']==prev and rec['sha256']==digest({'prev':prev,'observation':rec['observation']}),'chain integrity')
        prev=rec['sha256'];row=rec['observation']
        need(type(row) is dict and set(row)==FIELDS,'observation schema')
        need(row['revision']==R33_SOURCE_REVISION and row['fixture']==mode and type(row['tick']) is int and row['tick']==tick,'revision/fixture identity')
        need(type(row['fps']) is int and row['fps']==24 and row['seconds']==str(Q(tick,192)),'physical clock')
        need(row['source_ids']==IDS and row['faces']==FACES and row['scope']=='evaluated_local_geometry','geometry/source identity')
        need(type(row['vertices']) is list and len(row['vertices'])==5 and all(type(p) is list and len(p)==3 and all(type(x) is str for x in p) for p in row['vertices']),'vertex schema')
        got=[tuple(Q(v) for v in x) for x in row['vertices']]
        want=expected(mode,tick)
        pts=[]
        for i,(p,q) in enumerate(zip(got,want)):
            bound=[]
            for axis,(actual,authored) in enumerate(zip(p,q)):
                delta=abs(actual-authored)
                active=(mode=='uniform_shear' and i in (3,4) and axis==0 and authored!=0)
                rad=ulp32(authored) if active else Q(0)
                need(delta<=rad,'out-of-scope or greater-than-reference-ULP coordinate')
                nonexact+=delta!=0
                if active:
                    half_fail+=delta>rad/2
                    if delta>ulp32(actual):
                        old_ulp_misses+=1
                        if len(old_binade_examples)<5:
                            old_binade_examples.append({'tick':tick,'vertex':i,'reference':str(authored),'observed':str(actual),'reference_ulp':str(rad),'observed_ulp':str(ulp32(actual))})
                bound.append(interval(actual-rad,actual+rad))
            pts.append(bound)
        for j,tet in enumerate(TETS):
            lo,hi=det_bound(pts,tet)
            need(lo>0,'unproved local orientation/volume')
            local=signed6(got,tet)*128
            target=Q(1) if mode=='uniform_shear' else (Q(1)+Q(tick,32) if j==0 else Q(1)-Q(tick,32))
            need(local==target,'native local determinant not equal authored reference')
            positive+=1
            if local!=1:global_false+=1
    if require_original_census:
        need(nonexact==8 and positive==68,'original coordinate census regression '+str(nonexact)+'/'+str(positive))
    # A tiny footprint with nonzero nominal J remains non-certifiable under explicitly uncertain coordinate.
    near=[[(v,v) for v in p] for p in expected('uniform_shear',0)]
    near[3][2]=interval(Q(1,10**9)-Q(1,2**24),Q(1,10**9)+Q(1,2**24))
    lo,hi=det_bound(near,TETS[0]);need(lo<0<hi,'near collapse falsely certified')
    flipped=[[(v,v) for v in p] for p in expected('uniform_shear',0)]
    flipped[3][2]=interval(Q(-1,8),Q(-1,8))
    lo,hi=det_bound(flipped,TETS[0]);need(hi<0,'inversion not detected')
    return {'records':len(records),'vertices':5*len(records),'local_tets':positive,'nonexact_coordinates':nonexact,'half_reference_ulp_misses':half_fail,'old_observed_ulp_false_rejects':old_ulp_misses,'binade_examples':old_binade_examples,'global_only_false_accept_regions':global_false,'near_collapse':'UNKNOWN','orientation_flip':'NEGATIVE','chain_sha256':prev}


def controls(records):
    # Each changed row gets a consistent new hash chain. Tests must reject semantic corruption,
    # not merely fail because the old digest no longer matches.
    def mutate(name,op):
        rows=[copy.deepcopy(x['observation']) for x in records]
        op(rows)
        try:
            audit(attach(rows),require_original_census=False)
        except (ValueError,TypeError,ZeroDivisionError):
            return name
        raise RuntimeError('false acceptance: '+name)
    operations=[
        ('wrong_revision',lambda r:r[4].__setitem__('revision','0'*40)),
        ('stale_clock',lambda r:r[4].__setitem__('seconds','1/192')),
        ('bad_frame_type',lambda r:r[4].__setitem__('fps',24.0)),
        ('duplicate_source_id',lambda r:r[4]['source_ids'].__setitem__(1,101)),
        ('rewound_faces',lambda r:r[4]['faces'].reverse()),
        ('new_field',lambda r:r[4].__setitem__('measured_contact_force_n',0)),
        ('wrong_scope',lambda r:r[4].__setitem__('scope','native_force')),
        ('zero_coordinate_drift',lambda r:r[0]['vertices'][3].__setitem__(0,'1/1099511627776')),
        ('over_reference_ulp',lambda r:r[4]['vertices'][3].__setitem__(0,str(Q(1,128)+4*ulp32(Q(1,128))))),
        ('regional_deformation',lambda r:r[22]['vertices'][3].__setitem__(2,'1/4')),
    ]
    passed=[mutate(n,f) for n,f in operations]
    malformed=copy.deepcopy(records)
    malformed[3]['prev']='0'*64
    try:audit(malformed,require_original_census=False)
    except ValueError:passed.append('untrusted_predecessor')
    else:raise RuntimeError('untrusted predecessor accepted')
    return passed


def synthetic():
    for t in TETS:
        points=[[(v,v) for v in p] for p in expected('uniform_shear',0)]
        need(det_bound(points,t)[0]>0,'positive point oracle')
    print(json.dumps({'lane':'observation','synthetic_tets':len(TETS),'scope':'local source-only, not original native readback'},sort_keys=True))


def main():
    if len(sys.argv)==2 and sys.argv[1]=='--synthetic':return synthetic()
    need(len(sys.argv)==2,'supply pinned original R33 .gz.b64')
    encoded=Path(sys.argv[1]).read_text().strip()
    archive=base64.b64decode(encoded,validate=True)
    need(sha(archive)==ARCHIVE_SHA,'original archive SHA mismatch')
    raw=gzip.decompress(archive);records=json.loads(raw)
    need(canon(records)==raw,'original raw canonical-byte mismatch')
    result=audit(records)
    result['negative_controls']=controls(records)
    print(json.dumps({'lane':'observation','archive_sha256':sha(archive),'raw_sha256':sha(raw),**result},sort_keys=True))

if __name__=='__main__':main()
