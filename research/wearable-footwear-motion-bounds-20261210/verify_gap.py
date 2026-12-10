"""Independently reproduce authored witnesses via 3D plane equations."""
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import sys


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def z_gap(p, face):
    a, b, c = face
    ux, uy, uz = (q - r for q, r in zip(b, a, strict=True))
    vx, vy, vz = (q - r for q, r in zip(c, a, strict=True))
    normal = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    need(normal[2] != 0, "projected face is degenerate")
    return sum(n * (x - y) for n, x, y in zip(normal, p, a, strict=True)) / normal[2]


def key_point(obj, vertex, i):
    weight = Q(obj["weights"][i])
    return tuple((1 - weight) * Q(a) + weight * Q(b) + Q(keys[i])
                 for a, b, keys in zip(obj["base"][vertex], obj["posed"][vertex], obj["translations"], strict=True))


def verify(model_path, poses_path, report_path):
    model_raw, poses_raw = model_path.read_bytes(), poses_path.read_bytes()
    model, poses, report = json.loads(model_raw), json.loads(poses_raw), json.loads(report_path.read_bytes())
    need(hashlib.sha256(model_raw).hexdigest() == report["model_sha256"], "stored model digest")
    need(hashlib.sha256(poses_raw).hexdigest() == report["poses_sha256"], "evaluated receipt digest")
    samples = 0
    roots = 0
    for side in ("l", "r"):
        row = report["authored_witnesses"][side]
        sk, sh = f"skin_{side}", f"shoe_{side}"
        vi, fi = row["skin_vertex"], row["shoe_face"]
        triangle = poses["objects"][sh]["faces"][fi]
        exact = [z_gap(key_point(model[sk], vi, i), [key_point(model[sh], v, i) for v in triangle])
                 for i in range(5)]
        need(list(map(Q, row["key_gap_m"])) == exact, "exact plane key gap mismatch")

        expected = {Q(i) for i, gap in enumerate(exact, 1) if gap == 0}
        for i, (a, b) in enumerate(zip(exact[:-1], exact[1:], strict=True), 1):
            segment = row["intervals"][i - 1]
            need(segment["frames"] == [i, i + 1] and Q(segment["gap_at_left_m"]) == a
                 and Q(segment["gap_at_right_limit_m"]) == b and Q(segment["gap_slope_m_per_frame"]) == b - a
                 and segment["include_right"] == (i == 4), "interval coefficient or ownership mismatch")
            if a * b < 0:
                expected.add(i + abs(a) / (abs(a) + abs(b)))
        actual = {Q(event["frame"]) for event in row["zero_events"]}
        need(actual == expected and len(actual) == len(row["zero_events"]), "exact root census mismatch")
        for event in row["zero_events"]:
            frame = Q(event["frame"])
            lo = min(4, int(frame))
            need(event["owner"] == [lo, lo + 1] and Q(event["elapsed_seconds"]) == (frame - 1) / 24,
                 "event interval owner or clock mismatch")
        roots += len(actual)

        for sample in poses["samples"]:
            tick = sample["tick"]
            pts = sample["world"]
            computed = z_gap(tuple(map(Q, pts[sk][vi])), [tuple(map(Q, pts[sh][j])) for j in triangle])
            if tick % 2:
                authored = (exact[tick // 2] + exact[tick // 2 + 1]) / 2
            else:
                authored = exact[tick // 2]
            expected_sample = next(w for w in report["independently_checked_samples"]
                                   if w["side"] == side and Q(w["frame"]) == 1 + Q(tick, 2))
            need(computed == authored == Q(expected_sample["gap_m"]), "sample replay gap mismatch")
            samples += 1
    print(json.dumps(dict(authored_intervals=8, unique_zero_events=roots, evaluated_witnesses=samples), sort_keys=True))


if __name__ == "__main__":
    verify(*(Path(arg) for arg in sys.argv[1:]))
