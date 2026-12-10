"""Affine pin-free spring-network falsifier, not native cloth calibration."""
from fractions import Fraction as F
import itertools
import json

W,L=F(12,100),F(24,100)
GRIDS=((7,9),(9,7),(11,15),(15,11))
LAYOUTS=('alternating','single','mirror')


def need(ok,msg):
    if not ok:
        raise RuntimeError(msg)


def edges(nx,nz,layout):
    hx,hz=W/(nx-1),L/(nz-1)
    yield from itertools.repeat((hx,F(0)),(nx-1)*nz)
    yield from itertools.repeat((F(0),hz),nx*(nz-1))
    for i,j in itertools.product(range(nx-1),range(nz-1)):
        sign=-1 if layout=='mirror' or (layout=='alternating' and (i+j)%2) else 1
        yield sign*hx,hz


def stiffness(es):
    c=[[F(0) for _ in range(3)] for _ in range(3)]
    for x,z in es:
        q=(x*x,z*z,x*z)
        for i,j in itertools.product(range(3),repeat=2):
            c[i][j]+=q[i]*q[j]/(x*x+z*z)/(W*L)
    return c


def relaxed(c):
    # eps_zz=1, solve zero transverse and shear stress.
    a,b,d=c[0][0],c[0][2],c[2][2]
    u,v=c[0][1],c[2][1]
    det=a*d-b*b
    need(det>0,'nonpositive reduced determinant')
    ex=(-d*u+b*v)/det
    gamma=(b*u-a*v)/det
    eff=c[1][1]+u*ex+v*gamma
    need(eff>0,'nonpositive effective stiffness')
    return eff,ex,gamma


def main():
    rows=[]; controls=0
    for nx,nz in GRIDS:
        base={}
        for layout in LAYOUTS:
            es=list(edges(nx,nz,layout));c=stiffness(es)
            eff,ex,g=relaxed(c)
            for e in ((F(1,10),F(1,20),F(-1,15)),(ex,F(1),g),(F(0),F(1),F(0))):
                direct=sum((x*x*e[0]+z*z*e[1]+x*z*e[2])**2/(2*(x*x+z*z)*W*L) for x,z in es)
                matrix=sum(c[i][j]*e[i]*e[j]/2 for i,j in itertools.product(range(3),repeat=2))
                need(direct==matrix,'independent energy mismatch');controls+=1
            need(c[0][0]*ex+c[0][1]+c[0][2]*g==0 and c[2][0]*ex+c[2][1]+c[2][2]*g==0,'stationarity')
            base[layout]=(c[1][1],eff,g)
        a,s,m=(base[k] for k in LAYOUTS)
        need(a[0]==s[0]==m[0],'fixed-width zero-shear layout control')
        need(s[1]==m[1] and s[2]==-m[2],'mirror control')
        need(a[1]>s[1] and a[2]==0,'relaxation discriminant')
        rows.append(dict(grid=f'{nx}x{nz}',fixed_axial_compliance_ratio=1.,relaxed_single_vs_alternating=float(a[1]/s[1]),uniform_relaxed_shear=float(s[2]),mirror_relaxed_shear=float(m[2])))
    print(json.dumps(dict(scope='unit per-edge central springs, infinitesimal affine field; no native or physical fit',geometries=len(rows)*3,exact_energy_controls=controls,rows=rows),indent=2))


if __name__=='__main__':
    main()
