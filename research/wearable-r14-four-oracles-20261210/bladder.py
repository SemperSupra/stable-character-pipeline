"""Dimensionless isothermal gas/compliant volume equilibrium with a lower stop.
Not wearable life support, real pressure design, safety or material certification.
"""
import json
import math

def need(ok,why):
    if not ok:
        raise RuntimeError(why)

def solve(p0,ambient,k):
    if not all(map(math.isfinite,(p0,ambient,k))) or min(p0,ambient)<0 or k<=0:
        raise ValueError("invalid normalized gas/restraint fixture")
    # q=relative volume increase >=0. pressure=p0/(1+q).
    def residual(q):
        return k*q+ambient-p0/(1+q)
    if p0<=ambient:
        return 0.,p0,ambient-p0
    lo,hi=0.,(p0-ambient)/k
    if not math.isfinite(hi):
        raise ValueError("nonrepresentable bracket")
    for _ in range(80):
        mid=(lo+hi)/2
        if residual(mid)>0:
            hi=mid
        else:
            lo=mid
    q=(lo+hi)/2
    p=p0/(1+q)
    if not all(map(math.isfinite,(q,p))):
        raise ValueError("nonrepresentable solution")
    return q,p,0.

def energy(q,p0,a,k):
    return .5*k*q*q+a*q-p0*math.log1p(q)

def main():
    rows=[]
    for p0 in (.8,1.5,3.):
        for ambient in (.5,1.,2.):
            for k in (.5,2.,8.):
                q,p,stop=solve(p0,ambient,k)
                oracle=0. if p0<=ambient else 2*(p0-ambient)/(k+ambient+math.sqrt((k+ambient)**2+4*k*(p0-ambient)))
                need(abs(q-oracle)<1e-12 and abs(p*(1+q)-p0)<1e-12,"quadratic/ideal gas oracle")
                need(abs(k*q+ambient-p-stop)<1e-12 and q*stop<1e-12,"equilibrium and complementarity")
                if q>1e-5:
                    h=1e-6
                    need(abs((energy(q+h,p0,ambient,k)-energy(q-h,p0,ambient,k))/(2*h))<1e-8,"energy stationarity")
                    need(energy(q,p0,ambient,k)<energy(0.,p0,ambient,k),"expanded state energy")
                else:
                    need(energy(1e-6,p0,ambient,k)>=energy(0.,p0,ambient,k),"unilateral stop energy")
                rows.append(dict(p0=p0,ambient=ambient,k=k,q=q,p=p,stop=stop,fixed_volume_pressure_overestimate=(p0/p-1) if p else 0.))
    time=[]
    last_q=math.inf
    for frame in range(72):
        p0=3*math.exp(-.04*frame)
        q,p,stop=solve(p0,1.,2.)
        need(q<=last_q+1e-12 and abs(p*(1+q)-p0)<1e-12,"leak chronology/conservation")
        time.append(dict(frame=frame,p0=p0,q=q,p=p,stop=stop))
        last_q=q
    need(time[0]["q"]>0 and time[-1]["q"]==0 and time[-1]["stop"]>0,"leak stop transition")
    for args in ((1.,1.,0.),(-1.,1.,1.),(1.,math.nan,1.)):
        try:
            solve(*args)
        except ValueError:
            pass
        else:
            raise RuntimeError("invalid bladder accepted")
    need(len(rows)==27,"DOE census")
    print(json.dumps(dict(lane="bladder",cases=len(rows),expanded=sum(r["q"]>0 for r in rows),lower_stop=sum(r["stop"]>0 for r in rows),max_fixed_volume_pressure_overestimate=max(r["fixed_volume_pressure_overestimate"] for r in rows),leak_frames=len(time),first_stop_frame=next(r["frame"] for r in time if r["q"]==0),rows=rows,leak=time),sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
