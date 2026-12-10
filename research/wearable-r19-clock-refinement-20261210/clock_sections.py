"""Compare exact polygon contact classifications at aligned high-clock sleeve samples."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from collections import Counter


def main(raw_path, comparator_path):
    spec = importlib.util.spec_from_file_location("r18_polygon", comparator_path)
    polygon = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(polygon)
    polygon.controls()
    raw = raw_path.read_bytes()
    receipt = json.loads(raw)
    polygon.require(receipt["quarter_tick_mapping"] == "original_frame = 1 + quarter_tick / 4",
                    "unexpected model clock")
    tracks = receipt["positions"]
    body_name = "OriginalAnimatedBodyCylinder"
    cloth_name = "OriginalClothSleeve"
    ref = tracks["four_x"][body_name]
    n = 16
    edges = [(ring * n + i, ring * n + (i + 1) % n) for ring in range(3) for i in range(n)]
    expected = {"base": 4, "two_x": 2, "four_x": 1, "frozen_playback": 1,
                "base_affine": 1, "fps_only_negative": 1}
    counts = {}
    classifications = {}
    examples = {}
    for name, points in expected.items():
        cloth_track = tracks[name][cloth_name]
        polygon.require(set(cloth_track) == {str(tick) for tick in range(0, 285, points)},
                        f"missing model ticks in {name}")
        states = {}
        for tick, cloth in cloth_track.items():
            body = ref[tick]
            polygon.require(len(body) == 2 * n and len(cloth) == 4 * n, "vertex census mismatch")
            lower, upper = body[0][2], body[n][2]
            polygon.require(lower < upper and all(a[:2] == b[:2] and
                            a[2] == lower and b[2] == upper for a, b in zip(body[:n], body[n:])),
                            "body is not the expected prism")
            polygon.require(all(lower < p[2] < upper for p in cloth),
                            f"sample outside cylinder height at {name}/{tick}")
            xy, _, _ = polygon.exact_xy(body[:n] + cloth, 0.0)
            sides = polygon.sides(xy[:n])
            for i, j in edges:
                state = polygon.polygon_state(xy[n + i], xy[n + j], sides)
                states[int(tick), i, j] = state
                if state != "clear":
                    examples.setdefault((name, state), [int(tick), i, j])
        classifications[name] = states
        counts[name] = dict(Counter(states.values()))
    native = classifications["four_x"]
    vs_native = {
        name: dict(sorted(Counter(f"{sample}/{native[key]}" for key, sample in states.items()).items()))
        for name, states in classifications.items() if name != "four_x"
    }
    print(json.dumps(dict(clock_positions_sha256=hashlib.sha256(raw).hexdigest(),
                          polygon_script_sha256=hashlib.sha256(comparator_path.read_bytes()).hexdigest(),
                          counts=counts, sample_then_four_x_at_shared_ticks=vs_native,
                          nonclear_examples={f"{k[0]}/{k[1]}": v for k, v in examples.items()}),
                     sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: clock_sections.py POSITIONS_JSON R18_POLYGON_SOURCE")
    main(Path(sys.argv[1]), Path(sys.argv[2]))
