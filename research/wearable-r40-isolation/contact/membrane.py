"""Independent R39 ring-4 benchmark in SI units, with synthetic coefficients."""
import json
import math

H = .024
L = 10*H
A = 4*H
T = 1.     # Integrated meridional tension, N
K = 400.   # Circumferential restoring coefficient, N/m^2
EASE_MM = {
    "regular-profile": (6.,)*11,
    "full-adaptive": (4.,4.1,4.45,5.55,7.15,8.25,8.6,7.95,6.8,5.15,4.),
}


def obstacle(case, frame):
    """Minimum outward displacement from the neutral 24-gon apothem."""
    if type(frame) is not int or not 1 <= frame <= 72 or case not in EASE_MM:
        raise ValueError("fixture")
    peak = 6 if frame <= 36 else 8
    amplitude = peak*math.sin(math.pi*((frame-1)%36)/36)**2
    return tuple((amplitude*max(0.,1-abs(i-4)/2)-e)*.001
                 for i,e in enumerate(EASE_MM[case]))


def exact(bounds, z):
    """Continuum point-contact solution, after verifying the supporting slopes."""
    if len(bounds)!=11 or not all(map(math.isfinite,bounds)) or not 0 <= z <= L:
        raise ValueError("domain")
    if any(x>0 for i,x in enumerate(bounds) if i!=4):
        raise ValueError("multiple positive obstacle knots")
    d = max(0.,bounds[4])
    q = math.sqrt(K/T)
    left = d*q*math.tanh(q*A)
    right = -d*q/math.tanh(q*(L-A))
    if d and ((d-bounds[3])/H < left or (bounds[5]-d)/H > right):
        raise ValueError("unsupported contact width")
    u = (d*math.cosh(q*z)/math.cosh(q*A) if z<=A else
         d*math.sinh(q*(L-z))/math.sinh(q*(L-A)))
    return u,T*(left-right)


def system(n, linear):
    """Condense a free membrane interval or discretize with linear basis functions."""
    h = H/n
    if linear:
        diag,off = T/h+K*h/3, -T/h+K*h/6
    else:
        q = math.sqrt(K/T)
        diag,off = T*q/math.tanh(q*h), -T*q/math.sinh(q*h)
    # Omit the prescribed top DOF. The lower end has only one element.
    return [diag]+[2*diag]*(10*n-1),off


def free_solve(diag,off,active):
    """Solve the tridiagonal equilibrium with the current contact nodes fixed."""
    a = diag[:]
    b = [0.]*len(diag)
    link = [off]*(len(diag)-1)
    for i,d in active.items():
        a[i],b[i] = 1.,d
        for j in (i-1,i+1):
            if 0<=j<len(a):
                link[min(i,j)]=0.
                if j not in active:
                    b[j]-=off*d
    for i,c in enumerate(link):
        a[i+1]-=c*c/a[i]
        b[i+1]-=c*b[i]/a[i]
    for i in reversed(range(len(a))):
        b[i]=(b[i]-(link[i]*b[i+1] if i<len(link) else 0.))/a[i]
    return b


def solve(bounds,n,*,linear=False,contact=True):
    """Primal active set. No prior knowledge of the contact station."""
    if (type(n) is not int or not 1<=n<=64 or len(bounds)!=11 or
            not all(map(math.isfinite,bounds)) or bounds[-1]>0):
        raise ValueError("mesh or obstacle")
    g=[x+(y-x)*j/n for x,y in zip(bounds,bounds[1:]) for j in range(n)]
    diag,off=system(n,linear)
    active={}
    for _ in range(2*len(g)+1):
        u=free_solve(diag,off,active)+[0.]
        r=[k*u[i]+off*(u[i+1]+(u[i-1] if i else 0.)) for i,k in enumerate(diag)]
        gap=[u[i]-x for i,x in enumerate(g)]
        worst=min(range(len(g)),key=gap.__getitem__)
        if contact and gap[worst] < -1e-13:
            active[worst]=g[worst]
            continue
        if active and min(r[i] for i in active)<-1e-12:
            del active[min(active,key=r.__getitem__)]
            continue
        force=[r[i] if i in active else 0. for i in range(len(r))]
        residual=max(abs(x-y) for x,y in zip(r,force))
        complement=max(abs(x*y) for x,y in zip(gap,force))
        energy=.5*math.fsum(x*y for x,y in zip(u,r))
        # Positive magnitudes opposing the outward contact load.
        top=-off*u[-2]
        hoop=(diag[0]+off)*math.fsum(a+b for a,b in zip(u,u[1:]))
        balance=math.fsum(force)-top-hoop
        if residual>1e-11 or complement>1e-14 or abs(balance)>1e-11:
            raise ArithmeticError("contact equilibrium")
        return dict(u=u,reaction_N=math.fsum(force),active=sorted(active),
                    gap_m=min(min(gap),-bounds[-1]),energy_J=energy,
                    top_N=top,hoop_N=hoop,balance_N=balance,
                    residual_N=residual,complementarity_J=complement)
    raise ArithmeticError("active set did not settle")


def audit(case):
    states=[]
    for f in range(1,73):
        g=obstacle(case,f)
        d,F=exact(g,A)
        rows=[solve(g,n) for n in (1,2,3)]
        if any(abs(x["reaction_N"]-F)>1e-11 or x["gap_m"] < -1e-12 for x in rows):
            raise ArithmeticError("mesh comparison")
        states.append(dict(frame=f,displacement_m=d,reaction_N=F,
            disabled_gap_m=solve(g,1,contact=False)["gap_m"],
            top_N=rows[0]["top_N"],hoop_N=rows[0]["hoop_N"],
            max_imbalance_N=max(abs(x["balance_N"]) for x in rows),
            max_residual_N=max(x["residual_N"] for x in rows),
            max_force_error_N=max(abs(x["reaction_N"]-F) for x in rows)))
    active=[r["frame"] for r in states if r["reaction_N"]>1e-12]
    peak=states[54]
    reference=peak["reaction_N"]
    return dict(case=case,peak=peak,active_frames=active,
                max_imbalance_N=max(x["max_imbalance_N"] for x in states),
                max_residual_N=max(x["max_residual_N"] for x in states),
                max_force_error_N=max(x["max_force_error_N"] for x in states),
                linear_reaction_error_pct={str(n):100*abs(
                    solve(obstacle(case,55),n,linear=True)["reaction_N"]/reference-1)
                    for n in (1,2,3,6,12)})


def report():
    return dict(scope="axisymmetric static obstacle only",T_N=T,K_N_m2=K,
                frames_per_case=72,subdivisions=[1,2,3],cases=[audit(k) for k in EASE_MM],
                physical_fit=None,measured_pressure=None)


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,allow_nan=False))
