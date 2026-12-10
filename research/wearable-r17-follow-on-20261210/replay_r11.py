"""Capture and replay the indexed public R11 cylinder/sleeve fixture."""
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(relative_path, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def capture(n, output):
    import bpy
    r11 = load(
        "research/garment-r11-native-body-anchor-20261210/native_body_anchor.py", "r11"
    )
    r3, source_blob = r11.load_parent()
    cases = []
    for hidden, collision in ((False, True), (True, True), (True, False)):
        frames, topology = {}, {}
        original_sampled = r3.sampled

        def sample(obj):
            points = original_sampled(obj)
            limit = {"OriginalClothSleeve": 4 * n, "OriginalAnimatedBodyCylinder": 2 * n}
            require(len(points) == limit[obj.name], "wrong evaluated vertex count")
            evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            mesh = evaluated.to_mesh()
            try:
                signature = (
                    tuple(tuple(edge.vertices) for edge in mesh.edges),
                    tuple(tuple(poly.vertices) for poly in mesh.polygons),
                )
            finally:
                evaluated.to_mesh_clear()
            require(topology.setdefault(obj.name, signature) == signature, "topology drift")
            row = frames.setdefault(bpy.context.scene.frame_current, {})
            require(obj.name not in row, "duplicate object sample")
            row[obj.name] = points
            return points

        r3.sampled = sample
        try:
            existing = r11.test_case(r3, n, hidden, collision)
        finally:
            r3.sampled = original_sampled
        require(list(frames) == list(range(1, 73)), "missing or nonmonotone native frames")
        require(all(len(row) == 2 for row in frames.values()), "missing object sample")
        cloth_edges = topology["OriginalClothSleeve"][0]
        all_edges = {tuple(sorted(edge)) for edge in cloth_edges}
        edges = [
            tuple(sorted((ring * n + i, ring * n + (i + 1) % n)))
            for ring in range(3)
            for i in range(n)
        ]
        require(len(set(edges)) == 3 * n and set(edges) <= all_edges, "missing ring edge")
        cases.append({
            "collision": collision, "hidden": hidden,
            "r11_clearance_at_36": existing["physical_cloth_free_clearance_frame36_m"],
            "topology_sha256": hashlib.sha256(json.dumps(topology, sort_keys=True).encode()).hexdigest(),
            "topology": topology, "ring_edges": edges, "frames": frames,
        })
    output.write_text(json.dumps({
        "n": n, "fps": 24, "version": bpy.app.version_string,
        "r3_source_blob": source_blob, "cases": cases,
    }, sort_keys=True, allow_nan=False), encoding="utf-8")


def project(input_path, output):
    from collections import Counter
    from fractions import Fraction

    contact = load("research/wearable-r16-rational-equilibrium-energy-20261210/contact.py", "r16")
    data = json.loads(input_path.read_text(encoding="utf-8"))
    rows = []
    for case in data["cases"]:
        frames = case["frames"]
        required = {str(frame) for frame in range(1, 73)}
        require(set(frames) == required, "missing or unexpected frame IDs")
        points, radii = {}, {}
        for frame in range(1, 73):
            record = frames[str(frame)]
            cloth = record["OriginalClothSleeve"]
            body = record["OriginalAnimatedBodyCylinder"]
            points[frame] = [tuple(Fraction(value) for value in p[:2]) for p in cloth]
            radii[frame] = Fraction(sum(math.hypot(*p[:2]) for p in body) / len(body))

        counts, examples = Counter(), {}
        vertex_only_misses = 0
        endpoint_edge_misses = 0
        for frame in range(1, 72):
            radius, next_radius = radii[frame], radii[frame + 1]
            for a, b in case["ring_edges"]:
                start = [points[frame][a], points[frame][b]]
                end = [points[frame + 1][a], points[frame + 1][b]]
                result = contact.classify(start, end, radius, next_radius, depth=6, budget=127)
                status = result["status"]
                counts[status] += 1
                examples.setdefault(status, {"frames": [frame, frame + 1], "vertices": [a, b], **result})
                if status == "penetration" and all(
                    contact.norm2(p) >= r * r for group, r in ((start, radius), (end, next_radius)) for p in group
                ):
                    vertex_only_misses += 1
                    examples.setdefault("missed_by_endpoint_vertices", {
                        "frames": [frame, frame + 1], "vertices": [a, b], **result,
                    })
                if status == "penetration" and (
                    contact.edge2(*start) >= radius * radius
                    and contact.edge2(*end) >= next_radius * next_radius
                ):
                    endpoint_edge_misses += 1
                    examples.setdefault("missed_by_endpoint_edges", {
                        "frames": [frame, frame + 1], "vertices": [a, b], **result,
                    })
        require(sum(counts.values()) == 71 * 3 * data["n"], "wrong projected interval denominator")
        rows.append({
            "collision": case["collision"], "hidden": case["hidden"],
            "n": data["n"], "topology_sha256": case["topology_sha256"],
            "r11_clearance_at_36": case["r11_clearance_at_36"],
            "counts": dict(counts),
            "endpoint_vertices_clear_but_projected_sweep_penetrates": vertex_only_misses,
            "endpoint_edges_nonpenetrating_but_projected_sweep_penetrates": endpoint_edge_misses,
            "examples": examples,
        })
    output.write_text(json.dumps(rows, sort_keys=True, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    require(len(args) == 3 and args[0] in {"capture", "project"}, "usage: MODE INPUT OUTPUT")
    if args[0] == "capture":
        capture(int(args[1]), Path(args[2]))
    else:
        project(Path(args[1]), Path(args[2]))
