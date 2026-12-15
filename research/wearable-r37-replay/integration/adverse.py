"""Run fault injections on the actual native drape files, without rewriting them."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import drape


def check(directory):
    raw = json.loads((directory / "visible.json").read_bytes())
    version = raw["blender"]
    controls = [
        (["frames", 0, "frame"], 0),
        (["frames", 1, "center_m", 0], .002),
        (["frames", 1, "xyz_m", 0, 0], -.159),
        (["frames", 1, "xyz_m", 8, 1], float("nan")),
        (["frames", 2, "guide", 0, 1], .1),
        (["frames", 0, "hidden"], True),
        (["frames", 0, "collision"], False),
        (["frames", 0, "collider"], False),
        (["frames", 0, "mass_setting"], 1.),
        (["frames", 0, "support_residual_m"], .01),
        (["faces", 0], [1,0,12]),
        (["slots", 0], 0),
        (["support_faces", 0], raw["support_faces"][1]),
        (["support_initial_m", 0, 0], .3),
        (["frames"], raw["frames"][:-1]),
    ]
    for keys, change in controls:
        obj = mutated = deepcopy(raw)
        for key in keys[:-1]:
            obj = obj[key]
        obj[keys[-1]] = change
        try:
            drape.measure(mutated, "visible", version)
        except ValueError:
            continue
        raise RuntimeError(f"false acceptance {keys}")
    return len(controls)


if __name__ == "__main__":
    print("Rejected drape mutations", check(Path(sys.argv[1])))

    # Both endpoints clear the sphere, yet the patch crosses it between them.
    a = [(-.1,-.1,-.2),(.1,-.1,-.2),(0,.1,-.2)]
    b = [(x,y,-z) for x,y,z in a]
    if drape.interval_bound(a,b,.1,.1) > 0:
        raise RuntimeError("missed between-frame crossing")
    if drape.interval_bound(a,a,.1,.1) < .099:
        raise RuntimeError("stationary lower bound")
