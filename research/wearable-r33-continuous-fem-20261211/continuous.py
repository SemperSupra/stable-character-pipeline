"""Exact continuous determinant controls for affine tetra vertex paths."""
from fractions import Fraction as F
from itertools import product
import json

def need(ok,msg):
    if not ok: raise ValueError(msg)
def det(a,b,c):
    return a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0])
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def lerp(a,b,t):return tuple(x+t*(y-x) for x,y in zip(a,b))
def power(a,b):
    d=[sub(y,x) for x,y in zip(a,b)]
    coeff=[F(0)]*4
    for mask in product((0,1),repeat=3):
        coeff[sum(mask)]+=det(*[d[i] if m else a[i] for i,m in enumerate(mask)])
    return coeff
def bernstein(p):
    a,b,c,d=p
    return (a,a+b/3,a+2*b/3+c/3,a+b+c+d)
def split(b):
    layers=[list(b)]
    while len(layers[-1])>1:
        row=layers[-1];layers.append([(x+y)/2 for x,y in zip(row,row[1:])])
    return tuple(r[0] for r in layers),tuple(r[-1] for r in reversed(layers))
def classify(b,budget):
    if min(b)>0:return "POSITIVE"
    if max(b)<0 or b[0]<0 or b[-1]<0:return "INVERSION"
    if b[0]==0 or b[-1]==0:return "ZERO_OR_INVERSION"
    if budget==0:return "UNKNOWN"
    left,right=split(b)
    result=(classify(left,budget-1),classify(right,budget-1))
    if "INVERSION" in result:return "INVERSION"
    if "ZERO_OR_INVERSION" in result:return "ZERO_OR_INVERSION"
    if result==("POSITIVE","POSITIVE"):return "POSITIVE"
    return "UNKNOWN"
def mat(rows):return tuple(tuple(F(x) for x in col) for col in zip(*rows))
I=mat(((1,0,0),(0,1,0),(0,0,1)))
def run():
    fixtures=[
      ("identity",I,I,"POSITIVE"),
      ("shear",I,mat(((1,2,0),(0,1,3),(0,0,1))),"POSITIVE"),
      ("positive_endpoints_invert",I,mat(((-2,0,0),(0,F(-1,2),0),(0,0,1))),"INVERSION"),
      ("touch",I,mat(((-1,0,0),(0,-1,0),(0,0,1))),"ZERO_OR_INVERSION"),
      ("curved_positive",mat(((F(-1,2),F(-1,10),0),(F(1,10),F(-1,2),0),(0,0,1))),mat(((F(1,2),F(-1,10),0),(F(1,10),F(1,2),0),(0,0,1))),"POSITIVE"),
      ("unresolved_tiny_margin",mat(((F(-1,3),F(-1,1000000),0),(F(1,1000000),F(-1,3),0),(0,0,1))),mat(((F(2,3),F(-1,1000000),0),(F(1,1000000),F(2,3),0),(0,0,1))),"UNKNOWN"),
    ]
    rows=[];checks=0
    for name,a,b,expected in fixtures:
        p=power(a,b);be=bernstein(p)
        for i in range(65):
            t=F(i,64);x=det(*[lerp(u,v,t) for u,v in zip(a,b)])
            need(x==sum(c*t**j for j,c in enumerate(p)),"power identity")
            need(min(be)<=x<=max(be),"Bernstein hull")
            checks+=1
        status=classify(be,5)
        need(status==expected,"unexpected classification "+name+":"+status)
        rows.append(dict(name=name,endpoint_positive=be[0]>0 and be[-1]>0,classification=status,coefficients=list(map(str,p))))
    # Shared interface two tets: each height changes in opposite directions.
    # Exact global signed volume is constant, while local tissue regions are not.
    region_cases=0;global_false=0
    for amplitude in (F(0),F(1,2),F(1),F(3,2)):
        for t in (F(0),F(1,4),F(1,2),F(3,4),F(1)):
            j=(1+amplitude*t,1-amplitude*t)
            need(sum(j)==2,"aggregate volume")
            global_false+=j!=(1,1);region_cases+=1
    print(json.dumps(dict(lane="continuous",trajectories=len(rows),exact_sample_checks=checks,region_cases=region_cases,global_only_false_accept=global_false,rows=rows),sort_keys=True))
if __name__=="__main__":run()
