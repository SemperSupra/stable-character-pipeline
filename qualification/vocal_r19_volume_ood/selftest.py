#!/usr/bin/env python3
"""Pure source-free math preflight: original source is required for native qualification."""
import math
from stress import signed_volume,warped,project
vertices=[[0.,0.,0.],[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]]
faces=[[0,2,1],[0,1,3],[0,3,2],[1,2,3]]
original=signed_volume(vertices,faces)
assert abs(original-1/6)<1e-12
for transform in ('screen_translate','xy_anisotropic','depth_to_height','z_shear'):
    mutated=warped(vertices,transform)
    observed=signed_volume(mutated,faces)
    assert math.isclose(observed,original,rel_tol=1e-12),transform
cam={'inverse_world_rows':[[1.,0.,0.,0.],[0.,1.,0.,0.],[0.,0.,1.,0.],[0.,0.,0.,1.]],'ortho_scale':3.,'shift_x':0.,'shift_y':0.}
a=project(vertices,cam)
assert a==[.5,.5+1/3,.5,.5+1/3]
mut=warped(vertices,'screen_translate')
b=project(mut,cam)
assert abs((b[0]-a[0])*256-.65/3*256)<1e-10
bad=[list(x) for x in vertices];bad[0][0]=float('nan')
try:signed_volume(bad,faces)
except AssertionError:pass
else:raise AssertionError('NaN mutation wrongly admitted')
# Source-shape-inspired independent ellipsoid preflight. It is NOT the pinned
# original Blender source, but it tests that every adversary has sufficient
# projected camera reach without lowering the hard >3px native acceptance gate.
points=[]
for j in range(17):
    phi=-math.pi/2+j*math.pi/16
    for i in range(24):
        theta=2*math.pi*i/24
        points.append([.285*math.cos(phi)*math.cos(theta),
                       .085*math.cos(phi)*math.sin(theta),.052*math.sin(phi)])
front={'inverse_world_rows':[[1.,0.,0.,0.],[0.,0.,1.,0.],
                             [0.,-1.,0.,0.],[0.,0.,0.,1.]],
       'ortho_scale':3.,'shift_x':0.,'shift_y':0.}
baseline=project(points,front)
reaches={}
for name in ('screen_translate','xy_anisotropic','depth_to_height','z_shear'):
    after=project(warped(points,name),front)
    measured=max(abs(a-b) for a,b in zip(baseline,after))*256
    assert measured>3.,(name,measured)
    reaches[name]=round(measured,5)

print('PASS_R19_B_PURE_GEOMETRY_CONTROL 4 determinant-one deformations and strong projection preflight',reaches,'NaN HOLD; not native Blender')
