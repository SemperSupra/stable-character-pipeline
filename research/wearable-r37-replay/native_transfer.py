"""Capture R21 native observations for one R37 transfer case in a fresh process."""
import json
from pathlib import Path
import sys

root, identity, output = sys.argv[sys.argv.index("--") + 1:]
sys.path[:0] = [str(Path(__file__).resolve().parent),
                str(Path(root)/"wearable-r21-matched-mass-20261210"),
                str(Path(root)/"native-blender-sew-plane-20261209")]
import cohort
import matched
import coupon

case, = [c for c in cohort.plan() if c["id"] == identity]
nx, nz, layout, spacing = case["grid"]
matched.K = case["k"]
matched.preflight()
r = matched.run(coupon, nx, nz, layout, spacing, 7/(nx*nz), case["load"])
# Store actual native settings after simulation, independent of the requested values.
scene = coupon.bpy.context.scene
panel, = scene.objects
modifier, = panel.modifiers
p = modifier.settings
settings = {key: getattr(p, key) for key in ("tension_stiffness", "compression_stiffness",
            "shear_stiffness", "bending_stiffness", "quality", "air_damping", "mass")}
with open(output, "x") as stream:
    json.dump(dict(case=case, blender=list(coupon.bpy.app.version), settings=settings,
                   gravity=tuple(scene.gravity), fps=scene.render.fps/scene.render.fps_base,
                   end_frame=scene.frame_current, observation=r),
              stream, sort_keys=True, allow_nan=False)
