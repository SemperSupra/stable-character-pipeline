#!/usr/bin/env python3
"""Independent linear damped elastic oscillator oracle for XPBD clock semantics.

Only a scalar relative mode with constant physical compliance is tested.
This is not a calibrated nonlinear cloth or contact reference.
"""
import json, math, statistics

T=.2
CLOCKS=(60,120,240,480,960,1920)
METHODS=("legacy","exact_flight","backward_euler","midpoint")

def require(cond,msg):
    if not cond: raise RuntimeError(msg)

def exact(t,w2,g,a,q0,v0):
    # Underdamped solution of q''+gamma*q'+omega^2*q=a.
    require(w2>g*g/4 and g>=0,"outside underdamped oracle domain")
    d=g/2; omega=math.sqrt(w2-d*d)
    equilibrium=a/w2; A=q0-equilibrium; B=(v0+d*A)/omega
    C=math.cos(omega*t); S=math.sin(omega*t); r=math.exp(-d*t)
    return equilibrium+r*(A*C+B*S), r*((B*omega-d*A)*C+(-A*omega-d*B)*S)

def rk4(w2,g,a,q0,v0,hz=15360):
    dt=1/hz; q,v=q0,v0; out=[]
    def f(q,v): return v,a-g*v-w2*q
    for n in range(round(T*hz)):
        k1=f(q,v);k2=f(q+dt*k1[0]/2,v+dt*k1[1]/2)
        k3=f(q+dt*k2[0]/2,v+dt*k2[1]/2);k4=f(q+dt*k3[0],v+dt*k3[1])
        q+=dt*(k1[0]+2*k2[0]+2*k3[0]+k4[0])/6
        v+=dt*(k1[1]+2*k2[1]+2*k3[1]+k4[1])/6
        if (n+1)%(hz//30)==0:out.append((q,v))
    return out

def step(q,v,w2,g,a,dt,method):
    r=math.exp(-g*dt);h=w2*dt*dt
    if method=="legacy":
        qnew=(q+dt*(v+a*dt))/(1+h)
        return qnew,r*(qnew-q)/dt
    if method=="exact_flight":
        tau=-math.expm1(-g*dt)/g if g else dt
        phi=(dt-tau)/g if g else dt*dt/2
        pred=q+tau*v+phi*a
        qnew=pred/(1+h)
        return qnew,r*v+tau*a+(qnew-pred)/dt
    if method=="backward_euler":
        qnew=((1+g*dt)*q+dt*v+dt*dt*a)/(1+g*dt+h)
        return qnew,(qnew-q)/dt
    if method=="midpoint":
        c=g*dt/2+h/4
        vnew=((1-c)*v+dt*(a-w2*q))/(1+c)
        return q+dt*(v+vnew)/2,vnew
    raise RuntimeError("unknown step")

def trace(w2,g,a,q0,v0,hz,method):
    require(hz%30==0,"invalid common clock")
    q,v=q0,v0;dt=1/hz;out=[]
    for n in range(round(T*hz)):
        q,v=step(q,v,w2,g,a,dt,method)
        require(math.isfinite(q) and math.isfinite(v),"nonfinite trajectory")
        if (n+1)%(hz//30)==0:out.append((q,v))
    require(len(out)==6,"sample count")
    return out

def errors(truth,sim):
    return {"position_max_m":max(abs(a[0]-b[0]) for a,b in zip(truth,sim)),
            "velocity_max_m_s":max(abs(a[1]-b[1]) for a,b in zip(truth,sim))}

def main():
    rows=[];rkmax=[0.,0.];control=[]
    q0=.02;v0=.12
    for w in (1.,2.):
        for compliance in (.00001,.00004,.002):
            w2=w/compliance
            for gamma in (0.,-60*math.log(.99)):
                for acceleration in (0.,-3.1):
                    truth=[exact(n/30,w2,gamma,acceleration,q0,v0) for n in range(1,7)]
                    independent=rk4(w2,gamma,acceleration,q0,v0)
                    e=errors(truth,independent)
                    rkmax=[max(rkmax[0],e["position_max_m"]),max(rkmax[1],e["velocity_max_m_s"])]
                    require(e["position_max_m"]<2e-6 and e["velocity_max_m_s"]<8e-4,"independent RK4 disagreement")
                    for hz in CLOCKS:
                        methods={}
                        for method in METHODS:
                            s=trace(w2,gamma,acceleration,q0,v0,hz,method)
                            m=errors(truth,s)
                            if gamma==0 and acceleration==0:
                                E0=.5*(v0*v0+w2*q0*q0)
                                m["energy_ratio_final"]=(s[-1][1]**2+w2*s[-1][0]**2)/(2*E0)
                                if method=="midpoint":
                                    require(abs(m["energy_ratio_final"]-1)<1e-10,"midpoint conservation")
                                if method=="legacy":
                                    # Independent exact per-step amplification of undamped BE.
                                    expected=(1+w2/hz**2)**(-round(T*hz))
                                    require(abs(m["energy_ratio_final"]-expected)<1e-10,"BE energy decay oracle")
                            methods[method]=m
                        rows.append(dict(inverse_mass=w,compliance=compliance,gamma=gamma,acceleration=acceleration,hz=hz,methods=methods))
    require(len(rows)==144,"coverage")
    # At zero damping the isolated XPBD reset recurrence is exactly BE.
    require(all(abs(r["methods"]["legacy"]["position_max_m"]-r["methods"]["backward_euler"]["position_max_m"])<1e-10 for r in rows if r["gamma"]==0),"legacy BE equivalence")
    rest=trace(25000.,.6,0.,0.,0.,60,"exact_flight")
    require(all(x==(0.,0.) for x in rest),"rest control")
    try:
        trace(25000.,.6,0.,q0,v0,45,"legacy")
        raise RuntimeError("bad clock accepted")
    except RuntimeError as e:
        require(str(e)=="invalid common clock","wrong negative control")
    summary={}
    for hz in CLOCKS:
        group=[r for r in rows if r["hz"]==hz]
        summary[str(hz)]={}
        for m in METHODS:
            vals=[r["methods"][m]["position_max_m"] for r in group]
            E=[r["methods"][m]["energy_ratio_final"] for r in group if "energy_ratio_final" in r["methods"][m]]
            summary[str(hz)][m]={"median_position_m":statistics.median(vals),"worst_position_m":max(vals),"undamped_energy_min":min(E),"undamped_energy_max":max(E)}
        summary[str(hz)]["midpoint_beats_exact_flight"]=sum(r["methods"]["midpoint"]["position_max_m"]<r["methods"]["exact_flight"]["position_max_m"] for r in group)
    print("ELASTIC_CLOCK_RECEIPT_BEGIN")
    print(json.dumps({"scope":"linear relative elastic mode, not nonlinear cloth","rk4_reference_max_position_m":rkmax[0],"rk4_reference_max_velocity_m_s":rkmax[1],"legacy_undamped_BE_equivalence":True,"rest_and_invalid_clock_controls":True,"cases":len(rows),"summary":summary,"rows":rows},sort_keys=True))
    print("ELASTIC_CLOCK_RECEIPT_END")

# Two physical masses and two springs, in mass-normalized coordinates.
# K is symmetric, positive definite, and has a nonzero coupling term.
def coupled_fixture(m1,m2,k1,k2):
    return ( (k1+k2)/m1,-k2/math.sqrt(m1*m2),k2/m2 )

def mv(K,x):
    a,b,c=K
    return (a*x[0]+b*x[1],b*x[0]+c*x[1])

def energy2(K,q,v):
    return .5*(sum(x*x for x in v)+sum(x*y for x,y in zip(q,mv(K,q))))

def linear_solve(a,b,c,r):
    det=a*c-b*b
    require(det>0,"coupled singular solve")
    return ((c*r[0]-b*r[1])/det,(a*r[1]-b*r[0])/det)

def coupled_trace(K,g,q,v,hz,method):
    dt=1/hz; out=[]; balance=0.; E0=energy2(K,q,v)
    for i in range(round(T*hz)):
        a,b,c=K; f=mv(K,q)
        if method=="midpoint":
            h=dt*dt/4; d=1+g*dt/2
            rhs=tuple((1-g*dt/2)*v[j]-h*mv(K,v)[j]-dt*f[j] for j in range(2))
            vn=linear_solve(d+h*a,h*b,d+h*c,rhs)
            qn=tuple(q[j]+dt*(v[j]+vn[j])/2 for j in range(2))
            vm=tuple((v[j]+vn[j])/2 for j in range(2))
            balance+=g*dt*sum(x*x for x in vm)
        elif method=="backward_euler":
            h=dt*dt; d=1+g*dt
            vn=linear_solve(d+h*a,h*b,d+h*c,tuple(v[j]-dt*f[j] for j in range(2)))
            qn=tuple(q[j]+dt*vn[j] for j in range(2))
        elif method=="rk4":
            def derivative(z):
                k=mv(K,z[:2])
                return (*z[2:],*(-k[j]-g*z[j+2] for j in range(2)))
            z=(*q,*v); k1=derivative(z)
            k2=derivative(tuple(x+dt*y/2 for x,y in zip(z,k1)))
            k3=derivative(tuple(x+dt*y/2 for x,y in zip(z,k2)))
            k4=derivative(tuple(x+dt*y for x,y in zip(z,k3)))
            nz=tuple(x+dt*(a+2*b+2*c+d)/6 for x,a,b,c,d in zip(z,k1,k2,k3,k4))
            qn,vn=nz[:2],nz[2:]
        else: raise ValueError("coupled method")
        q,v=qn,vn
        require(all(math.isfinite(x) for x in (*q,*v)),"coupled finite")
        if (i+1)%(hz//30)==0:out.append((*q,*v))
    return out,energy2(K,q,v)/E0 if E0 else 1.,abs(energy2(K,q,v)+balance-E0)

def modal(K,q,v,t):
    # Independent orthogonal eigensystem from the two-dimensional rotation.
    a,b,c=K; phi=.5*math.atan2(2*b,a-c);u=(math.cos(phi),math.sin(phi));w=(-u[1],u[0])
    out=[0.]*4
    for axis in (u,w):
        lam=sum(x*y for x,y in zip(axis,mv(K,axis)))
        x,y=exact(t,lam,0.,0.,sum(x*y for x,y in zip(q,axis)),sum(x*y for x,y in zip(v,axis)))
        for j in range(2):out[j]+=x*axis[j];out[j+2]+=y*axis[j]
    return out

def err2(a,b):
    return [max(abs(x[j]-y[j]) for x,y in zip(a,b) for j in ids) for ids in ((0,1),(2,3))]

def coupled_screen():
    rows=[]; referr=[0.,0.]; modalerr=[0.,0.]
    for m2 in (.5,2.):
        for k2 in (500.,5000.):
            for g in (0.,.6):
                K=coupled_fixture(1.,m2,1000.,k2);q=(.018,-.007);v=(.12,.03)
                ref,_,_=coupled_trace(K,g,q,v,15360,"rk4")
                finer,_,_=coupled_trace(K,g,q,v,30720,"rk4")
                er=err2(ref,finer);referr=[max(x,y) for x,y in zip(referr,er)]
                if g==0:
                    er=err2(finer,[modal(K,q,v,n/30) for n in range(1,7)])
                    modalerr=[max(x,y) for x,y in zip(modalerr,er)]
                for hz in CLOCKS:
                    methods={}
                    for method in ("midpoint","backward_euler"):
                        z,ratio,balance=coupled_trace(K,g,q,v,hz,method)
                        if method=="midpoint":require(balance<1e-10,"coupled energy balance")
                        methods[method]={"error":err2(z,finer),"energy_ratio":ratio,"balance_residual":balance if method=="midpoint" else None}
                    rows.append(dict(m2=m2,k2=k2,gamma=g,hz=hz,methods=methods))
    K=coupled_fixture(1.,2.,1000.,5000.);q=(.02,0.);v=(0.,0.)
    a,_,_=coupled_trace(K,0.,q,v,960,"midpoint")
    b,_,_=coupled_trace((K[0],0.,K[2]),0.,q,v,960,"midpoint")
    mutant=err2(a,b)[0]
    require(mutant>1e-3,"coupling mutation undetected")
    require(len(rows)==48 and max(referr)<1e-5 and max(modalerr)<1e-5,"coupled reference coverage")
    print("COUPLED_CLOCK_BEGIN")
    print(json.dumps(dict(scope="mass-normalized linear two-DOF elastic reference, not nonlinear cloth",rows=rows,rk4_refinement_max=referr,modal_max=modalerr,decoupled_mutant_position_delta=mutant),allow_nan=False,sort_keys=True))
    print("COUPLED_CLOCK_END")

# Original two-node cubic hardening springs in physical coordinates.
def spring_force(q,k,beta):
    x,y=q; d=y-x
    a=k[0]*x+beta[0]*x**3
    b=k[1]*d+beta[1]*d**3
    return (a-b,b)

def spring_energy(q,v,m,k,beta):
    x,y=q; d=y-x
    return .5*sum(mj*vj*vj for mj,vj in zip(m,v))+.5*(k[0]*x*x+k[1]*d*d)+.25*(beta[0]*x**4+beta[1]*d**4)

def nonlinear_reference(q,v,m,k,beta,g,hz):
    dt=1/hz; z=(*q,*v); out=[]
    def f(z):
        force=spring_force(z[:2],k,beta)
        return (*z[2:],*(-force[j]/m[j]-g*z[j+2] for j in range(2)))
    for n in range(round(T*hz)):
        a=f(z); b=f(tuple(x+dt*y/2 for x,y in zip(z,a)))
        c=f(tuple(x+dt*y/2 for x,y in zip(z,b))); d=f(tuple(x+dt*y for x,y in zip(z,c)))
        z=tuple(x+dt*(a+2*b+2*c+d)/6 for x,a,b,c,d in zip(z,a,b,c,d))
        if (n+1)%(hz//30)==0:out.append(z)
    return out

def nonlinear_trace(q,v,m,k,beta,g,hz,method):
    require(method in ("midpoint","discrete_gradient") and hz in CLOCKS,"nonlinear configuration")
    require(all(x>0 for x in (*m,*k)) and all(x>=0 for x in (*beta,g)),"nonlinear parameters")
    dt=1/hz; E0=spring_energy(q,v,m,k,beta); diss=0.; out=[]; max_balance=0.; max_residual=0.; max_iterations=0
    def secant(a,b,k,beta):
        if method=="midpoint":
            c=(a+b)/2
            return k*c+beta*c**3, .5*k+1.5*beta*c*c
        return k*(a+b)/2+beta*(a**3+a*a*b+a*b*b+b**3)/4, .5*k+beta*(a*a+2*a*b+3*b*b)/4
    for n in range(round(T*hz)):
        u=tuple(q[j]+dt*v[j] for j in range(2))
        def evaluate(u):
            f0,j0=secant(q[0],u[0],k[0],beta[0])
            f1,j1=secant(q[1]-q[0],u[1]-u[0],k[1],beta[1])
            f=(f0-f1,f1); h=dt*dt/2; d=1+g*dt/2
            r=tuple(m[j]*(d*(u[j]-q[j])-dt*v[j])+h*f[j] for j in range(2))
            return r,(m[0]*d+h*(j0+j1),-h*j1,m[1]*d+h*j1)
        for it in range(20):
            r,J=evaluate(u)
            if max(map(abs,r))<2e-15:break
            dx=linear_solve(*J,r)
            u=tuple(x-y for x,y in zip(u,dx))
        else:raise RuntimeError("nonlinear Newton residual")
        max_iterations=max(max_iterations,it)
        max_residual=max(max_residual,max(map(abs,r)))
        vm=tuple((u[j]-q[j])/dt for j in range(2))
        v=tuple(2*vm[j]-v[j] for j in range(2));q=u
        diss+=g*dt*sum(mj*vj*vj for mj,vj in zip(m,vm))
        max_balance=max(max_balance,abs(spring_energy(q,v,m,k,beta)+diss-E0))
        require(all(math.isfinite(x) for x in (*q,*v)),"nonlinear finite")
        if (n+1)%(hz//30)==0:out.append((*q,*v))
    return dict(samples=out,energy_ratio=spring_energy(q,v,m,k,beta)/E0 if E0 else 1.,dissipated_energy=diss,
                max_energy_balance_residual=max_balance,max_equation_residual=max_residual,max_newton_updates=max_iterations)

def nonlinear_screen():
    rows=[]; refinement=[0.,0.]; largest_midpoint_balance=0.
    q=(.035,-.018);v=(.19,-.07);k=(1000.,700.)
    for m2 in (.5,2.):
        for hardening in (2e5,2e6):
            for g in (0.,.6):
                m=(1.,m2);beta=(hardening,hardening/2)
                coarse=nonlinear_reference(q,v,m,k,beta,g,15360)
                truth=nonlinear_reference(q,v,m,k,beta,g,30720)
                refinement=[max(x,y) for x,y in zip(refinement,err2(coarse,truth))]
                for hz in CLOCKS:
                    methods={}
                    for method in ("midpoint","discrete_gradient"):
                        r=nonlinear_trace(q,v,m,k,beta,g,hz,method)
                        r["error"]=err2(r["samples"],truth)
                        if method=="discrete_gradient":
                            require(r["max_energy_balance_residual"]<1e-8,"discrete gradient energy identity")
                        else:largest_midpoint_balance=max(largest_midpoint_balance,r["max_energy_balance_residual"])
                        methods[method]=r
                    rows.append(dict(m2=m2,hardening=hardening,gamma=g,hz=hz,reference=truth,methods=methods))
    args=(q,v,(1.,2.),k,(0.,0.),.6,240)
    linear=err2(nonlinear_trace(*args,"midpoint")["samples"],nonlinear_trace(*args,"discrete_gradient")["samples"])
    rest=nonlinear_trace((0.,0.),(0.,0.),(1.,2.),k,(2e6,1e6),0.,60,"discrete_gradient")
    require(max(linear)<1e-12 and all(all(x==0 for x in p) for p in rest["samples"]),"linear/rest controls")
    require(largest_midpoint_balance>1e-4,"nonlinear midpoint substitution not detected")
    require(len(rows)==48 and max(refinement)<1e-5,"nonlinear reference coverage")
    print("NONLINEAR_CLOCK_BEGIN")
    print(json.dumps(dict(scope="nonlinear two-node cubic spring, no geometric cloth or contact",initial_position=q,initial_velocity=v,stiffness=k,rows=rows,rk4_refinement_max=refinement,linear_limit_error=linear,rest_exact=True,midpoint_substitution_energy_residual=largest_midpoint_balance),allow_nan=False,sort_keys=True))
    print("NONLINEAR_CLOCK_END")

if __name__=="__main__":
    main()
    coupled_screen()
    nonlinear_screen()

