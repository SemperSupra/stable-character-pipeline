import json, math, random, statistics

def mesh_transfer(models):
    """Frozen 1D coefficients on original triangular graph scalar energies; no refit."""
    def dot(a,b): return math.fsum(x*y for x,y in zip(a,b))
    def build(seed,nx,ny,k,c):
        r=random.Random(seed)
        vertices=[(i,j) for j in range(ny) for i in range(nx)]
        ids={v:i for i,v in enumerate(v for v in vertices if v[0]>0)}
        edges=set()
        for j in range(ny-1):
            for i in range(nx-1):
                a,b,e,f=(i,j),(i+1,j),(i,j+1),(i+1,j+1)
                tris=[(a,b,f),(a,f,e)] if (i+j)%2==0 else [(a,b,e),(b,f,e)]
                for t in tris:
                    edges.update(tuple(sorted((t[u],t[(u+1)%3]))) for u in range(3))
        n=len(ids); m=[r.uniform(.7,1.3)*(c if (i+j)%2 else 1.) for i,j in ids]
        d=m[:]; adj=[[] for _ in range(n)]; A=[[0.]*n for _ in range(n)]
        for u,v in sorted(edges):
            w=k*r.uniform(.65,1.35)/math.dist(u,v)
            p,q=ids.get(u),ids.get(v)
            for a,b in ((p,q),(q,p)):
                if a is not None:
                    d[a]+=w
                    if b is not None: adj[a].append((b,w)); A[a][b]-=w
        for i in range(n): A[i][i]=d[i]
        b=[a*r.uniform(-1,1) for a in m]; x=[r.uniform(-1,1) for _ in m]
        def mv(v): return [d[i]*v[i]-math.fsum(w*v[j] for j,w in adj[i]) for i in range(n)]
        def neigh(v): return [math.fsum(w*v[j] for j,w in adj[i])/d[i] for i in range(n)]
        # Evaluation-only dense Cholesky, distinct from sparse solver.
        L=[[0.]*n for _ in range(n)]
        for i in range(n):
            for j in range(i+1):
                z=A[i][j]-dot(L[i][:j],L[j][:j]); L[i][j]=math.sqrt(z) if i==j else z/L[j][j]
        y=[]
        for i in range(n): y.append((b[i]-dot(L[i][:i],y))/L[i][i])
        truth=[0.]*n
        for i in reversed(range(n)): truth[i]=(y[i]-math.fsum(L[j][i]*truth[j] for j in range(i+1,n)))/L[i][i]
        residual=max(abs(a-t) for a,t in zip(mv(truth),b))
        assert residual<1e-8
        return d,b,x,mv,neigh,truth,residual,len(edges)
    def run(fixture,coeff,method,budget):
        d,b,x,mv,neigh,truth,_,_=fixture
        def gap(v):
            e=[a-t for a,t in zip(v,truth)]; return .5*dot(e,mv(e))
        x=x[:]; init=gap(x); g=[a-t for a,t in zip(mv(x),b)]; work=1; steps=0; cuts=0; p=None; rzold=None
        # Cost proxy: count one sparse Hessian or one neighbor sweep.
        stepcost=2 if method=='graph' else 1
        while work+stepcost<=budget and max(map(abs,g))>1e-12:
            z=[a/t for a,t in zip(g,d)]
            if method=='pcg':
                rz=dot(g,z); beta=0. if rzold is None else rz/rzold
                p=z if p is None else [a+beta*t for a,t in zip(z,p)]; rzold=rz
            elif method=='graph':
                q=neigh(z); work+=1; p=[coeff[0]*a+coeff[1]*t for a,t in zip(z,q)]
            else: p=[coeff[0]*a for a in z]
            hp=mv(p); work+=1; gp=dot(g,p); php=dot(p,hp)
            if gp<=0 or php<=0: raise RuntimeError('non-descent or non-SPD direction')
            a=gp/php if method=='pcg' else 1.
            # Exact quadratic change; no trajectory/solution labels used by update.
            while -a*gp+.5*a*a*php>0:
                a*=.5; cuts+=1
            x=[u-a*v for u,v in zip(x,p)]; g=[u-a*v for u,v in zip(g,hp)]; steps+=1
        actual=[u-v for u,v in zip(mv(x),b)]
        assert max(abs(u-v) for u,v in zip(actual,g))<1e-8
        return {'gap_ratio':gap(x)/init,'work':work,'steps':steps,'backtracks':cuts}
    rows=[]
    for model in models:
        for nx,ny in [(4,4),(5,6),(6,8)]:
            for k in [.1,5.,50.]:
                for c in [1.,8.]:
                    seed=700000+model['seed']*10000+nx*1000+ny*100+int(k*10)+int(c)
                    f=build(seed,nx,ny,k,c)
                    for budget in [16,32,64]:
                        methods={n:run(f,coeff,n,budget) for n,coeff in [('fixed',[.8]),('scalar',[model['scalar']]),('graph',model['graph']),('pcg',[])]}
                        rows.append({'model_seed':model['seed'],'nx':nx,'ny':ny,'k':k,'contrast':c,'budget':budget,'oracle_residual':f[-2],'edges':f[-1],'methods':methods})
    assert len(rows)==162
    assert all(v['work']<=r['budget'] and v['gap_ratio']>=0 and math.isfinite(v['gap_ratio']) for r in rows for v in r['methods'].values())
    summary={}
    for budget in [16,32,64]:
        rs=[r for r in rows if r['budget']==budget]
        summary[str(budget)]={m:{'median':statistics.median(r['methods'][m]['gap_ratio'] for r in rs),'worst':max(r['methods'][m]['gap_ratio'] for r in rs),'backtracks':sum(r['methods'][m]['backtracks'] for r in rs)} for m in ['fixed','scalar','graph','pcg']}
        summary[str(budget)]['graph_beats_scalar']=sum(r['methods']['graph']['gap_ratio']<r['methods']['scalar']['gap_ratio'] for r in rs)
        summary[str(budget)]['graph_beats_pcg']=sum(r['methods']['graph']['gap_ratio']<r['methods']['pcg']['gap_ratio'] for r in rs)
    return {'scope':'frozen 1D model transfer to scalar triangulated spring graph, not 3D cloth','rows':rows,'summary':summary,'max_oracle_residual':max(r['oracle_residual'] for r in rows),'controls':{'dense_sparse_agreement':True,'budget_checked':True,'descent_checked':True}}

if __name__=='__main__':
    models=[{'seed':17,'scalar':.7780689639254812,'graph':[1.0628924929576478,.7074703634672201]},{'seed':29,'scalar':.7723420649163707,'graph':[1.0587397067551672,.6912910216582628]},{'seed':43,'scalar':.760708694762993,'graph':[1.0666385714680537,.7030632697035416]}]
    result=mesh_transfer(models)
    print(json.dumps(result,sort_keys=True))
