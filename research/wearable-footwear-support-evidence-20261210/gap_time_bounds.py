"""Exact sign and time enclosures for stored footwear witness gaps."""

import argparse
import hashlib
import json
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path


@dataclass(frozen=True)
class Segment:
    left: Fraction
    right: Fraction
    gap_left: Fraction
    gap_right: Fraction
    close_right: bool

    def gap(self, frame):
        amount = (frame - self.left) / (self.right - self.left)
        return (1 - amount) * self.gap_left + amount * self.gap_right


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_reference(path, expected_digest):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == expected_digest, "reference digest mismatch")
    report = json.loads(data)
    witnesses = report["authored_witnesses"]
    require(set(witnesses) == {"l", "r"}, "expected both original witnesses")
    references = {}
    for side, witness in sorted(witnesses.items()):
        keys = [Fraction(gap) for gap in witness["key_gap_m"]]
        rows = witness["intervals"]
        require(len(keys) == 5 and len(rows) == 4, f"{side}: expected 5 keys and 4 intervals")
        segments = []
        for index, row in enumerate(rows):
            left, right = map(Fraction, row["frames"])
            gap_left = Fraction(row["gap_at_left_m"])
            gap_right = Fraction(row["gap_at_right_limit_m"])
            closes = index == len(rows) - 1
            require((left, right) == (index + 1, index + 2), f"{side}: invalid time coverage")
            require(row["include_right"] is closes, f"{side}: invalid endpoint ownership")
            require((gap_left, gap_right) == tuple(keys[index:index + 2]),
                    f"{side}: discontinuous or unbound gap")
            require(Fraction(row["gap_slope_m_per_frame"]) == (gap_right - gap_left) / (right - left),
                    f"{side}: inconsistent slope")
            segments.append(Segment(left, right, gap_left, gap_right, closes))
        references[side] = segments
    return references


def clipped_band(segment, uncertainty):
    delta = segment.gap_right - segment.gap_left
    if delta == 0:
        if abs(segment.gap_left) <= uncertainty:
            return segment.left, segment.right
        return None
    crossings = sorted(((-uncertainty - segment.gap_left) / delta,
                        (uncertainty - segment.gap_left) / delta))
    lower = max(Fraction(0), crossings[0])
    upper = min(Fraction(1), crossings[1])
    if lower > upper or (lower == upper == 1 and not segment.close_right):
        return None
    width = segment.right - segment.left
    return segment.left + lower * width, segment.left + upper * width


def enclosing_windows(segments, uncertainty):
    fragments = []
    windows = []
    for segment in segments:
        fragment = clipped_band(segment, uncertainty)
        if fragment is None:
            continue
        left, right = fragment
        fragments.append({
            "owner": [str(segment.left), str(segment.right)],
            "frames": [str(left), str(right)],
            "include_right": right < segment.right or segment.close_right,
        })
        if windows and windows[-1][1] == left:
            windows[-1] = (windows[-1][0], right)
        else:
            windows.append((left, right))
    return fragments, windows


def reference_gap(segments, frame):
    for segment in segments:
        if segment.left <= frame < segment.right or segment.close_right and frame == segment.right:
            return segment.gap(frame)
    raise ValueError(f"frame {frame} outside reference domain")


def label(gap, uncertainty):
    if gap > uncertainty:
        return "clear"
    if gap < -uncertainty:
        return "overlap"
    return "unresolved"


def classify(segments, uncertainty, continuous):
    fragments, windows = enclosing_windows(segments, uncertainty)
    domain_left = segments[0].left
    domain_right = segments[-1].right
    intervals = []
    for index, (left, right) in enumerate(windows):
        preceding = windows[index - 1][1] if index else domain_left
        following = windows[index + 1][0] if index + 1 < len(windows) else domain_right
        before = None
        after = None
        if preceding < left:
            before = label(reference_gap(segments, (preceding + left) / 2), uncertainty)
        if right < following:
            after = label(reference_gap(segments, (right + following) / 2), uncertainty)
        if continuous and before is not None and after is not None and before != after:
            statement = "at_least_one_zero"
        else:
            statement = "possible_zero"
        intervals.append({
            "frames": [str(left), str(right)], "closed": True,
            "before": before, "after": after, "statement": statement,
        })
    return {"fragments": fragments, "windows": intervals}


def verify_grid(segments, uncertainty, windows):
    intervals = [tuple(map(Fraction, window["frames"])) for window in windows]
    first = segments[0].left
    last = segments[-1].right
    for tick in range(int(first * 128), int(last * 128) + 1):
        frame = Fraction(tick, 128)
        index = min(int(frame) - int(first), len(segments) - 1)
        segment = segments[index]
        # Check membership against endpoints of an independent interval evaluation.
        weight_left = (segment.right - frame) / (segment.right - segment.left)
        weight_right = (frame - segment.left) / (segment.right - segment.left)
        gap = weight_left * segment.gap_left + weight_right * segment.gap_right
        require((-uncertainty <= gap <= uncertainty)
                == any(left <= frame <= right for left, right in intervals),
                f"uncertainty window mismatch at {frame}")
    return int((last - first) * 128) + 1


def fixture_controls(references):
    left = references["l"]
    right = references["r"]
    small = Fraction(1, 4096)
    expected_left = [["15/8", "9/4"], ["27/8", "29/8"]]
    expected_right = [["11/8", "13/8"], ["31/8", "33/8"]]
    for segments, expected in ((left, expected_left), (right, expected_right)):
        rows = classify(segments, small, True)["windows"]
        require([row["frames"] for row in rows] == expected, "small-band expected windows")
        require(all(row["statement"] == "at_least_one_zero" for row in rows),
                "small-band crossing witness")
    for segments, expected in ((left, ["2", "7/2"]), (right, ["3/2", "4"])):
        fragments = classify(segments, Fraction(0), True)["fragments"]
        require([fragment["frames"][0] for fragment in fragments] == expected,
                "exact knot represented by multiple owners")
    wide = Fraction(1, 512)
    require(classify(left, wide, True)["windows"] == [{
        "frames": ["1", "9/2"], "closed": True, "before": None,
        "after": "clear", "statement": "possible_zero",
    }], "left boundary-censored merged window")
    require(classify(right, wide, True)["windows"] == [{
        "frames": ["1", "5"], "closed": True, "before": None,
        "after": None, "statement": "possible_zero",
    }], "right whole-domain merged window")
    no_continuity = classify(right, small, False)["windows"]
    require(all(row["statement"] == "possible_zero" for row in no_continuity),
            "root promoted without a continuity premise")

    # Interpolate this bounded error linearly between knots. It yields three
    # zero roots around one nominal crossing without violating the envelope.
    error_knots = [("11/8", "0"), ("23/16", "1/4096"),
                   ("25/16", "-1/4096"), ("13/8", "0")]
    error_points = [(Fraction(t), Fraction(e)) for t, e in error_knots]
    require(all(abs(error) <= small for _, error in error_points),
            "piecewise-linear perturbation exceeds its pointwise bound")
    perturbed = [(t, reference_gap(right, t) + error) for t, error in error_points]
    roots = []
    for (a, ga), (b, gb) in zip(perturbed, perturbed[1:]):
        if ga * gb < 0:
            roots.append(a - ga * (b - a) / (gb - ga))
    require(roots == [Fraction(17, 12), Fraction(3, 2), Fraction(19, 12)],
            "piecewise-linear perturbation must expose three distinct roots")
    return {
        "three_root_counterexample": {
            "side": "r", "reference_root": "3/2", "error_knots": error_knots,
            "bounded_continuous_roots": list(map(str, roots)),
        },
        "no_continuity": no_continuity,
        "wide_left": classify(left, wide, True)["windows"],
        "wide_right": classify(right, wide, True)["windows"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--reference-sha256", required=True)
    parser.add_argument("--point-error-m", type=Fraction, required=True)
    parser.add_argument("--plane-error-m", type=Fraction, required=True)
    parser.add_argument("--continuous-gap", action="store_true")
    parser.add_argument("--qualify-unique", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    require(min(args.point_error_m, args.plane_error_m) >= 0, "negative error allowance")
    references = read_reference(args.reference, args.reference_sha256)
    uncertainty = args.point_error_m + args.plane_error_m
    results = {}
    for side, segments in references.items():
        result = classify(segments, uncertainty, args.continuous_gap)
        result["independent_grid_checks"] = verify_grid(segments, uncertainty, result["windows"])
        results[side] = result
    controls = fixture_controls(references)
    output = {
        "source": "public authored fixed-source-frame plantar witness receipt",
        "reference_sha256": args.reference_sha256,
        "point_error_m": str(args.point_error_m),
        "plane_error_m": str(args.plane_error_m),
        "combined_error_m": str(uncertainty),
        "continuity_assumed": args.continuous_gap,
        "witnesses": results, "controls": controls,
        "native_contact": "UNKNOWN",
    }
    args.out.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.qualify_unique:
        raise SystemExit("rejected uniqueness: a bounded continuous gap can have three roots")


if __name__ == "__main__":
    main()
