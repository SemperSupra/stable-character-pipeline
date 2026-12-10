"""Run Tight Inclusion on independent analytic, official and native-derived queries."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
import csv
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
UPSTREAM = "ad973f2f7c8c1eedede754cd8b57e474fbed6d20"
R19_SHA256 = "887df00d010a6f387c12334140d946453b78e238e2586a99e1a72dac94b4f6c4"
BENCH_COMMIT = "a744562c7a842e9eee033fcea290e75a4a8e7b4e"
BENCHMARK = {
    "ee0": "673377d95106eb1468f06141be950a9303bfef10630060630ba1af7dbb3cdad5",
    "ee1": "4fb97d793fa5576fde7c9a4acfe3a222981fb902ac9d310ee822275db8009356",
    "vf0": "dda67c52f09880020814b62b9d3ddfbb9d2b1a9c22431563b61dfb96001c1c0a",
    "vf1": "275c3813fff6bb26cb115522345926a7f707548e0f5a3041d64699f3c2e15010",
}
INTERVALS = ((0, 1), (128, 129), (140, 141), (283, 284))
MARGINS = (0., .002, .010)
SOLVER_TOLERANCE = 1e-6
ITERATION_LIMIT = 50000


@dataclass(frozen=True)
class Case:
    label: str
    kind: str
    points: tuple
    margin: float = 0.
    tolerance: float = SOLVER_TOLERANCE
    limit: int = ITERATION_LIMIT
    truth: bool | None = None
    time: float | None = None
    restrictive_clear: bool = True
    inexact_rational_input: bool = False
    rational_aabb: bool | None = None

    def request(self):
        scalars = " ".join(repr(float(value)) for point in self.points for value in point)
        return f"{self.label} {self.kind} {self.margin!r} {self.tolerance!r} {self.limit} {scalars}"


def require(condition, why):
    if not condition:
        raise RuntimeError(why)


def analytic():
    triangle = ((0., 0., 0.), (1., 0., 0.), (0., 1., 0.))
    collapsed_face = ((0., 0., 0.), (1., 0., 0.), (1., 0., 0.))
    point_face = ((0., 0., 0.),) * 3

    def vf(label, p, q, truth, time=None, face=triangle, end_face=None, **options):
        return Case("analytic:" + label, "vf", (p, *face, q, *(end_face or face)),
                    truth=truth, time=time, **options)

    a = ((-.5, 0., 0.), (.5, 0., 0.))

    def vertical(x, z):
        return ((x, -.5, z), (x, .5, z))

    def ee(label, b, d, truth, time=None, first=a, end_first=None, **options):
        return Case("analytic:" + label, "ee", (*first, *b, *(end_first or first), *d),
                    truth=truth, time=time, **options)

    gap = 2 ** -25
    p = (.25, .25, 1.)
    q = (.25, .25, -1.)
    yield vf("transverse_vf", p, q, True, .5)
    yield vf("coplanar_vf", (-.25, .25, 0.), (.25, .25, 0.), True, .5)
    yield vf("edge_end_touch_vf", (.5, .5, 1.), (.5, .5, 0.), True, 1.)
    yield vf("initial_touch_vf", (.25, .25, 0.), p, True, 0.)
    yield vf("degenerate_segment_vf", (.25, 0., 1.), (.25, 0., -1.), True, .5, face=collapsed_face)
    yield vf("degenerate_point_vf", (0., 0., 1.), (0., 0., -1.), True, .5, face=point_face)
    yield vf("clear_barycentric_vf", (.75, .75, 1.), (.75, .75, -1.), False)
    yield vf("clear_degenerate_point_vf", p, q, False, face=point_face)
    yield vf("near_barycentric_clear_vf", (.5, .5 + gap, 1.), (.5, .5 + gap, -1.),
             False, restrictive_clear=False)
    yield vf("near_barycentric_inside_vf", (.5, .5 - gap, 1.), (.5, .5 - gap, -1.), True, .5)
    translated = tuple((x, y, z + 1.) for x, y, z in triangle)
    yield vf("synchronized_clear_vf", (.25, .25, .25), (.25, .25, 1.25), False, end_face=translated)
    close = (.25, .25, .004)
    yield vf("margin_clear_vf", close, close, False, margin=.003)
    yield vf("margin_hit_vf", close, close, True, 0., margin=.005)
    yield vf("iteration_cap_vf", p, q, True, .5, limit=1)

    base_up, base_down = vertical(0., 1.), vertical(0., -1.)
    yield ee("transverse_ee", base_up, base_down, True, .5)
    yield ee("coplanar_ee", vertical(1., 0.), vertical(0., 0.), True, .5)
    yield ee("end_touch_ee", base_up, vertical(.5, 0.), True, 1.)
    yield ee("initial_touch_ee", vertical(0., 0.), base_up, True, 0.)
    yield ee("degenerate_moving_point_ee", ((0., 0., 1.),) * 2, ((0., 0., -1.),) * 2, True, .5)
    far_point = ((0., .25, 0.),) * 2
    yield ee("degenerate_clear_point_ee", far_point, far_point, False)
    skew = ((0., -.5, .75), (0., .5, -.25))
    yield ee("skew_clear_ee", skew, skew, False)
    above = vertical(0., gap)
    yield ee("near_parallel_clear_ee", above, above, False, restrictive_clear=False)
    yield ee("near_outside_extent_ee", vertical(.5 + gap, 1.), vertical(.5 + gap, -1.),
             False, restrictive_clear=False)
    yield ee("near_inside_extent_ee", vertical(.5 - gap, 1.), vertical(.5 - gap, -1.), True, .5)
    close_edges = vertical(0., .004)
    yield ee("margin_clear_ee", close_edges, close_edges, False, margin=.003)
    yield ee("margin_hit_ee", close_edges, close_edges, True, 0., margin=.005)


def exact_swept_candidate(points, kind):
    split = 1 if kind == "vf" else 2
    first = points[:split] + points[4:4 + split]
    second = points[split:4] + points[4 + split:]
    return all(
        max(a) >= min(b) and max(b) >= min(a)
        for a, b in zip(zip(*first), zip(*second), strict=True)
    )


def benchmark_cases():
    for name, digest in BENCHMARK.items():
        path = HERE / "benchmark" / (name + ".csv")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"benchmark source hash {name}")
        with path.open(newline="") as stream:
            rows = list(csv.reader(stream))
        require(len(rows) % 8 == 0, f"malformed benchmark {path}")
        for i in range(0, len(rows), 8):
            group = rows[i:i + 8]
            labels = {row[6] for row in group}
            require(len(labels) == 1 and labels <= {"0", "1"}, f"mixed labels {path} line {i}")
            points = tuple(tuple(Fraction(int(row[axis]), int(row[axis + 1])) for axis in (0, 2, 4))
                           for row in group)
            kind = name[:2]
            yield Case(
                f"benchmark:{name}:{i // 8}", kind, points, truth=labels == {"1"},
                inexact_rational_input=any(Fraction.from_float(float(v)) != v for p in points for v in p),
                rational_aabb=exact_swept_candidate(points, kind),
            )


def topology(rings):
    """Match the original 16-point cylinder indexing and explicitly split each quad 0→2."""
    triangles = []
    for ring in range(rings - 1):
        for i in range(16):
            j = (i + 1) % 16
            a, b, c, d = (ring * 16 + i, ring * 16 + j, (ring + 1) * 16 + j, (ring + 1) * 16 + i)
            triangles.extend(((a, b, c), (a, c, d)))
    edges = sorted({tuple(sorted((a, b))) for triangle in triangles
                    for a, b in zip(triangle, triangle[1:] + triangle[:1])})
    return triangles, edges


def native_cases(raw_path):
    raw = raw_path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == R19_SHA256, "R19 raw native position source hash")
    positions = json.loads(raw)["positions"]["four_x"]
    body, sleeve = (positions[name] for name in ("OriginalAnimatedBodyCylinder", "OriginalClothSleeve"))
    body_triangles, body_edges = topology(2)
    sleeve_triangles, sleeve_edges = topology(4)
    for begin, end in INTERVALS:
        b0, b1 = body[str(begin)], body[str(end)]
        s0, s1 = sleeve[str(begin)], sleeve[str(end)]
        require(len(b0) == len(b1) == 32 and len(s0) == len(s1) == 64, "native vertex census")
        for margin_index, margin in enumerate(MARGINS):
            prefix = f"native:{begin}-{end}:{margin_index}"
            for group, point_keys, faces, v0, v1, f0, f1 in (
                ("sleeve_v-body_f", range(64), body_triangles, s0, s1, b0, b1),
                ("body_v-sleeve_f", range(32), sleeve_triangles, b0, b1, s0, s1),
            ):
                for vertex in point_keys:
                    for face, (i, j, k) in enumerate(faces):
                        yield Case(f"{prefix}:{group}:{vertex}:{face}", "vf",
                                   (v0[vertex], f0[i], f0[j], f0[k], v1[vertex], f1[i], f1[j], f1[k]), margin)
            for a, (i, j) in enumerate(sleeve_edges):
                for b, (k, l) in enumerate(body_edges):
                    yield Case(f"{prefix}:ee:{a}:{b}", "ee", (s0[i], s0[j], b0[k], b0[l],
                                                               s1[i], s1[j], b1[k], b1[l]), margin)


def all_cases(raw):
    yield from analytic()
    yield from benchmark_cases()
    yield from native_cases(raw)


def audit(results, raw):
    counts = defaultdict(Counter)
    examples = []
    failures = []
    controls = []
    with results.open(newline="") as stream:
        for case, row in zip(all_cases(raw), csv.reader(stream, delimiter=chr(9)), strict=True):
            ident, kind, candidate, padded, result, toi, achieved, error = row
            require(ident == case.label and kind == case.kind, f"result pairing {ident} {case.label}")
            require(all(value in ("0", "1") for value in (candidate, padded, result)),
                    f"invalid result flag {ident}")
            candidate, padded, result = [value == "1" for value in (candidate, padded, result)]
            require(result or toi == "inf", f"invalid clear TOI sentinel {ident}")
            toi, achieved, error = map(float, (toi, achieved, error))
            require(not result or 0 <= toi <= 1, f"invalid possible result time {ident}")
            require(math.isfinite(achieved) and achieved > 0, f"invalid achieved tolerance {ident}")
            require(math.isfinite(error) and error >= 0, f"invalid numerical error {ident}")
            require(candidate <= padded, f"numerical padding must only expand candidates {ident}")
            pieces = ident.split(":")
            if pieces[0] == "native":
                group_keys = ("native_all", ":".join(pieces[:3]), ":".join(pieces[:4]))
            else:
                group_keys = (pieces[0], pieces[0] + ":" + kind)
            for key in group_keys:
                stats = counts[key]
                stats["queries"] += 1
                stats["candidate"] += candidate
                stats["padded_candidate"] += padded
                stats["possible"] += result
                stats["not_candidate_possible"] += result and not candidate
                stats["not_padded_possible"] += result and not padded
                stats["precision_above_target"] += achieved > case.tolerance
                if case.truth is not None:
                    stats["true_label"] += case.truth
                    stats["false_label"] += not case.truth
                    stats["possible_against_false_label"] += result and not case.truth
                    stats["clear_against_true_label"] += case.truth and not result
                    stats["positive_label_pruned"] += case.truth and not candidate
                if case.rational_aabb is not None:
                    stats["inexact_rational_input"] += case.inexact_rational_input
                    stats["exact_rational_positive_label_pruned"] += case.truth and not case.rational_aabb
            event = dict(id=ident, truth=case.truth, possible=result, aabb=candidate, aabb_padded=padded,
                         toi=toi if math.isfinite(toi) else None, input_toi=case.time,
                         achieved=achieved, numerical_error_max=error)
            if case.truth and (not result or not candidate):
                failures.append(event)
            if pieces[0] == "analytic":
                controls.append(event)
                if (case.truth is False and case.restrictive_clear and result
                        or result and case.time is not None and toi > case.time + 1e-12):
                    failures.append(event)
            if result and (not candidate or case.truth is False) and len(examples) < 20:
                examples.append(event)
    return dict(counts=counts, controls=controls, failures=failures, conservative_possible_examples=examples)


def main():
    raw = Path(sys.argv[1]).resolve()
    label = sys.argv[2] if len(sys.argv) > 2 else "receipt"
    requests = HERE / (label + "-queries.txt")
    results = HERE / (label + "-results.tsv")
    report = HERE / (label + "-summary.json")
    with requests.open("w") as stream:
        for case in all_cases(raw):
            print(case.request(), file=stream)
    with requests.open("rb") as stream, results.open("wb") as output:
        subprocess.run([str(HERE / "probe")], stdin=stream, stdout=output, check=True)
    evidence = audit(results, raw)
    evidence.update(
        tight_inclusion_commit=UPSTREAM, benchmark_commit=BENCH_COMMIT,
        native_source_sha256=R19_SHA256, native_intervals_quarter_ticks=INTERVALS,
        native_margins_m=MARGINS, native_continuous_status="UNKNOWN",
        queries_sha256=hashlib.file_digest(requests.open("rb"), "sha256").hexdigest(),
        results_sha256=hashlib.file_digest(results.open("rb"), "sha256").hexdigest(),
        model=dict(tolerance=SOLVER_TOLERANCE, iteration_limit=ITERATION_LIMIT, t_max=1,
                   method="BREADTH_FIRST_SEARCH", conditional_broadphase="world AABB of affine endpoints"),
    )
    report.write_text(json.dumps(evidence, sort_keys=True, indent=2, allow_nan=False) + chr(10))
    print(report)
    require(not evidence["failures"], f"qualification failures: {len(evidence['failures'])}")


if __name__ == "__main__":
    main()
