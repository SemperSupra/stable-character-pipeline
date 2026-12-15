"""Frozen R37 matched native contrasts. Frame 1 corresponds to time zero."""

from itertools import product


def _design():
    # Match the R36 panel and clock first. Keep each challenger one factor away.
    shear = {
        "tri": {},
        "quad": {"topology": "quad"},
        "tri_x": {"spacing": "x"},
        "quad_x": {"topology": "quad", "spacing": "x"},
        "tri_z": {"spacing": "z"},
        "quad_z": {"topology": "quad", "spacing": "z"},
        "single": {"topology": "single"},
        "mirror": {"topology": "mirror"},
        "tri_ramp": {"history": "ramp"},
        "quad_ramp": {"topology": "quad", "history": "ramp"},
        "quad_repeat": {"topology": "quad"},
    }
    bend = {
        "bend": {},
        "bend_quality": {"quality": 20},
        "bend_fps": {"fps": 48},
        "bend_damping": {"damping": 2.5},
    }
    defaults = dict(topology="alternating", spacing="uniform", history="step",
                    quality=10, fps=24, damping=5.0)
    for mode, groups, params, last in (
        ("shear", shear, ("baseline", "shear_stiffness", "tension_stiffness"), 90),
        ("bend", bend, ("baseline", "bending_stiffness"), 240),
    ):
        for group, changes in groups.items():
            settings = defaults | changes
            frames = 1 + (last - 1) * (settings["fps"] // 24)
            for parameter, load in product(params, (0, 4)):
                yield dict(id=f"{group}__{parameter}__{load}", mode=mode,
                           group=group, parameter=parameter, load=load,
                           frames=frames, **settings)


_PLAN = {case["id"]: case for case in _design()}


def cases(lane):
    """Return fresh dictionaries in stable order, including all zero-load controls."""
    if lane not in ("bend", "shear"):
        raise ValueError("unknown lane")
    return [c.copy() for c in _PLAN.values() if c["mode"] == lane]


def _check(case):
    if type(case) is not dict or type(case.get("id")) is not str:
        raise ValueError("missing case identity")
    expected = _PLAN.get(case["id"])
    if expected != case or any(type(case[k]) is not type(v) for k, v in expected.items()):
        raise ValueError("case differs from frozen design")


def fixture(case):
    """R21 7×9 source arithmetic and winding with R36 quad replacement."""
    _check(case)
    layout, spacing = case["topology"], case["spacing"]
    vertices = [
        (-.12 / 2 + .12 * i / 6 + (.12 / 6 / 4 if spacing == "x" and i % 2 else 0),
         0., .06 + .24 * j / 8 + (.24 / 8 / 4 if spacing == "z" and j % 2 else 0))
        for j in range(9) for i in range(7)
    ]
    faces = []
    for j in range(8):
        for i in range(6):
            a = j * 7 + i
            b, d, e = a + 1, a + 8, a + 7
            if layout == "quad":
                faces.append((a, b, d, e))
            elif layout == "mirror" or (layout == "alternating" and (i + j) % 2):
                faces.extend(((a, b, e), (b, d, e)))
            else:
                faces.extend(((a, b, d), (a, d, e)))
    return vertices, faces, list(range(56, 63))


def gravity(case, frame):
    """Applied acceleration in m/s². Ramp only the horizontal component over 1 s."""
    _check(case)
    if type(frame) is not int or not 1 <= frame <= case["frames"]:
        raise ValueError("invalid frame")
    load = float(case["load"])
    if case["history"] == "ramp":
        load *= min(1., (frame - 1) / case["fps"])
    return (load, 0., -4.) if case["mode"] == "shear" else (0., load, -4.)
