#!/usr/bin/env python3
"""Train a two-coefficient graph-local update on original implicit spring energies."""
import hashlib,json,math,random,statistics,sys

def require(cond,msg):
    if not cond: raise RuntimeError(msg)
def dot(a,b): return math.fsum(x*y for x,y in zip(a,b))
def mat(s,x):
    d,k,b=s
    return [d[i]*x[i]-(k[i]*x[i-1] if i else 0)-(k[i+1]*x[i+1] if i+1<len(x) else 0) for i in range(len(x))]
def grad(s,x): return [v-u for v,u in zip(mat(s,x),s[2])]
def energy(s,x): return .5*dot(x,mat(s,x))-dot(s[2],x)
def sample(r,n,stiff,contrast):
    m=[r.uniform(.7,1.3)*(contrast if i%2 else 1.) for i in range(n)]
    k=[stiff*r.uniform(.65,1.35) for _ in range(n+1)]
    d=[m[i]+k[i]+k[i+1] for i in range(n)]
    y=[r.uniform(-1,1) for _ in range(n)]
    b=[m[i]*y[i] for i in range(n)]
    x=[r.uniform(-1,1) for _ in range(n)]
    return (d,k,b),x
def features(s,x):
    d,k,_=s
    z=[g/a for g,a in zip(grad(s,x),d)]
    q=[((k[i]*z[i-1] if i else 0)+(k[i+1]*z[i+1] if i+1<len(z) else 0))/d[i] for i in range(len(z))]
    return z,q
def train(seed):
    r=random.Random(seed)
    q00=q01=q11=v0=v1=0.
    # No exact solutions or trajectory labels enter training.
    for _ in range(240):
        s,x=sample(r,r.choice((8,16,32)),r.choice((.2,1.,4.,12.)),r.choice((1.,4.)))
        g=grad(s,x); z,q=features(s,x)
        hz,hq=mat(s,z),mat(s,q)
        scale=max(dot(g,z),1e-12)
        q00+=dot(z,hz)/scale; q01+=dot(z,hq)/scale; q11+=dot(q,hq)/scale
        v0+=dot(g,z)/scale; v1+=dot(g,q)/scale
    det=q00*q11-q01*q01
    require(det>0,"singular training normal equation")
    model={"seed":seed,"samples":240,"scalar":v0/q00,
        "graph":[(v0*q11-v1*q01)/det,(v1*q00-v0*q01)/det]}
    require(all(math.isfinite(x) for x in [model["scalar"],*model["graph"]]),"nonfinite model")
    return model

def oracle(s):
    # Independent Thomas tridiagonal direct solve, used in evaluation only.
    d,k,b=s
    n=len(d); c=[0.]*n; y=[0.]*n
    for i in range(n):
        diag=d[i]+(k[i]*c[i-1] if i else 0.)
        require(diag>0,"nonpositive pivot")
        c[i]=-k[i+1]/diag if i<n-1 else 0.
        y[i]=(b[i]+(k[i]*y[i-1] if i else 0.))/diag
    x=[0.]*n
    for i in reversed(range(n)):
        x[i]=y[i]-(c[i]*x[i+1] if i<n-1 else 0.)
    require(max(map(abs,grad(s,x)))<1e-9,"direct oracle residual")
    return x
def gap(s,x,truth):
    err=[a-b for a,b in zip(x,truth)]
    return max(0.,.5*dot(err,mat(s,err)))
def guarded(s,x,direction):
    g=grad(s,x)
    if max(map(abs,g))<1e-12:
        return x,0
    before=energy(s,x)
    step=1.
    for cuts in range(25):
        y=[a-step*b for a,b in zip(x,direction)]
        # A non-descent or nonfinite candidate must not be used.
        after=energy(s,y)
        if math.isfinite(after) and after<=before+1e-13*max(1.,abs(before)):
            return y,cuts
        step*=.5
    return x,25
def evaluate(model,seed,n,stiff,contrast):
    s,x=sample(random.Random(seed),n,stiff,contrast);truth=oracle(s)
    init=gap(s,x,truth)
    require(init>0,"trivial fixture")
    methods={"fixed_jacobi":[.8,0.],"trained_scalar":[model["scalar"],0.],"trained_graph":model["graph"]}
    out={}
    for name,(a,b) in methods.items():
        v=list(x);previous=energy(s,v);cuts=0;history={}
        for i in range(1,65):
            z,q=features(s,v)
            v,c=guarded(s,v,[a*p+b*t for p,t in zip(z,q)])
            cuts+=c;current=energy(s,v)
            require(current<=previous+1e-11*max(1.,abs(previous)),"monotonic energy guard")
            previous=current
            if i in (1,4,16,64): history[str(i)]=gap(s,v,truth)/init
        out[name]={"gap_ratio":history,"backtracks":cuts}
    return out
def main():
    models=[train(seed) for seed in (17,29,43)]
    encoded=json.dumps(models,sort_keys=True,separators=(",",":")).encode()
    loaded=json.loads(encoded)
    require(loaded==models,"checkpoint serialization")
    rows=[]
    for i,model in enumerate(loaded):
        for n in (12,24,48):
            for stiff in (.1,5.,50.):
                for contrast in (1.,8.):
                    v=evaluate(model,9000+i*10000+n*10+int(stiff*10)+int(contrast),n,stiff,contrast)
                    rows.append({"model_seed":model["seed"],"n":n,"stiffness":stiff,"contrast":contrast,"methods":v})
    s,x=sample(random.Random(204),12,5.,1.)
    z,_=features(s,x)
    mutant,cuts=guarded(s,x,[-v for v in z])
    require(cuts==25 and mutant==x,"ascent mutant not rejected")
    truth=oracle(s); result,cuts0=guarded(s,truth,[0.]*len(truth))
    require(result==truth and cuts0==0,"stationary control")
    summary={}
    for m in ("fixed_jacobi","trained_scalar","trained_graph"):
        summary[m]={str(k):{"median":statistics.median(c["methods"][m]["gap_ratio"][str(k)] for c in rows),
            "worst":max(c["methods"][m]["gap_ratio"][str(k)] for c in rows)} for k in (1,4,16,64)}
        summary[m]["backtracks"]=sum(c["methods"][m]["backtracks"] for c in rows)
    print("RECEIPT_BEGIN")
    print(json.dumps({"scope":"original pinned 1D scalar mass-spring chain, not NeDO or garment fit","training_seeds":3,"training_samples_per_seed":240,
        "models":models,"checkpoint_sha256":hashlib.sha256(encoded).hexdigest(),"heldout_cases":len(rows),"methods":summary,
        "graph_beats_trained_scalar_at_16":sum(c["methods"]["trained_graph"]["gap_ratio"]["16"]<c["methods"]["trained_scalar"]["gap_ratio"]["16"] for c in rows),
        "ascent_mutant_rejected":True,"stationary_control":True,"rows":rows},sort_keys=True))
    print("RECEIPT_END")
if __name__=="__main__":main()
