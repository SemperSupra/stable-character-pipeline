"""R34-B: independent finite-strain hyperelastic constitutive oracle; not FEM adoption."""
import json, math

def need(ok,why):
    if not ok: raise ValueError(why)

def det(a):
    return a[0][0]*(a[1][1]*a[2][2]-a[1][2]*a[2][1])-a[0][1]*(a[1][0]*a[2][2]-a[1][2]*a[2][0])+a[0][2]*(a[1][0]*a[2][1]-a[1][1]*a[2][0])

def transpose(a):return [[a[j][i] for j in range(3)] for i in range(3)]
def mm(a,b):return [[sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
def diag(x,y,z):return [[x,0.,0.],[0.,y,0.],[0.,0.,z]]
def inverse_transpose(a):
    j=det(a)
    need(math.isfinite(j) and j>0,'nonpositive/nonfinite J')
    # Column-wise cofactors: differentiating determinant w.r.t. F_ij.
    return [[(a[(i+1)%3][(k+1)%3]*a[(i+2)%3][(k+2)%3]-a[(i+1)%3][(k+2)%3]*a[(i+2)%3][(k+1)%3])/j for k in range(3)] for i in range(3)]

def model(f,mu,kappa):
    need(math.isfinite(mu) and math.isfinite(kappa) and mu>0 and kappa>0,'constitutive coefficients')
    j=det(f);need(math.isfinite(j) and j>0,'inadmissible determinant')
    g=inverse_transpose(f);ln=math.log(j)
    i1=sum(x*x for row in f for x in row)
    w=mu/2*(i1-3-2*ln)+kappa/2*ln*ln
    p=[[mu*(f[i][k]-g[i][k])+kappa*ln*g[i][k] for k in range(3)] for i in range(3)]
    need(math.isfinite(w) and all(math.isfinite(x) for row in p for x in row),'nonfinite constitutive result')
    return w,p,j

def run():
    rot=[[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]]
    tests={
      'identity':diag(1.,1.,1.),
      'isochoric_diagonal':diag(1.05,.96,1/(1.05*.96)),
      'uniaxial':diag(1.08,1.,1.),
      'finite_shear':[[1.,.2,0.],[0.,1.,0.],[0.,0.,1.]],
      'volume_change':diag(1.02,1.01,1.),
      'mixed':[[1.04,.13,.04],[.03,.96,-.01],[.01,.02,1.02]],
    }
    worst=0.;n=0;covariance=0;isochoric=0
    for kappa in (2.,20.,200.,2000.):
        for name,f in tests.items():
            mu=1.5;w,p,j=model(f,mu,kappa)
            if name in ('identity','isochoric_diagonal','finite_shear'):isochoric+=abs(j-1)<1e-12
            # Independent centered energy derivative, all nine components.
            for i in range(3):
                for a in range(3):
                    h=1e-6
                    plus=[row.copy() for row in f];minus=[row.copy() for row in f]
                    plus[i][a]+=h;minus[i][a]-=h
                    derivative=(model(plus,mu,kappa)[0]-model(minus,mu,kappa)[0])/(2*h)
                    relative=abs(derivative-p[i][a])/(1+abs(p[i][a]));worst=max(worst,relative)
                    need(relative<2e-6,'first Piola/energy mismatch '+name)
                    n+=1
            rf=mm(rot,f);rw,rp,rj=model(rf,mu,kappa)
            need(abs(w-rw)<1e-10*(1+abs(w)) and abs(j-rj)<1e-10,'rigid rotation frame-indifference')
            expected=mm(rot,p)
            need(max(abs(expected[i][a]-rp[i][a]) for i in range(3) for a in range(3))<1e-9*(1+abs(kappa)),'stress covariance')
            covariance+=1
    # Equal J does not imply equal distortion; scalar volume gates lose this difference.
    w0,_,j0=model(tests['identity'],1.5,200)
    w1,_,j1=model(tests['finite_shear'],1.5,200)
    need(abs(j0-j1)<1e-12 and w1>w0,'volume-only constitutive false accept')
    invalid=0
    for bad in (diag(-1.,1.,1.),diag(0.,1.,1.),diag(float('nan'),1.,1.)):
        try:model(bad,1.5,200)
        except ValueError:invalid+=1
        else:raise ValueError('inverted/collapsed/nonfinite deformation accepted')
    for coeffs in ((0.,10.),(1.,-1.),(float('nan'),1.)):
        try:model(diag(1.,1.,1.),*coeffs)
        except ValueError:invalid+=1
        else:raise ValueError('bad material coefficients accepted')
    print(json.dumps(dict(lane='finite_strain',profiles=len(tests),bulk_moduli=4,gradient_checks=n,covariant_rotations=covariance,isochoric_profiles=isochoric,invalid_controls=invalid,max_relative_gradient_error=worst,same_volume_distinct_energy=w1-w0,scope='synthetic compressible Neo-Hookean material oracle; no contact or native tissue solve'),sort_keys=True,allow_nan=False))
if __name__=='__main__':run()
