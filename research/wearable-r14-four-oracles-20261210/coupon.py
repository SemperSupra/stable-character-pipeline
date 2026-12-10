"""Synthetic 1D axial/bending continuum-energy patch test, not a cloth solver."""
import json
import math

def need(ok,why):
    if not ok:
        raise RuntimeError(why)

def coupon(n,L,EA,EI,rhoA,e,k,scaled=True):
    if n not in (8,16,32) or not all(math.isfinite(x) for x in (L,EA,EI,rhoA,e,k)) or min(L,EA,EI,rhoA)<=0 or e<=-1:
        raise ValueError("invalid original coupon")
    h=L/n
    h0=L/8
    # Elastic stretch of each segment in reference arc-length coordinates.
    hs=h if scaled else h0
    axial=math.fsum(.5*EA/hs*(e*h)**2 for _ in range(n))
    # Interior tangent changes plus imposed half-cell tangent boundary terms.
    bending=math.fsum([.5*EI/hs*(k*h)**2]*(n-1)+[.5*EI/(hs/2)*(k*h/2)**2]*2)
    no_boundary=math.fsum(.5*EI/h*(k*h)**2 for _ in range(n-1))
    masses=[rhoA*h/2]+[rhoA*h]*(n-1)+[rhoA*h/2]
    inertia=math.fsum(m*((i/n-.5)*L)**2 for i,m in enumerate(masses))
    if not all(map(math.isfinite,(axial,bending,no_boundary,inertia))):
        raise ValueError("nonfinite derived result")
    return axial,bending,no_boundary,math.fsum(masses),inertia

def main():
    rows=[]
    for n in (8,16,32):
        for L in (.3,.6):
            for e in (.03,.08,.15):
                for k in (.2,1.,2.):
                    EA,EI,rhoA=120.,.08,.22
                    a,b,missing,mass,I=coupon(n,L,EA,EI,rhoA,e,k)
                    af,bf,*_=coupon(n,L,EA,EI,rhoA,e,k,False)
                    ua,ub=.5*EA*L*e*e,.5*EI*L*k*k
                    need(math.isclose(a,ua,rel_tol=1e-12) and math.isclose(b,ub,rel_tol=1e-12),"continuum patch energy")
                    need(math.isclose(mass,rhoA*L,rel_tol=1e-12),"lumped total mass")
                    need(math.isclose(I/(rhoA*L**3/12)-1,2/n**2,abs_tol=1e-12),"trapezoid inertia oracle")
                    need(math.isclose(missing/ub,1-1/n,rel_tol=1e-12),"omitted boundary falsifier")
                    need(math.isclose(af/ua,8/n,rel_tol=1e-12) and math.isclose(bf/ub,8/n,rel_tol=1e-12),"frozen coefficient falsifier")
                    d=1e-6
                    plus=coupon(n,L,EA,EI,rhoA,e+d,k)[0]
                    minus=coupon(n,L,EA,EI,rhoA,e-d,k)[0]
                    f=(plus-minus)/(2*d*L)
                    plus=coupon(n,L,EA,EI,rhoA,e,k+d)[1]
                    minus=coupon(n,L,EA,EI,rhoA,e,k-d)[1]
                    moment=(plus-minus)/(2*d*L)
                    need(math.isclose(f,EA*e,rel_tol=1e-8) and math.isclose(moment,EI*k,rel_tol=1e-8),"energy derivative oracle")
                    rows.append(dict(n=n,L=L,strain=e,curvature=k,scaled_energy_error=max(abs(a/ua-1),abs(b/ub-1)),fixed_energy_error=max(abs(af/ua-1),abs(bf/ub-1)),omitted_boundary_error=abs(missing/ub-1),inertia_relative_error=I/(rhoA*L**3/12)-1))
    for args in ((0,.3,120,.08,.22,.1,.2),(8,.3,120,.08,.22,-1,.2),(8,.3,120,.08,.22,.1,math.nan),(8,.3,120,-.08,.22,.1,.2)):
        try:
            coupon(*args)
        except ValueError:
            pass
        else:
            raise RuntimeError("invalid coupon accepted")
    need(len(rows)==54,"DOE census")
    print(json.dumps(dict(lane="coupon",cases=len(rows),max_scaled_energy_error=max(r["scaled_energy_error"] for r in rows),max_fixed_energy_error=max(r["fixed_energy_error"] for r in rows),max_omitted_boundary_error=max(r["omitted_boundary_error"] for r in rows),max_inertia_error_by_density={str(n):max(r["inertia_relative_error"] for r in rows if r["n"]==n) for n in (8,16,32)},rows=rows),sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
