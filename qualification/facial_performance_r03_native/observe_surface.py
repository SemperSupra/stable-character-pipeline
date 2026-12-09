"""Cold evaluated mesh surface witness for the fictional R03 Blender scene.

Unsigned sampled point-to-triangle distance is NOT signed clearance, a contact
seal, a tissue model, or a physical/activity acceptance decision.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def require(condition, code):
    if not condition:
        raise ValueError(code)


def finite(v):
    return all(math.isfinite(x) for x in v)


def tree(vertices, triangles):
    require(bool(vertices) and bool(triangles), "EMPTY_SURFACE")
    require(all(finite(v) for v in vertices), "NONFINITE_SURFACE")
    require(all(len(t) == 3 and len(set(t)) == 3
                and all(0 <= i < len(vertices) for i in t)
                for t in triangles), "BAD_TRIANGLES")
    return BVHTree.FromPolygons(vertices, triangles, all_triangles=True)


def nearest(surface, point):
    require(finite(point), "NONFINITE_POINT")
    hit, _, _, distance = surface.find_nearest(point)
    require(hit is not None and distance is not None and math.isfinite(distance)
            and distance >= 0, "NO_FINITE_NEAREST")
    return float(distance)


def controls():
    vs = [Vector((-1, -1, 0)), Vector((1, -1, 0)), Vector((0, 2, 0))]
    p = Vector((0, 0, .1))
    t = [(0, 1, 2)]
    d = nearest(tree(vs, t), p)
    old = min((v-p).length for v in vs)
    require(abs(d-.1) < 1e-6 and old > 1, "FACE_INTERIOR_ORACLE")
    moved = [v + Vector((0, 0, -1)) for v in vs]
    require(abs(nearest(tree(moved, t), p)-1.1) < 1e-6,
            "TRANSLATED_SURFACE_ORACLE")
    for vertices, faces, code in ((vs, [], "EMPTY_SURFACE"),
                                  (vs, [(0, 1, 3)], "BAD_TRIANGLES")):
        try:
            tree(vertices, faces)
        except ValueError as exc:
            require(str(exc) == code, "WRONG_CONTROL_ERROR")
        else:
            raise ValueError("MALFORMED_SURFACE_ACCEPTED")
    print("R03_SURFACE_CONTROLS_PASS 4")


def evaluated(obj, dep):
    ev = obj.evaluated_get(dep)
    mesh = ev.to_mesh()
    try:
        require(mesh is not None, "MISSING_EVALUATED_MESH")
        mesh.calc_loop_triangles()
        local = [v.co.copy() for v in mesh.vertices]
        world = [ev.matrix_world @ v for v in local]
        triangles = [tuple(t.vertices) for t in mesh.loop_triangles]
        require(bool(local), "EMPTY_EVALUATED_MESH")
        return local, world, triangles
    finally:
        ev.to_mesh_clear()


def observe(blend, fixture):
    fixture_bytes = fixture.read_bytes()
    source = json.loads(fixture_bytes)
    require(source.get("rights") == "ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
            and source.get("schema") == "scp.face_activity_evidence.v0"
            and source.get("audio_hz") == 48000
            and source.get("duration_samples") == 96000, "SOURCE_BOUNDARY")
    require(source.get("source_sha256") == hashlib.sha256(
        b"fictional-straw-sip-annotated-event-script-v1\n").hexdigest(),
        "SOURCE_DESCRIPTOR")
    blend_digest = hashlib.sha256(blend.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=False)
    s = bpy.context.scene
    require(s.render.fps == 24 and s.render.fps_base == 1
            and s.frame_start == 1 and s.frame_end == 48, "SCENE_CLOCK")
    straw = bpy.data.objects["R03_Straw"]
    lips = {name: bpy.data.objects[obj] for name, obj in (
        ("upper", "R03_UpperLip"), ("lower", "R03_LowerLip"))}
    rows = []
    for frame in range(1, 49):
        s.frame_set(frame)
        dep = bpy.context.evaluated_depsgraph_get()
        local, world, triangles = evaluated(straw, dep)
        # Native cylinder's positive local Z cap is the authored mouth-facing end.
        # Use evaluated vertices, not the producer's hard-coded world tip.
        z = max(v.z for v in local)
        cap = [w for v, w in zip(local, world) if abs(v.z-z) <= 1e-6]
        require(len(cap) == 12, "UNEXPECTED_STRAW_CAP_TOPOLOGY")
        center = sum(cap, Vector((0, 0, 0))) / len(cap)
        st = tree(world, triangles)
        row = {"sample": (frame-1)*2000, "cap_vertex_count": len(cap),
               "lip_observations": {}, "contact": "UNKNOWN"}
        for name, obj in lips.items():
            _, lv, lt = evaluated(obj, dep)
            surface = tree(lv, lt)
            center_d = nearest(surface, center)
            vertex_d = min((v-center).length for v in lv)
            distances = [nearest(surface, point) for point in cap]
            require(math.isfinite(vertex_d) and center_d <= vertex_d+1e-6,
                    "SURFACE_EXCEEDS_VERTEX_UPPER_BOUND")
            row["lip_observations"][name] = {
                "center_surface_distance_m": center_d,
                "center_vertex_upper_bound_m": vertex_d,
                "sampled_cap_min_distance_m": min(distances + [center_d]),
                "sampled_cap_max_distance_m": max(distances + [center_d]),
                "triangle_overlap_candidate_count": len(st.overlap(surface)),
            }
        rows.append(row)
    require(len(rows) == 48, "FRAME_COVERAGE")
    return {"schema": "scp.r03.evaluated_surface_observation.v0",
            "source_fixture_sha256": hashlib.sha256(fixture_bytes).hexdigest(),
            "blend_sha256": blend_digest,
            "clock_hz": 48000, "observations": rows,
            "distance_semantics": "UNSIGNED_SAMPLED_POINT_TO_TRIANGLE_ONLY",
            "overlap_semantics": "BVH_TRIANGLE_PAIR_CANDIDATES_NOT_SIGNED_DEPTH",
            "physical_contact": "UNKNOWN", "anatomical_validity": "UNVERIFIED",
            "physical_or_activity_acceptance": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blend", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    controls()
    result = observe(args.blend, args.fixture)
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print("R03_EVALUATED_SURFACE_OBSERVATION", len(result["observations"]),
          "CONTACT_UNKNOWN")


if __name__ == "__main__":
    main()
