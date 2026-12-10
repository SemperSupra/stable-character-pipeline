"""Free angle, constrained horizontal translation, synthetic quasi-static plate.
Bracketed stationary roots + local stability only; no global branch completeness.
"""
import json, math, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"wearable-r15-nonlinear-witnesses-20261210"))
import fastener as p
def need(ok,why):
    if not ok: raise RuntimeError(why)
def reduced(a,ks,gaps,F,M):
    u,s=p.solve(a,ks,gaps,F)
    return s["torque"]-M,s["energy"]-F*u-M*a,u,s
def roots(ks,gaps,F,M):
    grid=[-.5+i/64 for i in range(65)]
    ys=[reduced(a,ks,gaps,F,M)[0] for a in grid]
    brackets=[]
    for i in range(64):
        if abs(ys[i])<1e-11: brackets.append((grid[i],grid[i]))
        if ys[i]*ys[i+1]<0: brackets.append((grid[i],grid[i+1]))
    if abs(ys[-1])<1e-11: brackets.append((grid[-1],grid[-1]))
    result=[]
    for lo,hi in brackets:
        flo=reduced(lo,ks,gaps,F,M)[0]
        for _ in range(52):
            m=(lo+hi)/2
            fm=reduced(m,ks,gaps,F,M)[0]
            if flo*fm<=0: hi=m
            else: lo,flo=m,fm
        a=(lo+hi)/2
        if any(abs(a-r["angle"])<1e-8 for r in result): continue
        t,E,u,s=reduced(a,ks,gaps,F,M)
        need(abs(t)<1e-8 and abs(s["force"]-F)<1e-8,"stationarity residual")
        delta=1e-5
        tl,El,_,_=reduced(a-delta,ks,gaps,F,M)
        tr,Er,_,_=reduced(a+delta,ks,gaps,F,M)
        slope=(tr-tl)/(2*delta)
        grad=(Er-El)/(2*delta)
        need(abs(grad-t)<1e-6,"reduced virtual work")
        stable=slope>1e-4 and El>E and Er>E
        unstable=slope<-1e-4 and El<E and Er<E
        result.append(dict(angle=a,u=u,potential=E,torque_residual=abs(t),force_residual=abs(s["force"]-F),slope=slope,gradient_error=abs(grad-t),classification="local_min" if stable else "local_max" if unstable else "unknown",tensions=s["tensions"]))
    return result
def main():
    rows=[]
    for ks in ((800.,800.,800.),(400.,900.,1200.)):
        for midgap in (0.,.012):
            gaps=(0.,midgap,.001)
            for F in (6.,12.):
                for M in (-.03*F,0.,.03*F):
                    rs=roots(ks,gaps,F,M)
                    stable=[r for r in rs if r["classification"]=="local_min"]
                    chosen=min(stable,key=lambda r:r["potential"]) if stable else None
                    rows.append(dict(ks=ks,gap=midgap,F=F,M=M,roots=rs,selected=chosen,status="local_stable_candidate" if chosen else "unknown"))
    for F in (6.,12.):
        rs=roots((800.,)*3,(0.,)*3,F,0.)
        need(any(abs(r["angle"])<1e-10 and r["classification"]=="local_min" for r in rs),"symmetric stable control")
    need(not roots((800.,)*3,(0.,)*3,6.,10.),"large imposed moment unexpectedly sampled root")
    need(len(rows)==24,"census")
    allroots=[r for x in rows for r in x["roots"]]
    need(bool(allroots),"no roots detected")
    print(json.dumps(dict(lane="equilibrium",cases=len(rows),stable_cases=sum(x["selected"] is not None for x in rows),roots=len(allroots),local_min=sum(r["classification"]=="local_min" for r in allroots),local_max=sum(r["classification"]=="local_max" for r in allroots),unknown_roots=sum(r["classification"]=="unknown" for r in allroots),max_force_residual=max(r["force_residual"] for r in allroots),max_torque_residual=max(r["torque_residual"] for r in allroots),max_gradient_error=max(r["gradient_error"] for r in allroots),rows=rows),sort_keys=True,allow_nan=False))
if __name__=="__main__": main()
