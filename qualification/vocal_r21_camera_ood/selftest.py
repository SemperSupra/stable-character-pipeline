#!/usr/bin/env python3
"""Standalone independent source-neutral camera math false-acceptance smoke test."""
import importlib.util
from pathlib import Path
p=Path(__file__).with_name('oracle.py')
spec=importlib.util.spec_from_file_location('r21camera',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
cam={'inverse_world_rows':[[1.,0.,0.,0.],[0.,1.,0.,0.],[0.,0.,1.,0.],[0.,0.,0.,1.]],
     'ortho_scale':3.0,'shift_x':0.,'shift_y':0.}
assert m.computed_bbox([[0.,0.,0.],[1.,0.,0.],[0.,1.,0.],[0.,0.,1.] ],cam)==[.5,.5+1/3,.5,.5+1/3]
try:m.computed_bbox([[0.,0.,0.],[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]],{**cam,'shift_x':.1})
except AssertionError:pass
else:raise AssertionError('SHIFTED_CAMERA_FALSE_PASS')
print('PASS_R21_B_SOURCE_NEUTRAL_CAMERA_MATH_NO_NATIVE_CLAIM')
