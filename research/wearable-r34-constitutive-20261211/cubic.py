"""R34-A: independent exact cubic determinant/region falsifiers (synthetic only)."""
from fractions import Fraction as Q
from itertools import product
import json

def need(ok, why):
    if not ok: raise ValueError(why)

def det(a,b,c):
    return a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0])

def coeff(start,end):
    delta=[tuple(y-x for x,y in zip(a,b)) for a,b in zip(start,end)]
    p=[Q(0)]*4
    for bits in product((0,1), repeat=3):
        p[sum(bits)]+=det(*[delta[i] if bits[i] else start[i] for i in range(3)])
    return tuple(p)

def bernstein(p):
    a,b,c,d=p
    return (a,a+b/3,a+2*b/3+c/3,a+b+c+d)

def divide(b):
    rows=[list(b)]
    while len(rows[-1])>1:
        row=rows[-1]
        rows.append([(x+y)/2 for x,y in zip(row,row[1:])])
    return tuple(row[0] for row in rows),tuple(row[-1] for row in reversed(rows))

def classify(b,depth):
    if min(b)>0:return 'PROVED_POSITIVE'
    if max(b)<0 or b[0]<0 or b[-1]<0:return 'INVERTED'
    if b[0]==0 or b[-1]==0:return 'ZERO_OR_INVERTED'
    if depth==0:return 'UNKNOWN'
    l,r=divide(b); a=classify(l,depth-1); c=classify(r,depth-1)
    if 'INVERTED' in (a,c):return 'INVERTED'
    if 'ZERO_OR_INVERTED' in (a,c):return 'ZERO_OR_INVERTED'
    if a==c=='PROVED_POSITIVE':return a
    return 'UNKNOWN'

def diagonal(start,end):
    return [tuple(Q(v) if j==i else Q(0) for j in range(3)) for i,v in enumerate(start)], [tuple(Q(v) if j==i else Q(0) for j in range(3)) for i,v in enumerate(end)]

def run():
    cases=[
        ('cubic_positive', (1,1,1), (2,3,4), 'PROVED_POSITIVE'),
        ('cubic_endpoints_hide_inversion', (1,1,1), (-2,Q(-1,2),2), 'INVERTED'),
        ('cubic_touch_inside', (1,1,1), (-1,-1,2), 'ZERO_OR_INVERTED'),
        ('cubic_negative_endpoint', (1,1,1), (-2,2,3), 'INVERTED'),
    ]
    rows=[]; probes=0
    for name,s,e,want in cases:
        a,b=diagonal(s,e);p=coeff(a,b);ctrl=bernstein(p)
        need(p[3]!=0,'missing nonzero cubic term: '+name)
        for k in range(129):
            t=Q(k,128)
            observed=det(*[tuple(x+t*(y-x) for x,y in zip(u,v)) for u,v in zip(a,b)])
            power=sum(v*t**i for i,v in enumerate(p))
            need(observed==power,'independent direct determinant mismatch')
            need(min(ctrl)<=observed<=max(ctrl),'Bernstein hull violation')
            probes+=1
        status=classify(ctrl,8)
        need(status==want,'incorrect certificate '+name+': '+status)
        if 'endpoints_hide' in name:
            need(ctrl[0]>0 and ctrl[-1]>0 and det(*[tuple(x+(y-x)/2 for x,y in zip(u,v)) for u,v in zip(a,b)])<0,'failed interior counterexample')
        rows.append(dict(name=name,status=status,cubic=str(p[3]),endpoints=[str(ctrl[0]),str(ctrl[-1])]))
    # Separate local signed-J constraints cannot be replaced by aggregate volume.
    regions=0;bad=0
    for magnitude in (Q(0),Q(1,2),Q(1),Q(3,2)):
        for t in (Q(0),Q(1,4),Q(1,2),Q(3,4),Q(1)):
            j1=1+magnitude*t;j2=1-magnitude*t
            need(j1+j2==2,'aggregate invariant')
            regions+=1;bad+=(j1!=1 or j2!=1)
    # A bounded, low-depth certificate must not silently report safe.
    eps=Q(1,10**18)
    a=[(Q(1),-eps,0),(eps,Q(1),0),(0,0,1)]
    b=[(-Q(1),-eps,0),(eps,-Q(1),0),(0,0,2)]
    unresolved=classify(bernstein(coeff(a,b)),0)
    need(unresolved=='UNKNOWN','near-degenerate profile must remain unknown')
    print(json.dumps(dict(lane='cubic',trajectories=len(rows),nonzero_cubic=len(rows),independent_probes=probes,regional_cases=regions,aggregate_false_accepts=bad,unresolved=unresolved,rows=rows),sort_keys=True))
if __name__=='__main__':run()
