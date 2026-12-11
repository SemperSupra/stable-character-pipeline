#!/usr/bin/env python3
"""Pure source-free volume algebra falsifier, not native or anatomical proof."""
import math
from oracle import volume, bbox
v=[[0.,0.,0.],[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]]
faces=[[0,2,1],[0,1,3],[0,3,2],[1,2,3]]
ref=volume(v,faces)
assert math.isclose(ref,1/6,rel_tol=1e-12)
for w in (0.,.125,.25,.5,.75,1.):
    x,y=(1-.24*w),(1+.08*w)
    for dose in (0.,.5,1.,1.25):
        z=1+dose*(1/(x*y)-1)
        changed=[[a*x,b*y,c*z] for a,b,c in v]
        got=volume(changed,faces)
        expected=ref*((1-dose)*x*y+dose)
        assert math.isclose(got,expected,rel_tol=1e-12), (w,dose,got,expected)
cam={'world_to_camera_rows':[[1.,0.,0.,0.],[0.,1.,0.,0.],[0.,0.,1.,0.],[0.,0.,0.,1.]],'ortho_scale':3.,'shift_x':0.,'shift_y':0.}
assert bbox(cam,v)==[.5,.5+1/3,.5,.5+1/3]
negative=[list(x) for x in v];negative[1][0]=float('nan')
try:volume(negative,faces)
except AssertionError:pass
else:raise AssertionError('nonfinite false pass')
print('PASS_R19_A_PURE_GEOMETRY_ALGEBRA 24 dose/phase cells, positive tetra and NaN HOLD; not native Blender')
