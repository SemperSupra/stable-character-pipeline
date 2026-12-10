"""Dimensionless sealed gas-volume oscillator with heat and damping ledger.
No actual pressure vessel, human, thermal calibration or life-support design.
"""
import json, math
def need(ok,why):
    if not ok: raise RuntimeError(why)
GAMMA=1.4
A=.5
B=.5
def add(y,z,h): return tuple(a+h*b for a,b in zip(y,z))
def energy(y,k):
    q,v,U,Q,D=y
    return .5*v*v+.5*k*q*q+.25*B*q**4+A*q+U
def rhs(y,k,c,l,bath,omit_work):
    q,v,U,Q,D=y
    need(all(map(math.isfinite,y)) and 1+q>.2 and U>0,"out of bounded gas state")
    p=(GAMMA-1)*U/(1+q)
    heat=l*(bath-U)
    return v,p-A-k*q-B*q**3-c*v,heat-(0. if omit_work else p*v),heat,c*v*v
def simulate(k,c,l,perturb,dt,omit_work=False):
    q=.3
    U=(A+k*q+B*q**3)*(1+q)/(GAMMA-1)*perturb
    y=(q,0.,U,0.,0.);E0=energy(y,k);bath=.9*U
    invariant=U*(1+q)**(GAMMA-1)
    maxres=0.;maxadiabatic=0.;maxq=q
    for _ in range(round(3/dt)):
        a=rhs(y,k,c,l,bath,omit_work)
        b=rhs(add(y,a,dt/2),k,c,l,bath,omit_work)
        d=rhs(add(y,b,dt/2),k,c,l,bath,omit_work)
        e=rhs(add(y,d,dt),k,c,l,bath,omit_work)
        y=tuple(z+dt*(i+2*j+2*m+n)/6 for z,i,j,m,n in zip(y,a,b,d,e))
        q,v,U,Q,D=y
        need(1+q>.2 and U>0 and D>=-1e-12,"state domain")
        maxres=max(maxres,abs(energy(y,k)-E0-Q+D))
        maxadiabatic=max(maxadiabatic,abs(U*(1+q)**(GAMMA-1)-invariant))
        maxq=max(maxq,q)
    return dict(final=y,max_balance_residual=maxres,max_adiabatic_residual=maxadiabatic,peak_q=maxq)
def main():
    rows=[]
    for k in (.8,1.6):
        for c in (0.,.2):
            for l in (0.,.3):
                for perturb in (.9,1.1):
                    a=simulate(k,c,l,perturb,1/120)
                    b=simulate(k,c,l,perturb,1/240)
                    diff=max(abs(x-y) for x,y in zip(a["final"],b["final"]))
                    need(b["max_balance_residual"]<1e-8 and diff<1e-8,"energy or step-halving gate")
                    if l==0: need(b["max_adiabatic_residual"]<1e-8,"adiabatic invariant")
                    rows.append(dict(k=k,damping=c,heat=l,perturb=perturb,coarse=a,fine=b,final_step_difference=diff))
    rest=simulate(.8,0.,0.,1.,1/120)
    need(abs(rest["final"][0]-.3)<1e-12 and abs(rest["final"][1])<1e-12,"equilibrium rest")
    negative=simulate(.8,0.,0.,1.1,1/240,True)
    need(negative["max_balance_residual"]>1e-4,"missing pressure work negative not detected")
    need(len(rows)==16,"census")
    print(json.dumps(dict(lane="thermal",cases=len(rows),integration_steps=len(rows)*(360+720),max_fine_balance=max(r["fine"]["max_balance_residual"] for r in rows),max_adiabatic=max(r["fine"]["max_adiabatic_residual"] for r in rows if r["heat"]==0),max_step_difference=max(r["final_step_difference"] for r in rows),missing_work_negative=negative["max_balance_residual"],rows=rows),sort_keys=True,allow_nan=False))
if __name__=="__main__": main()
