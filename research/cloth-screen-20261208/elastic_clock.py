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

if __name__=="__main__":main()
