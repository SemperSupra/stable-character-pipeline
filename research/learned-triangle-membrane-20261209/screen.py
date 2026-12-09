#!/usr/bin/env python3
"""Original self-supervised solver on linearized scalar triangle membrane energies."""
import hashlib,json,math,random,statistics,sys

def require(cond,msg):
    if not cond: raise RuntimeError(msg)
def dot(a,b): return math.fsum(x*y for x,y in zip(a,b))
def plus(a,b,t): return [x+t*y for x,y in zip(a,b)]

def sample(seed,nx,ny,tension,contrast,diagonal):
    r=random.Random(seed)
    xy=[((i+(r.uniform(-.13,.13) if 0<i<nx-1 else 0))/(nx-1),
         (j+(r.uniform(-.13,.13) if 0<j<ny-1 else 0))/(ny-1))
        for j in range(ny) for i in range(nx)]
    faces=[]
    for j in range(ny-1):
        for i in range(nx-1):
            a=j*nx+i; b=a+1; c=a+nx; d=c+1
            if (i+j+diagonal)%2: faces.extend(((a,b,c),(b,d,c)))
            else: faces.extend(((a,b,d),(a,d,c)))
    free=[j*nx+i for j in range(ny) for i in range(1,nx)]
    ids={node:i for i,node in enumerate(free)}
    n=len(free); rows=[{} for _ in free]; mass=[0.]*n; triangles=[]
    def add(i,j,v):
        if i in ids and j in ids:
            a,b=ids[i],ids[j]; rows[a][b]=rows[a].get(b,0.)+v
    for tri in faces:
        p,q,s=[xy[k] for k in tri]
        det=(q[0]-p[0])*(s[1]-p[1])-(q[1]-p[1])*(s[0]-p[0])
        require(det>1e-10,"degenerate oriented triangle")
        area=det/2
        gx=[(q[1]-s[1])/det,(s[1]-p[1])/det,(p[1]-q[1])/det]
        gy=[(s[0]-q[0])/det,(p[0]-s[0])/det,(q[0]-p[0])/det]
        kx=tension*r.uniform(.8,1.2); ky=tension*contrast*r.uniform(.8,1.2)
        triangles.append((tri,area,kx,ky))
        for u,i in enumerate(tri):
            if i in ids: mass[ids[i]]+=area/3
            for v,j in enumerate(tri): add(i,j,area*(kx*gx[u]*gx[v]+ky*gy[u]*gy[v]))
    target=[r.uniform(-1,1) for _ in free]
    for i,m in enumerate(mass): rows[i][i]+=m
    b=[m*t for m,t in zip(mass,target)]
    initial=[r.uniform(-1,1) for _ in free]
    return {"xy":xy,"triangles":triangles,"free":free,"rows":[sorted(q.items()) for q in rows],
            "diag":[q[i] for i,q in enumerate(rows)],"mass":mass,"target":target,"b":b},initial

def apply(s,x):
    return [math.fsum(v*x[j] for j,v in row) for row in s["rows"]]
def grad(s,x): return plus(apply(s,x),s["b"],-1)
def matrix_energy(s,x): return .5*dot(x,apply(s,x))-dot(s["b"],x)
def independent_energy(s,x):
    # Evaluate explicit triangle slopes in local coordinates; no assembled matrix access.
    vals=[0.]*len(s["xy"])
    for node,v in zip(s["free"],x): vals[node]=v
    total=.5*math.fsum(m*(v-y)**2 for m,v,y in zip(s["mass"],x,s["target"]))
    for (a,b,c),area,kx,ky in s["triangles"]:
        p,q,r=[s["xy"][i] for i in (a,b,c)]
        dx1,dy1=q[0]-p[0],q[1]-p[1]
        dx2,dy2=r[0]-p[0],r[1]-p[1]
        u,v=vals[b]-vals[a],vals[c]-vals[a]
        det=dx1*dy2-dx2*dy1
        sx=(u*dy2-v*dy1)/det; sy=(dx1*v-dx2*u)/det
        total+=.5*area*(kx*sx*sx+ky*sy*sy)
    return total

def oracle(s):
    # Evaluation-only dense Cholesky; not used in training.
    n=len(s["b"]); a=[[0.]*n for _ in range(n)]
    for i,row in enumerate(s["rows"]):
        for j,v in row: a[i][j]=v
    l=[[0.]*n for _ in range(n)]
    for i in range(n):
        for j in range(i+1):
            require(abs(a[i][j]-a[j][i])<1e-10,"non-symmetric")
            z=a[i][j]-math.fsum(l[i][k]*l[j][k] for k in range(j))
            if i==j:
                require(z>0,"not SPD");l[i][j]=math.sqrt(z)
            else: l[i][j]=z/l[j][j]
    y=[0.]*n;x=[0.]*n
    for i in range(n): y[i]=(s["b"][i]-dot(l[i][:i],y[:i]))/l[i][i]
    for i in reversed(range(n)):
        x[i]=(y[i]-math.fsum(l[j][i]*x[j] for j in range(i+1,n)))/l[i][i]
    require(max(map(abs,grad(s,x)))<1e-9,"direct oracle residual")
    return x

def features(s,g):
    z=[v/d for v,d in zip(g,s["diag"])]
    q=plus(z,[v/d for v,d in zip(apply(s,z),s["diag"])],-1)
    return z,q

def train(seed):
    r=random.Random(seed); a00=a01=a11=v0=v1=0.
    for i in range(180):
        nx,ny=r.choice(((4,4),(5,4),(6,5)))
        s,x=sample(r.randrange(10**8),nx,ny,r.choice((.04,.2,1.,4.)),r.choice((1.,4.)),i%2)
        g=grad(s,x); z,q=features(s,g); az,aq=apply(s,z),apply(s,q)
        scale=max(dot(g,z),1e-15)
        a00+=dot(z,az)/scale; a01+=dot(z,aq)/scale; a11+=dot(q,aq)/scale
        v0+=dot(g,z)/scale;v1+=dot(g,q)/scale
    det=a00*a11-a01*a01
    require(det>0,"training normal system")
    return {"seed":seed,"samples":180,"scalar":v0/a00,"graph":[(v0*a11-v1*a01)/det,(v1*a00-v0*a01)/det]}

def gap(s,x,truth):
    e=plus(x,truth,-1);return max(0.,.5*dot(e,apply(s,e)))
def guard(g,d,ad):
    gd=dot(g,d); quad=dot(d,ad)
    if not (math.isfinite(gd) and math.isfinite(quad) and gd>0 and quad>0): return 0.,25
    t=1.
    for cuts in range(25):
        if -t*gd+.5*t*t*quad<=0: return t,cuts
        t*=.5
    return 0.,25

BUDGETS=(8,16,32,64)
METHODS=("fixed_jacobi","trained_scalar","trained_graph","steepest","pcg")
def run_method(s,x,truth,model,method):
    v=x[:];g=grad(s,v);calls=0;steps=0;cuts=0;results={};init=gap(s,v,truth)
    prevp=None;prev_rz=None
    for budget in BUDGETS:
        while calls+(2 if method=="trained_graph" else 1)<=budget:
            z=[a/d for a,d in zip(g,s["diag"])];rz=dot(g,z)
            if rz<1e-28: break
            if method=="trained_graph":
                az=apply(s,z);calls+=1
                q=plus(z,[a/d for a,d in zip(az,s["diag"])],-1)
                a,b=model["graph"];d=[a*p+b*u for p,u in zip(z,q)]
            elif method=="pcg":
                d=z if prevp is None else plus(z,prevp,rz/prev_rz)
            elif method=="steepest": d=z
            else:
                w=.8 if method=="fixed_jacobi" else model["scalar"]
                d=[w*p for p in z]
            ad=apply(s,d);calls+=1
            if method in ("pcg","steepest"):
                gd=dot(g,d);dd=dot(d,ad)
                require(gd>0 and dd>0,"invalid conjugate direction")
                alpha=gd/dd
                direction=[alpha*p for p in d];ap=[alpha*p for p in ad]
            else: direction,ap=d,ad
            t,c=guard(g,direction,ap);cuts+=c
            require(t>0,"regular update guard denied")
            v=plus(v,direction,-t);g=plus(g,ap,-t);steps+=1
            if method=="pcg":
                prevp=d if t==1. else None;prev_rz=rz
        ratio=gap(s,v,truth)/init
        require(math.isfinite(ratio) and ratio<=1+1e-10,"energy grew")
        require(max(map(abs,plus(grad(s,v),g,-1)))<1e-8,"residual recurrence drift")
        results[str(budget)]={"gap":ratio,"operator_calls":calls,"updates":steps}
    return {"budgets":results,"backtracks":cuts}

def main():
    seed=int(sys.argv[1]); model=train(seed)
    checkpoint=json.dumps(model,sort_keys=True,separators=(",",":")).encode()
    require(json.loads(checkpoint)==model,"checkpoint replay")
    cases=[];fdmax=0.;energymax=0.;oraclemax=0.
    for nx,ny in ((5,5),(7,6),(9,7)):
        for t in (.015,.8,8.):
            for contrast in (1.,12.):
                s,x=sample(100000*seed+100*nx+int(1000*t)+int(contrast),nx,ny,t,contrast,seed%2)
                truth=oracle(s);oraclemax=max(oraclemax,max(map(abs,grad(s,truth))))
                # Independent local energy vs global assembled objective up to constant.
                constant=.5*dot(s["mass"],[a*a for a in s["target"]])
                ee=abs(independent_energy(s,x)-(matrix_energy(s,x)+constant))
                energymax=max(energymax,ee)
                require(ee<1e-9*max(1.,abs(independent_energy(s,x))),"element energy mismatch")
                g=grad(s,x)
                for i in (0,len(x)//2,len(x)-1):
                    a=x[:];b=x[:];a[i]+=1e-5;b[i]-=1e-5
                    e=abs((independent_energy(s,a)-independent_energy(s,b))/2e-5-g[i])
                    fdmax=max(fdmax,e);require(e<1e-6*max(1.,abs(g[i])),"element derivative mismatch")
                cases.append({"nx":nx,"ny":ny,"tension":t,"contrast":contrast,"methods":{m:run_method(s,x,truth,model,m) for m in METHODS}})
    s,x=sample(seed+99,5,5,.2,1.,0);g=grad(s,x);z,_=features(s,g);d=[-a for a in z]
    t,_=guard(g,d,apply(s,d));require(t==0.,"ascent control")
    summary={m:{str(b):{"median":statistics.median(c["methods"][m]["budgets"][str(b)]["gap"] for c in cases),
            "worst":max(c["methods"][m]["budgets"][str(b)]["gap"] for c in cases)} for b in BUDGETS} for m in METHODS}
    print("RECEIPT_BEGIN")
    print(json.dumps({"seed":seed,"model":model,"checkpoint_sha256":hashlib.sha256(checkpoint).hexdigest(),
      "heldout_cases":len(cases),"element_energy_max_abs_error":energymax,"finite_difference_max_abs_error":fdmax,"oracle_residual_max":oraclemax,
      "ascent_control_rejected":True,"budgets_exclude_initial_and_diagnostics":True,"summary":summary,
      "graph_beats_scalar_at_16_calls":sum(c["methods"]["trained_graph"]["budgets"]["16"]["gap"]<c["methods"]["trained_scalar"]["budgets"]["16"]["gap"] for c in cases),
      "rows":cases},sort_keys=True))
    print("RECEIPT_END")
if __name__=="__main__":main()
