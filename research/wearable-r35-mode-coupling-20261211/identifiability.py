#!/usr/bin/env python3
"""R35-D: independent diagnostic on R34 public native coupon result.

The transcribed JSON snapshot and pinned SHA prevent accidental drift, but are
NOT an independent GitHub provider signature; the archived log is authoritative.
"""
import copy, hashlib, json, math, sys
from pathlib import Path
SNAPSHOT_SHA='616d9e3284ac8da1b1c46e7ac890be83640942fcefa187dfbc422883983c27f0'
JOB_ID=150043580952
HEAD_SHA='a06ea50a43fa06518bee084c62330f9b0621cd8e'
STDOUT_SHA='dcde8577a4292ba1122c91d329acbb09410315425c3c49ef8b8edf7b9c7cde93'
NAMES=['baseline','tension_stiffness','compression_stiffness','shear_stiffness','bending_stiffness']

def need(ok,why):
    if not ok: raise ValueError(why)

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'

def validate(d):
    need(type(d) is dict and set(d)=={'source','repository','head_sha','job_id','job_stdout_sha256','blender','scope','cases'},'snapshot fields')
    need(d['source']=='original_public_actions_log_parsed_numeric_snapshot','source origin')
    need(d['repository']=='SemperSupra/stable-character-pipeline' and d['head_sha']==HEAD_SHA,'candidate identity')
    need(type(d['job_id']) is int and d['job_id']==JOB_ID and d['job_stdout_sha256']==STDOUT_SHA,'job log identity')
    need(d['blender']=='5.2.5 LTS' and type(d['scope']) is str,'environment')
    need(type(d['cases']) is list and len(d['cases'])==5,'case census')
    for i,c in enumerate(d['cases']):
        need(type(c) is dict and set(c)=={'parameter','delta'} and c['parameter']==NAMES[i],'case identity')
        need(type(c['delta']) is list and len(c['delta'])==4 and all(type(x) is float and math.isfinite(x) for x in c['delta']),'finite gauges')
    return [c['delta'] for c in d['cases']]

def norm(x):return math.sqrt(math.fsum(v*v for v in x))
def dot(x,y):return math.fsum(a*b for a,b in zip(x,y))

def audit(d):
    r=validate(d);base=r[0]
    columns=[[b-a for b,a in zip(v,base)] for v in r[1:]]
    norms=[norm(c) for c in columns]
    # Observable in THIS axial experiment, not a physical parameter-ID claim.
    candidates=[i for i,n in enumerate(norms) if n>1e-8]
    need(candidates==[0,1] and norms[2]==0 and norms[3]==0,'source axial null controls changed')
    a,b=columns[:2]
    cs=dot(a,b)/(norm(a)*norm(b))
    cs=max(-1.,min(1.,cs))
    angle=math.degrees(math.acos(cs))
    cond=math.sqrt((1+abs(cs))/(1-abs(cs)))
    need(.5<angle<2. and cond>100.,'insufficiently conditioned reference')
    # Independent Gram-Schmidt noncollinearity witness in original 4-gauge units.
    projection=dot(b,a)/dot(a,a)
    orthogonal=[y-projection*x for x,y in zip(a,b)]
    residual=norm(orthogonal)
    need(residual>0 and residual<.03*norm(b),'near-collinear actual gauges')
    mutated=[]
    def reject(name,fun):
        t=copy.deepcopy(d);fun(t)
        try:validate(t)
        except ValueError:mutated.append(name)
        else:raise ValueError('invalid delivery accepted: '+name)
    reject('wrong_source',lambda x:x.__setitem__('repository','wrong/repo'))
    reject('wrong_job',lambda x:x.__setitem__('job_id',JOB_ID+1))
    reject('stale_head',lambda x:x.__setitem__('head_sha','0'*40))
    reject('swapped_labels',lambda x:x['cases'][1].__setitem__('parameter','bending_stiffness'))
    reject('duplicate_case',lambda x:x['cases'].append(copy.deepcopy(x['cases'][-1])))
    reject('nonfinite',lambda x:x['cases'][0]['delta'].__setitem__(1,float('nan')))
    reject('wrong_count',lambda x:x['cases'][0]['delta'].pop())
    reject('wrong_stdout',lambda x:x.__setitem__('job_stdout_sha256','0'*64))
    # A numerical mutation may still satisfy shape; canonical byte hash must
    # reject it at the immutable fixture boundary.
    changed=copy.deepcopy(d);changed['cases'][1]['delta'][0]+=1e-3
    need(hashlib.sha256(canonical(changed)).hexdigest()!=SNAPSHOT_SHA,'false immutable fixture')
    need(len(mutated)==8,'negative control census')
    return dict(lane='identifiability',source_job=JOB_ID,source_head=HEAD_SHA,source_stdout_sha256=STDOUT_SHA,
        observation_gauges=4,param_changes=4,observed_above_1e_8=len(candidates),null_in_this_axial_experiment=2,
        normalized_sensitivity_angle_deg=angle,normalized_two_column_condition=cond,
        transverse_column_residual_norm=residual,sensitivity_norms=dict(zip(NAMES[1:],norms)),
        rejected_bad_deliveries=mutated,forged_readback_false_identifications=2,
        scope='actual public Blender R34 axial-mode evidence, not independent material calibration; snapshot/source digest not provider signature')

def main():
    need(len(sys.argv)==2,'supply exact pinned R34 reduced original log snapshot')
    raw=Path(sys.argv[1]).read_bytes()
    need(hashlib.sha256(raw).hexdigest()==SNAPSHOT_SHA,'snapshot bytes mismatch')
    d=json.loads(raw);need(raw==canonical(d),'noncanonical snapshot')
    print(json.dumps(audit(d),sort_keys=True,allow_nan=False))
if __name__=='__main__':main()
