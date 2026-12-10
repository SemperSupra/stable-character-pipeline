import json, math, hashlib, sys
from fractions import Fraction as F
from itertools import product
from concurrent.futures import ProcessPoolExecutor

def area(t):
    a,b,c=t; return abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2

def A():
    # Piecewise affine displacement u=(a*x+by,cy), continuous across x=1/2.
    # Synthetic orthotropic energy density 1/2(4 ex^2+2 ey^2+3 gamma^2+2 ex ey).
    def disp(p):
        x,y=p; return (min(x,F(1,2))*F(1,10)+max(x-F(1,2),0)*F(3,10)+y*F(1,20),y*F(1,8))
    def dens(t):
        p,q,r=t; u,v,w=map(disp,t); dx,dy=q[0]-p[0],q[1]-p[1]; ex,ey=r[0]-p[0],r[1]-p[1]; det=dx*ey-dy*ex
        ux=((v[0]-u[0])*ey-(w[0]-u[0])*dy)/det; uy=(dx*(w[0]-u[0])-ex*(v[0]-u[0]))/det
        vx=((v[1]-u[1])*ey-(w[1]-u[1])*dy)/det; vy=(dx*(w[1]-u[1])-ex*(v[1]-u[1]))/det
        return (4*ux*ux+2*vy*vy+3*(uy+vx)**2+2*ux*vy)/2
    def density(a):return (4*a*a+2*F(1,8)**2+3*F(1,20)**2+2*a*F(1,8))/2
    truth=(density(F(1,10))+density(F(3,10)))/2; errors=[]; n=0
    for nl,nr,ny,diag in product((1,2,4),(1,3,5),(1,3),(0,1)):
        xs=[F(i,2*nl) for i in range(nl)]+[F(1,2)+F(i,2*nr) for i in range(nr+1)]; ys=[F(j,ny) for j in range(ny+1)]; tris=[]
        for x,z in zip(xs,xs[1:]):
            for y,w in zip(ys,ys[1:]):
                p,q,r,s=(x,y),(z,y),(z,w),(x,w); tris.extend([(p,q,r),(p,r,s)] if diag==0 else [(p,q,s),(q,r,s)])
        assert sum(map(area,tris))==1
        weighted=sum(area(t)*dens(t) for t in tris); uniform=sum(map(dens,tris))/len(tris); assert weighted==truth
        errors.append(float(abs(uniform-truth)/truth));n+=1
    assert max(errors)>0.1 and min(errors)==0
    return {'lane':'A','cases':n,'area_weighted_exact':n,'uniform_false_errors':sum(e>0 for e in errors),'max_uniform_rel_error':max(errors),'oracle_energy':str(truth)}

def B():
    # Exact swept translating horizontal segment; swept set rectangle. L-infinity coordinate error e implies Euclidean <=2e (conservative), plus radius error e.
    def qdist(x0,x1,y0,y1):
        dx=max(x0, -x1, 0);dy=max(y0,-y1,0);return dx*dx+dy*dy
    counts={k:0 for k in ('CLEAR','PENETRATION','UNKNOWN')}; false_nom=0;n=0; cornerchecks=0
    for d,e,half,shift in product(map(F,('0.8','0.99','1','1.01','1.2')),map(F,('0.001','0.01','0.05')),(F(1,5),F(2,5)),(F(0),F(1,10))):
        r=F(1);x0=-half+shift;x1=half+shift;y0=d;y1=d+F(1,5);q=qdist(x0,x1,y0,y1);delta=3*e
        status='CLEAR' if q>(r+delta)**2 else 'PENETRATION' if r>delta and q<(r-delta)**2 else 'UNKNOWN';counts[status]+=1;n+=1
        nominal='CLEAR' if q>r*r else 'PENETRATION' if q<r*r else 'UNKNOWN';false_nom+=int(nominal!='UNKNOWN' and status=='UNKNOWN')
        # Independent restricted perturbation check: rigid translation corners and radius endpoints.
        for dx,dy,dr in product((-e,e),repeat=3):
            actual=qdist(x0+dx,x1+dx,y0+dy,y1+dy)-(r+dr)**2;cornerchecks+=1
            assert status!='CLEAR' or actual>0
            assert status!='PENETRATION' or actual<0
    assert all(counts.values()) and false_nom>0
    return {'lane':'B','cases':n,'statuses':counts,'nominal_decisions_withheld':false_nom,'independent_corner_checks':cornerchecks,'false_certificates':0}

def C():
    # Dimensionless mass=1, tension-only spring at x>0, gravity-like constant force f; damping c.
    def solve(k,c,f,x,v,dt,bilateral=False):
        def energy(x,v):return .5*v*v+.5*k*(x if bilateral else max(x,0))**2-f*x
        def rhs(s):
            x,v,d=s; return (v,f-k*(x if bilateral else max(x,0))-c*v,c*v*v)
        e0=energy(x,v);s=(x,v,0.);slack=0;taut=0;cross=0;res=0;prev=x>0
        for _ in range(round(4/dt)):
            a=rhs(s);b=rhs(tuple(z+dt*y/2 for z,y in zip(s,a)));d=rhs(tuple(z+dt*y/2 for z,y in zip(s,b)));e=rhs(tuple(z+dt*y for z,y in zip(s,d)));s=tuple(z+dt*(w+2*y+2*q+r)/6 for z,w,y,q,r in zip(s,a,b,d,e));x,v,work=s
            now=x>0;cross+=now!=prev;prev=now;slack+=not now;taut+=now;res=max(res,abs(energy(x,v)+work-e0))
        return s,res,cross,slack,taut
    max_res=max_diff=max_mut=0; crosses=0;n=0;both=0
    for k,c,f,x,v in product((4.,9.),(0.,.3),(.4,1.),(-.3,.15),(-.7,.5)):
        a,ra,ca,sa,ta=solve(k,c,f,x,v,1/120);b,rb,cb,sb,tb=solve(k,c,f,x,v,1/240);m,*_=solve(k,c,f,x,v,1/240,True);n+=1
        max_res=max(max_res,rb);max_diff=max(max_diff,max(abs(a[i]-b[i]) for i in (0,1)));max_mut=max(max_mut,abs(b[0]-m[0]));crosses+=cb;both+=int(sb>0 and tb>0)
    assert max_res<2e-4 and max_diff<5e-4 and max_mut>.1 and both>0
    return {'lane':'C','cases':n,'crossings':crosses,'slack_and_taut_cases':both,'fine_max_energy_residual':max_res,'step_halving_max_state_delta':max_diff,'bilateral_negative_max_position_delta':max_mut}

def D():
    # Closed oriented tetrahedron, affine scaling of one vertex; exact V(t)=V0(1+at); compare integrated pressure work for isothermal synthetic gas pV=1.
    def volume(v):
        a,b,c,d=v;u=[b[i]-a[i] for i in range(3)];w=[c[i]-a[i] for i in range(3)];z=[d[i]-a[i] for i in range(3)];return sum(u[i]*(w[(i+1)%3]*z[(i+2)%3]-w[(i+2)%3]*z[(i+1)%3]) for i in range(3))/6
    n=0;err=0;mut=0;cov=0;rejected=0
    for scale,alpha,shift in product((.5,1.,2.),(-.6,-.2,.25,.7),((0.,0.,0.),(2.,-3.,.5))):
        def verts(t):return [tuple(p[i]+shift[i] for i in range(3)) for p in ((0.,0.,0.),(scale,0.,0.),(0.,scale,0.),(0.,0.,scale*(1+alpha*t)))]
        v0=volume(verts(0));v1=volume(verts(1));assert min(v0,v1)>0; truth=math.log(v1/v0);dv=v1-v0
        # Independent midpoint integration of p*dV, no use of analytic log during quadrature.
        steps=2048;w=sum(dv/volume(verts((i+.5)/steps))/steps for i in range(steps));err=max(err,abs(w-truth));mut=max(mut,abs(dv/v0-truth));cov=max(cov,abs(v0-scale**3/6));n+=1
        rev=verts(0);rev[1],rev[2]=rev[2],rev[1];assert volume(rev)<0;rejected+=1
    assert err<1e-6 and mut>.1 and cov<1e-12
    return {'lane':'D','cases':n,'max_pressure_work_error':err,'fixed_pressure_negative_max_error':mut,'translation_volume_error':cov,'inverted_orientation_rejected':rejected}

if __name__=='__main__':
    if not __debug__: raise RuntimeError("Run without -O: assertions are the experimental gates")
    with ProcessPoolExecutor(max_workers=4) as ex:
        futures=[ex.submit(fn) for fn in (A,B,C,D)]
        results=[f.result() for f in futures]
    print(json.dumps({'python':sys.version.split()[0],'sha256':hashlib.sha256(open(__file__,'rb').read()).hexdigest(),'results':results},indent=2))
