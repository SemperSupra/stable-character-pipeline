"""Stage pinned R24 kernels and independently inspect R26 geometry and evidence."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct
import sys


HERE = Path(__file__).resolve().parent
ROWS, COLS, POSES, TRIALS = 12, 48, 6, 13
VERTICES = (ROWS + 1) * (COLS + 1)
MARGINS = (0., .002, .010)
LAYOUTS = ("coherent", "adverse")
STRATEGIES = ("cartesian", "bvh_build", "bvh_refit")
BANDS = (-1, -1, -1, 1, 1, 1, -1, -1, -1, 1, 1, 1, 1)
AMPLITUDES = ((0, 0, 1 / 1024, 2 / 1024, 2 / 1024, 2 / 1024), (0, 0, 1, 2.5, 2.5, 2.5))


def need(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def table(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def stage():
    raw = (HERE / "swept_filter_r24.cpp").read_bytes()
    marker = b"\nint main(int argc, char** argv) {"
    need(raw.count(marker) == 1, "pinned R24 entrypoint")
    core, entry = raw.split(marker)
    need(entry.rstrip().endswith(b"}"), "R24 source contour")
    (HERE / "swept_filter_r24.inc").write_bytes(core + b"\n")


def audit_topology(path):
    faces, edges = [], []
    for row in table(path):
        kind = row["kind"]
        target = faces if kind == "f" else edges
        ids = tuple(int(row[k]) for k in ("a", "b", "c"))
        need(kind in ("f", "e") and len(target) == int(row["id"]), "indexed topology order")
        target.append(ids if kind == "f" else ids[:2])
    need(len(faces) == ROWS * COLS * 2 and len(set(faces)) == len(faces), "face census")
    adjacent = defaultdict(list)
    for face, vertices in enumerate(faces):
        need(len(set(vertices)) == 3 and all(0 <= v < VERTICES for v in vertices), "face vertex IDs")
        for a,b in zip(vertices, vertices[1:] + vertices[:1], strict=True):
            adjacent[tuple(sorted((a,b)))].append(face)
    transversal = defaultdict(set)
    for linked in adjacent.values():
        need(len(linked) in (1, 2), "edge incidence")
        if len(linked) == 2:
            a,b = linked
            transversal[a].add(b)
            transversal[b].add(a)
    pending = [0]
    seen = {0}
    while pending:
        for neighbor in transversal[pending.pop()] - seen:
            pending.append(neighbor)
            seen.add(neighbor)
    need(len(seen) == len(faces), "face graph disconnected")
    need({v for f in faces for v in f} == set(range(VERTICES)), "unattached vertex")
    need(edges == sorted(adjacent), "edge set differs from face-derived edges")
    boundary = sum(len(linked) == 1 for linked in adjacent.values())
    need(boundary == 2 * (ROWS + COLS) and VERTICES - len(edges) + len(faces) == 1,
         "disk topology invariant")
    return faces, edges, boundary


def audit_geometry(path, faces, edges):
    positions = {}
    for entry in table(path):
        layout, pose, mesh, vertex = key = tuple(int(entry[field])
                                                 for field in ("layout", "pose", "mesh", "vertex"))
        need(key not in positions and 0 <= layout < 2 and 0 <= pose < POSES
             and 0 <= mesh < 2 and 0 <= vertex < VERTICES, "position ID")
        row,col = divmod(vertex, COLS + 1)
        expected = (col / 64 + mesh / 256 + pose / 256 + AMPLITUDES[layout][pose] * BANDS[row],
                    row / 64 + pose / 512,
                    (0, 2 / 1024, 8 / 1024, 16 / 1024)[row % 4] + (pose % 2) / 1024 if mesh else 0)
        observed = tuple(float(entry[axis]) for axis in ("x", "y", "z"))
        need(observed == expected, f"endpoint geometry drift {key}")
        positions[key] = observed
    need(len(positions) == 2 * POSES * 2 * VERTICES, "endpoint census")
    lengths = {}
    for layout in range(2):
        lengths[layout] = []
        for pose in range(POSES):
            max_stretch = 0
            for mesh in range(2):
                v = [positions[layout, pose, mesh, i] for i in range(VERTICES)]
                for a,b,c in faces:
                    u,w = (tuple(q[k] - v[a][k] for k in range(2)) for q in (v[b], v[c]))
                    need(u[0] * w[1] - u[1] * w[0] == 1 / 4096, "projected face orientation or area")
                max_stretch = max(max_stretch, *(math.dist(v[a], v[b]) for a,b in edges))
            lengths[layout].append(max_stretch)
    return positions, lengths


def swept(positions, layout, window, mesh, primitives):
    def group(indices):
        points = [positions[layout, pose, mesh, v] for pose in (window, window + 1) for v in indices]
        axes = tuple(zip(*points, strict=True))
        return tuple(min(axis) for axis in axes), tuple(max(axis) for axis in axes)
    return [group(indices) for indices in primitives]


def overlaps(a, b, margin):
    return all(math.nextafter(a[1][k] + margin, math.inf) >= b[0][k]
               and math.nextafter(b[1][k] + margin, math.inf) >= a[0][k] for k in range(3))


def audit_candidates(paths, faces, edges, positions):
    sizes = ((VERTICES, len(faces)), (VERTICES, len(faces)), (len(edges), len(edges)))
    counts = {int(row["key"]): {k: int(v) for k,v in row.items()} for row in table(paths["counts.tsv"])}
    expected_groups = 2 * (POSES - 1) * 3 * len(MARGINS)
    need(len(counts) == expected_groups and set(counts) == set(range(expected_groups)), "candidate group census")
    hashes = [hashlib.sha256() for _ in counts]
    kept = Counter()
    witnesses = defaultdict(set)
    previous = (-1, -1, -1)
    for record in struct.iter_unpack("<III", paths["candidates.bin"].read_bytes()):
        key,l,r = record
        need(previous < record and key in counts, "candidate IDs must be unique and ordered")
        previous = record
        n,m = sizes[counts[key]["group"]]
        need(l < n and r < m, "candidate ID range")
        kept[key] += 1
        hashes[key].update(struct.pack("<II", l, r))
        if l in (0, n // 3, n // 2, n - 1):
            witnesses[key].add((l,r))
    vertices = [(v,) for v in range(VERTICES)]
    endpoint_groups = (((1, vertices), (0, faces)), ((0, vertices), (1, faces)), ((1, edges), (0, edges)))
    tested = 0
    for key, row in counts.items():
        layout,window,group,margin = (row[k] for k in ("layout", "window", "group", "margin"))
        need(key == ((layout * (POSES - 1) + window) * 3 + group) * 3 + margin, "layout group indexing")
        n,m = sizes[group]
        need(row["queries"] == n * m and row["hits"] == kept[key], "candidate denominator")
        for mode in ("rebuild", "refit"):
            need(row["hits"] <= row[f"{mode}_leaves"] <= n * m, "tested primitive denominator")
        if layout == 1 and window == 0:
            anchor = key - (POSES - 1) * 9
            need(hashes[key].digest() == hashes[anchor].digest(), "bootstrap candidates differ")
            fields = ("queries", "hits", "rebuild_nodes", "rebuild_leaves", "refit_nodes", "refit_leaves")
            need(all(row[field] == counts[anchor][field] for field in fields), "bootstrap work differs")
        ((lm,lp), (rm,rp)) = endpoint_groups[group]
        left = swept(positions, layout, window, lm, lp)
        right = swept(positions, layout, window, rm, rp)
        selected = { (l,r) for l in (0, n // 3, n // 2, n - 1) for r in range(m)
                     if overlaps(left[l], right[r], MARGINS[margin]) }
        need(selected == witnesses[key], "independent endpoint candidate spot check")
        tested += 4 * m
    return counts, tested


def timing_summary(path):
    windows = defaultdict(dict)
    runs = defaultdict(dict)
    for row in table(path):
        layout,mode,window,trial = row["layout"], row["strategy"], int(row["window"]), int(row["sample"])
        need(layout in LAYOUTS and mode in STRATEGIES and 0 <= window < POSES - 1 and 0 <= trial < TRIALS,
             "timing cohort")
        entries = {k.removesuffix("_ns"): int(v) for k,v in row.items() if k.endswith("_ns")}
        total, sequence = entries.pop("window"), entries.pop("sequence")
        need(all(v >= 0 for v in entries.values()) and sum(entries.values()) <= total, "timing stage sum")
        cohort = windows[layout, mode, window]
        need(trial not in cohort, "duplicate timing record")
        cohort[trial] = entries | {"total": total}
        if window == 0:
            runs[layout, mode][trial] = dict.fromkeys(entries, 0) | {"total": sequence}
        combined = runs[layout, mode][trial]
        need(combined["total"] == sequence, "inconsistent sequence timing")
        for key,value in entries.items():
            combined[key] += value
    def aggregate(records):
        need(set(records) == set(range(TRIALS)), "timing sample denominator")
        rows = list(records.values())
        return {key: statistics.median(row[key] for row in rows) for key in rows[0]} | {
            "min_total": min(row["total"] for row in rows), "max_total": max(row["total"] for row in rows)}
    return {layout: {mode: {"sequence": aggregate(runs[layout, mode])} | {
        str(window): aggregate(windows[layout, mode, window]) for window in range(POSES - 1)
    } for mode in STRATEGIES} for layout in LAYOUTS}


def audit(label):
    files = ("topology.tsv", "positions.tsv", "candidates.bin", "controls.txt", "counts.tsv", "timing.tsv")
    paths = {name: HERE / f"{label}-{name}" for name in files}
    faces, edges, boundary = audit_topology(paths["topology.tsv"])
    positions, lengths = audit_geometry(paths["positions.tsv"], faces, edges)
    counts, witness_pairs = audit_candidates(paths, faces, edges, positions)
    control = paths["controls.txt"].read_text().splitlines()
    need(len(control) == 26 and control[-1].startswith("adverse_w3_stale_bounds_misses\t")
         and int(control[-1].split("\t")[1]) > 0, "negative controls")
    work = {}
    for i,layout in enumerate(LAYOUTS):
        by_window = defaultdict(Counter)
        for row in counts.values():
            if row["layout"] == i:
                columns = {k: v for k,v in row.items() if k in ("queries", "hits") or k.endswith(("_nodes", "_leaves"))}
                by_window[str(row["window"])].update(columns)
                by_window["sequence"].update(columns)
        work[layout] = by_window
    result = {
        "topology_per_mesh": {"vertices": VERTICES, "faces": len(faces), "edges": len(edges),
                              "boundary_edges": boundary, "shared_edges": len(edges) - boundary},
        "largest_edge_m_by_pose": {layout: lengths[i] for i,layout in enumerate(LAYOUTS)},
        "candidate_groups": len(counts),
        "candidate_pairs": sum(row["queries"] for row in counts.values()),
        "retained_ids": sum(row["hits"] for row in counts.values()),
        "witness_pairs_independently_recomputed": witness_pairs,
        "stale_missed_ids_in_adverse_window_3": int(control[-1].split("\t")[1]),
        "work": work,
        "timing_ns": timing_summary(paths["timing.tsv"]),
        "sha256": {name: hashlib.sha256(path.read_bytes()).hexdigest() for name,path in paths.items()},
    }
    path = HERE / f"{label}-summary.json"
    path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(path)


if __name__ == "__main__":
    if sys.argv[1:] == ["stage"]:
        stage()
    elif len(sys.argv) == 3 and sys.argv[1] == "audit":
        audit(sys.argv[2])
    else:
        raise SystemExit("usage: verify.py stage | audit LABEL")
