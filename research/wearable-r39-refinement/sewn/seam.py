"""One rotationally repeated panel on tangential guides. SI units."""
import importlib.util
import json
import math
from pathlib import Path

src = Path(__file__).resolve().parents[2]/"wearable-r38-sleeve"/"pattern.py"
spec = importlib.util.spec_from_file_location("r38_net_pattern",src)
pattern = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pattern)


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def sub(a,b):
    return tuple(x-y for x,y in zip(a,b,strict=True))


def metric(xyz):
    """Planar intrinsic coordinates from the three 3D edge lengths."""
    a,b,c = xyz
    w = math.dist(a,b)
    u = dot(sub(b,a),sub(c,a))/w
    return ((0.,0.),(w,0.),(u,math.sqrt(math.dist(a,c)**2-u*u)))


def element(uv):
    a,b,c = uv
    x,y = sub(b,a)
    s,t = sub(c,a)
    det = x*t-y*s
    if not math.isfinite(det) or det<=0:
        raise ValueError("turned or invalid material triangle")
    # Half weight for each diagonal to retain mirror symmetry.
    return det/4, (((y-t)/det,(s-x)/det),(t/det,-s/det),(-y/det,x/det))


def setup(net, preformed=False):
    """Validate all joins before reducing to a single cyclic panel."""
    shape,method = net["shape"],net["method"]
    maps = net["panel_to_mesh"]
    n = len(maps)
    xyz,quads,pins = pattern.sleeve(shape,method)
    expected = pattern.flatten(shape,method,n)
    # Enforce ordered provenance including the wrap, even for equal-length seams.
    for name in ("panel_to_mesh","sew_right_to_next_left","panel_quads","net_panel_xy","units"):
        if json.dumps(net[name],allow_nan=False)!=json.dumps(expected[name],allow_nan=False):
            raise ValueError("unexpected "+name)
    edges = [tuple(pair) for pair in net["sew_right_to_next_left"]]
    for k,mapping in enumerate(maps):
        if any(mapping[r]!=maps[(k+1)%n][l] for r,l in edges):
            raise ValueError("open seam index")
    assembled = [tuple(m[i] for i in q) for q in net["panel_quads"] for m in maps]
    if sorted(assembled)!=sorted(quads):
        raise ValueError("panel census")
    points = [xyz[i] for i in maps[0]]
    tangents = [(-y/math.hypot(x,y),x/math.hypot(x,y),0.) for x,y,z in points]
    pinned = {i for i,v in enumerate(maps[0]) if v in pins}
    cells = []
    for a,b,c,d in net["panel_quads"]:
        for ids in ((a,b,c),(a,c,d),(a,b,d),(b,c,d)):
            uv = (metric([points[i] for i in ids]) if preformed else
                  [net["net_panel_xy"][i] for i in ids])
            cells.append((ids,*element(uv)))
    return points,tangents,pinned,edges,cells


def evaluate(model,u,mu=1.):
    """Finite Green strain energy and exact first and second variations."""
    points,tangents,_,_,cells = model
    if (len(u)!=len(points) or any(not math.isfinite(x) for x in u)
            or not math.isfinite(mu) or mu<=0):
        raise ValueError("invalid displacement or modulus")
    pos = [tuple(x+d*y for x,y in zip(p,t)) for p,t,d in zip(points,tangents,u)]
    energy = 0.
    gradient = [0.]*len(u)
    hessian = [[0.]*len(u) for _ in u]
    for ids,area,grads in cells:
        a,b,c = [pos[i] for i in ids]
        v,w = sub(b,a),sub(c,a)
        if ((v[1]*w[2]-v[2]*w[1])*a[0]+(v[2]*w[0]-v[0]*w[2])*a[1])<=0:
            raise ValueError("inverted triangle")
        f,h = [tuple(grads[1][k]*x+grads[2][k]*y for x,y in zip(v,w)) for k in (0,1)]
        xx,xy,yy = dot(f,f)-1,dot(f,h),dot(h,h)-1
        weight = mu*area
        energy += weight*(xx*xx+yy*yy+2*xy*xy)/4
        basis = [(i,g,(dot(f,tangents[i]),dot(h,tangents[i]))) for i,g in zip(ids,grads)]
        for i,gi,qi in basis:
            s = (xx*gi[0]+xy*gi[1],xy*gi[0]+yy*gi[1])
            gradient[i] += weight*dot(qi,s)
            for j,gj,qj in basis:
                hessian[i][j] += weight*(dot(tangents[i],tangents[j])*dot(s,gj)
                    +dot(qi,gj)*dot(qj,gi)+dot(qi,qj)*dot(gi,gj))
    return energy,gradient,hessian


def newton(h,g):
    """Positive pivots are also a local stability check in the reduced space."""
    n = len(g)
    L = [[0.]*n for _ in g]
    y = [0.]*n
    for i in range(n):
        for j in range(i+1):
            t = h[i][j]-sum(L[i][k]*L[j][k] for k in range(j))
            if i==j and t<=0:
                raise ValueError("lost positive definiteness")
            L[i][j] = math.sqrt(t) if i==j else t/L[j][j]
        y[i] = (-g[i]-dot(L[i][:i],y[:i]))/L[i][i]
    for i in reversed(range(n)):
        y[i] = (y[i]-sum(L[j][i]*y[j] for j in range(i+1,n)))/L[i][i]
    return y


def solve(model,closed,mu=1.):
    points,_,pinned,seams,_ = model
    partner = dict(seams) if closed else {}
    ids = [partner.get(i,i) for i in range(len(points))]
    free = sorted(set(ids)-pinned)
    groups = [[i for i,j in enumerate(ids) if j==k] for k in free]
    u = [0.]*len(points)
    for it in range(24):
        energy,g,h = evaluate(model,u,mu)
        grad = [sum(g[i] for i in a) for a in groups]
        H = [[sum(h[i][j] for i in a for j in b) for b in groups] for a in groups]
        direction = newton(H,grad)
        residual = max(map(abs,grad))
        if residual<1e-11:
            break
        for k in range(20):
            step = 2.**-k
            trial = u.copy()
            for group,dx in zip(groups,direction):
                for i in group:
                    trial[i]+=step*dx
            moved,load,_ = evaluate(model,trial,mu)
            balance = max(abs(sum(load[i] for i in a)) for a in groups)
            # When the energy drop is smaller than the sum's roundoff, demand
            # independent progress in equilibrium before accepting the step.
            if (moved <= energy+1.e-4*step*dot(grad,direction)
                    or (moved<=energy+256*math.ulp(energy) and balance<.5*residual)):
                u=trial
                break
        else:
            raise ValueError(f"line search stalled {it} {residual} {energy}")
    else:
        raise ValueError("no equilibrium")
    # Positive definite on each unrestricted panel (top pinned) implies
    # positive definite after any inter-panel ties, including noncyclic modes.
    if closed:
        full = [i for i in range(len(points)) if i not in pinned]
        newton([[h[i][j] for j in full] for i in full],[0.]*len(full))
    free_seams = [(r,l) for r,l in seams if r not in pinned]
    return dict(panel_energy_J=energy,free_residual_N=residual,steps=it,
                max_tangential_gap_m=max(abs(u[r]-u[l]) for r,l in free_seams),
                right_tie_force_N=[g[r] for r,l in free_seams],
                peak_tie_N=max(abs(g[r]) for r,l in free_seams),
                guide_radial_drift_m=max(math.hypot(*p[:2],d)-math.hypot(*p[:2])
                                          for p,d in zip(points,u)),
                displacement_m=u)


def compare(shape,method,gores):
    net = pattern.flatten(shape,method,gores)
    model = setup(net)
    closed = solve(model,True)
    released = solve(model,False)
    preformed = solve(setup(net,True),True)
    return dict(shape=shape,method=method,gores=gores,
                initial_flat_J=gores*evaluate(model,[0.]*len(model[0]))[0],
                sewn_J=gores*closed["panel_energy_J"],released_J=gores*released["panel_energy_J"],
                preformed_J=gores*preformed["panel_energy_J"],
                right_tie_force_N=closed["right_tie_force_N"],
                peak_tie_N=closed["peak_tie_N"],released_gap_m=released["max_tangential_gap_m"],
                peak_guide_drift_m=max(r["guide_radial_drift_m"] for r in (closed,released)),
                max_residual_N=max(r["free_residual_N"] for r in (closed,released,preformed)))


def report():
    return dict(scope="cyclic tangential guides, top pinned, bilateral ties, synthetic membrane",
                mu_N_per_m=1.,physical_fit=None,thread_strength=None,
                cases=[compare(s,"adaptive",g) for s in pattern.SHAPES
                       for g in (pattern.choose(s,"adaptive")//2,pattern.choose(s,"adaptive"),24)]
                      +[compare("regular","tube",8)])


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,allow_nan=False))
