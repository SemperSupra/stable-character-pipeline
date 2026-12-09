"""Independent artifact admission and phase diagnostics; no Blender or contact claim."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path


def require(ok, code):
    if not ok:
        raise ValueError(code)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_KEY")
        result[key] = value
    return result


def read(raw):
    return json.loads(raw, object_pairs_hook=unique)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def valid_distance(x):
    return type(x) in (float, int) and math.isfinite(x) and x >= 0


def assess(packet, fixture_bytes, blend_bytes):
    source = read(fixture_bytes)
    require(source.get("schema") == "scp.face_activity_evidence.v0"
            and source.get("rights") == "ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
            and source.get("audio_hz") == 48000
            and source.get("duration_samples") == 96000, "SOURCE_BOUNDARY")
    require(source.get("source_sha256") == digest(
        b"fictional-straw-sip-annotated-event-script-v1\n"), "SOURCE_DESCRIPTOR")
    require(packet.get("schema") == "scp.r03.evaluated_surface_observation.v0"
            and packet.get("clock_hz") == 48000, "SCHEMA_CLOCK")
    require(packet.get("source_fixture_sha256") == digest(fixture_bytes)
            and packet.get("blend_sha256") == digest(blend_bytes), "ARTIFACT_BINDING")
    require(packet.get("distance_semantics") == "UNSIGNED_SAMPLED_POINT_TO_TRIANGLE_ONLY"
            and packet.get("overlap_semantics") == "BVH_TRIANGLE_PAIR_CANDIDATES_NOT_SIGNED_DEPTH"
            and packet.get("physical_contact") == "UNKNOWN"
            and packet.get("anatomical_validity") == "UNVERIFIED"
            and packet.get("physical_or_activity_acceptance") is False, "EPISTEMIC_BOUNDARY")
    rows = packet.get("observations")
    require(isinstance(rows, list) and len(rows) == 48, "FRAME_COUNT")
    for i, row in enumerate(rows):
        require(type(row.get("sample")) is int and row["sample"] == i * 2000
                and row.get("cap_vertex_count") == 12, "FRAME_CLOCK_TOPOLOGY")
        require(row.get("contact") == "UNKNOWN", "ROW_CONTACT_BOUNDARY")
        lips = row.get("lip_observations")
        require(isinstance(lips, dict) and set(lips) == {"upper", "lower"}, "LIP_COVERAGE")
        for value in lips.values():
            fields = ("center_surface_distance_m", "center_vertex_upper_bound_m",
                      "sampled_cap_min_distance_m", "sampled_cap_max_distance_m")
            require(all(valid_distance(value.get(k)) for k in fields), "DISTANCE_NUMERIC")
            c, v, lo, hi = (value[k] for k in fields)
            require(lo <= c <= hi and c <= v + 1e-6, "DISTANCE_ORDER")
            n = value.get("triangle_overlap_candidate_count")
            require(type(n) is int and n >= 0, "OVERLAP_COUNT")
    anchors = {}
    for obs in source["observations"]:
        if obs["origin"] == "source_annotated" and obs["modality"] == "video":
            require(obs["id"] not in anchors, "DUPLICATE_ANCHOR")
            anchors[obs["id"]] = obs["sample"]
    start, end = anchors["video_lip_start"], anchors["video_lip_end"]
    require(type(start) is int and type(end) is int and 0 <= start < end < 96000
            and start % 2000 == 0 and end % 2000 == 0, "LIP_PHASE_CLOCK")
    phase_rows = [r for r in rows if start <= r["sample"] < end]
    summary = {}
    for name in ("upper", "lower"):
        v = [r["lip_observations"][name] for r in phase_rows]
        m = [x["sampled_cap_min_distance_m"] for x in v]
        summary[name] = {
            "min_sampled_cap_distance_m": min(m),
            "max_sampled_cap_distance_m": max(m),
            "frames_with_overlap_candidates": sum(x["triangle_overlap_candidate_count"] > 0 for x in v),
        }
    return {"schema": "scp.r03.surface_readback.v0",
            "source_fixture_sha256": digest(fixture_bytes), "blend_sha256": digest(blend_bytes),
            "frame_count": len(rows), "lip_phase_start_sample": start,
            "lip_phase_end_exclusive_sample": end, "lip_phase_frames": len(phase_rows),
            "lip_phase_sampled_metrics": summary,
            "diagnostic": "COMPARE_BOTH_LIPS_BEFORE_ANY_REPAIR",
            "physical_contact": "UNKNOWN", "physical_or_activity_acceptance": False}


def controls(packet, fixture, blend):
    def edit(path, value):
        p = copy.deepcopy(packet)
        obj = p
        for key in path[:-1]:
            obj = obj[key]
        obj[path[-1]] = value
        return p
    upper = ["observations", 0, "lip_observations", "upper"]
    cases = [
        (edit(["blend_sha256"], "0"*64), "ARTIFACT_BINDING"),
        (edit(["source_fixture_sha256"], "0"*64), "ARTIFACT_BINDING"),
        (edit(["observations"], packet["observations"][:-1]), "FRAME_COUNT"),
        (edit(["observations", 1, "sample"], 2001), "FRAME_CLOCK_TOPOLOGY"),
        (edit(["observations", 0, "lip_observations"], {}), "LIP_COVERAGE"),
        (edit(upper+["center_surface_distance_m"], float("nan")), "DISTANCE_NUMERIC"),
        (edit(upper+["sampled_cap_min_distance_m"], 1e9), "DISTANCE_ORDER"),
        (edit(upper+["triangle_overlap_candidate_count"], True), "OVERLAP_COUNT"),
        (edit(["physical_or_activity_acceptance"], True), "EPISTEMIC_BOUNDARY"),
        (edit(["observations", 0, "contact"], "PASS"), "ROW_CONTACT_BOUNDARY"),
    ]
    for bad, code in cases:
        try:
            assess(bad, fixture, blend)
        except ValueError as exc:
            require(str(exc) == code, "WRONG_CONTROL_ERROR")
        else:
            raise ValueError("HOSTILE_PACKET_ACCEPTED")
    try:
        read(b'{"schema":"bad","schema":"good"}')
    except ValueError as exc:
        require(str(exc) == "DUPLICATE_KEY", "WRONG_CONTROL_ERROR")
    else:
        raise ValueError("SHADOWED_KEY_ACCEPTED")
    print("R03_SURFACE_READBACK_CONTROLS_PASS", len(cases)+1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raw = (args.artifact / "evaluated_surface_observation.json").read_bytes()
    fixture = args.fixture.read_bytes()
    blend = (args.artifact / "synthetic_face_r03.blend").read_bytes()
    packet = read(raw)
    report = assess(packet, fixture, blend)
    controls(packet, fixture, blend)
    report["surface_observation_sha256"] = digest(raw)
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(report, allow_nan=False))


if __name__ == "__main__":
    main()
