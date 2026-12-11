#!/usr/bin/env python3
"""R36-D: source-original topological falsifier for dedicated quad shear edges.

Counts derived from Blender 5.2.x documented source-code nested-face loops.
Does NOT establish executable 5.2.5 spring counts or shear force magnitude.
"""
import json,math

def need(ok,why):
    if not ok:raise ValueError(why)

def geometry(nx,nz,variant):
    need(type(nx) is int and type(nz) is int and nx>=3 and nz>=3 and variant in ('tri','quad'),'invalid grid')
    v=[(-.06+.12*i/(nx-1),0.,.06+.24*j/(nz-1)) for j in range(nz) for i in range(nx)]
    f=[]
    for j in range(nz-1):
        for i in range(nx-1):
            a=j*nx+i;b=a+1;e=a+nx;d=e+1
            if variant=='quad':f.append((a,b,d,e))
            else:
                reverse=(i+j)%2
                f.extend(((a,b,e),(b,d,e)) if reverse else ((a,b,d),(a,d,e)))
    return v,f

def area_xy(v,poly):
    # Signed cross-section in (x,z) for a planar membrane.
    return sum(v[poly[i]][0]*v[poly[(i+1)%len(poly)]][2]-v[poly[(i+1)%len(poly)]][0]*v[poly[i]][2] for i in range(len(poly)))/2

def dedicated_shear_count(faces):
    # Mirror of 5.2.x code's loops: for j in [1,n-2], (0,j) if j>1,
    # and (j,k) for k>=j+2. Count only NON-structural shear candidates.
    out=[]
    for face in faces:
        if len(face)>3:
            for j in range(1,len(face)-1):
                if j>1:out.append(tuple(sorted((face[0],face[j]))))
                for k in range(j+2,len(face)):out.append(tuple(sorted((face[j],face[k]))))
    return out

def check(nx,nz):
    v,t=geometry(nx,nz,'tri');qv,q=geometry(nx,nz,'quad')
    need(v==qv,'quad/triangle vertex identity')
    need(len(t)==2*(nx-1)*(nz-1) and len(q)==(nx-1)*(nz-1),'face census')
    need(all(area_xy(v,f)>0 for f in t+q),'orientation/degeneracy')
    need(abs(sum(area_xy(v,f) for f in t)-sum(area_xy(v,f) for f in q))<1e-12,'footprint')
    ts=dedicated_shear_count(t);qs=dedicated_shear_count(q)
    need(len(ts)==0 and len(qs)==2*len(q),'source-modeled diagonal shear count')
    need(len(set(qs))==len(qs) and all(a!=b for a,b in qs),'duplicate dedicated shear candidate')
    # Affine in-plane shear preserves total signed polygon area but loads
    # diagonal quad spring lengths, even with no change in projected footprint.
    deformed=[(x+.1*(z-.30),y,z) for x,y,z in v]
    need(abs(sum(area_xy(v,f) for f in q)-sum(area_xy(deformed,f) for f in q))<1e-12,'affine area invariant')
    qenergy=sum((math.dist(deformed[a],deformed[b])-math.dist(v[a],v[b]))**2 for a,b in qs)
    need(qenergy>1e-6,'mode unable to load modeled diagonals')
    return dict(nx=nx,nz=nz,vertices=len(v),triangles=len(t),quads=len(q),
                source_modeled_tri_explicit_shear=len(ts),source_modeled_quad_explicit_shear=len(qs),
                original_membrane_area=sum(area_xy(v,f) for f in q),affine_shear_diag_energy=qenergy)

def main():
    rows=[check(x,z) for x,z in ((7,9),(9,7),(8,10),(10,8))]
    bad=0
    for args in ((2,9,'tri'),(7,2,'quad'),(7,9,'hex'),(False,9,'tri')):
        try:geometry(*args)
        except ValueError:bad+=1
        else:raise ValueError('invalid geometry accepted')
    v,q=geometry(7,9,'quad')
    flipped=[tuple(reversed(f)) for f in q]
    need(all(area_xy(v,f)<0 for f in flipped),'winding negative missing')
    broken=q.copy();broken[0]=(0,0,1,1)
    need(area_xy(v,broken[0])==0,'degenerate face negative missing')
    print(json.dumps(dict(lane='spring_graph',rows=rows,invalid_controls=bad,negative_windings=len(flipped),
      scope='5.2.x neighbor-source loop model, original geometry only; no verified 5.2.5 internal spring/readback or actual material law'),sort_keys=True,allow_nan=False))
if __name__=='__main__':main()
