"""Finite prescribed-angle rigid plate, actual planar tensile attachment vectors.
Solve vertical translation under imposed force; report holding torque, not free joint dynamics.
"""
import json, math
def need(ok,why):
    if not ok: raise RuntimeError(why)
XS=(-.1,0.,.1)
H=.2
def state(u,a,ks,gaps,linear=False):
    terms=[]
    for x,k,g in zip(XS,ks,gaps):
        if linear:
            dx=0.;dy=H+u+x*a
            rx=x;ry=0.
        else:
            rx=x*math.cos(a);ry=x*math.sin(a)
            dx=rx-x;dy=H+u+ry
        length=math.hypot(dx,dy)
        need(dy>0 and length>0,"fixture must remain above anchors")
        e=max(0.,length-H-g)
        t=k*e
        fx=t*dx/length;fy=t*dy/length
        terms.append((fy,rx*fy-ry*fx,t,.5*k*e*e))
    return dict(force=math.fsum(t[0] for t in terms),torque=math.fsum(t[1] for t in terms),tensions=[t[2] for t in terms],energy=math.fsum(t[3] for t in terms))
def solve(a,ks,gaps,F,linear=False):
    if len(ks)!=3 or len(gaps)!=3 or not all(math.isfinite(v) for v in (a,F,*ks,*gaps)) or abs(a)>.8 or min(ks)<=0 or min(gaps)<0 or F<=0:
        raise ValueError("out of domain")
    lo,hi=-.09,.12
    need(state(lo,a,ks,gaps,linear)["force"]<F<state(hi,a,ks,gaps,linear)["force"],"force outside bracket")
    for _ in range(70):
        m=(lo+hi)/2
        if state(m,a,ks,gaps,linear)["force"]>F: hi=m
        else: lo=m
    u=(lo+hi)/2
    return u,state(u,a,ks,gaps,linear)
def main():
    rows=[]
    for ks in ((800.,800.,800.),(400.,900.,1200.)):
        for midgap in (0.,.006,.015):
            gaps=(0.,midgap,.001)
            for F in (6.,12.):
                for a in (-.6,-.3,0.,.3,.6):
                    u,s=solve(a,ks,gaps,F)
                    ul,l=solve(a,ks,gaps,F,True)
                    need(abs(s["force"]-F)<1e-10,"vertical force residual")
                    h=1e-6
                    du=(state(u+h,a,ks,gaps)["energy"]-state(u-h,a,ks,gaps)["energy"])/(2*h)
                    da=(state(u,a+h,ks,gaps)["energy"]-state(u,a-h,ks,gaps)["energy"])/(2*h)
                    need(abs(du-F)<1e-6 and abs(da-s["torque"])<1e-6,"virtual work mismatch")
                    need(min(s["tensions"])>=0,"compression")
                    if a==0: need(max(abs(u-ul),abs(s["torque"]-l["torque"]))<1e-10,"zero angle equivalence")
                    rows.append(dict(ks=ks,gap=midgap,F=F,angle=a,u=u,linear_u=ul,torque=s["torque"],linear_torque=l["torque"],force_residual=abs(s["force"]-F),virtual_work_residual=max(abs(du-F),abs(da-s["torque"])),tensions=s["tensions"],linear_tensions=l["tensions"]))
    for a in (.3,.6):
        u,s=solve(a,(800.,)*3,(0.,)*3,9.)
        v,t=solve(-a,(800.,)*3,(0.,)*3,9.)
        need(abs(u-v)<1e-12 and abs(s["torque"]+t["torque"])<1e-12,"mirror symmetry")
    try: solve(math.nan,(800.,)*3,(0.,)*3,9.)
    except ValueError: pass
    else: raise RuntimeError("nonfinite admitted")
    need(len(rows)==60,"census")
    print(json.dumps(dict(lane="fasteners",cases=len(rows),max_torque_difference=max(abs(r["torque"]-r["linear_torque"]) for r in rows),max_tension_difference=max(max(abs(a-b) for a,b in zip(r["tensions"],r["linear_tensions"])) for r in rows),max_force_residual=max(r["force_residual"] for r in rows),max_virtual_work_residual=max(r["virtual_work_residual"] for r in rows),slack_cases=sum(min(r["tensions"])<1e-9 for r in rows),rows=rows),sort_keys=True,allow_nan=False))
if __name__=="__main__": main()
