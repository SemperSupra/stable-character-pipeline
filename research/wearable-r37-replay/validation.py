"""Common checks on measured observations and declared settings."""
import math
import json
from attachment import require


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def vector(v, n):
    return isinstance(v, list) and len(v) == n and all(number(x) for x in v)


def close(x, y, tol=1e-6):
    return number(x) and abs(x-y) <= tol


def identical(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def settings(actual, k, parameter="baseline"):
    for name, scale in (("tension", 15), ("compression", 15), ("shear", 5), ("bending", .3)):
        key = name+"_stiffness"
        require(close(actual[key], k*scale*(2 if key == parameter else 1)), key)
