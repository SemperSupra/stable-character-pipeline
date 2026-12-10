"""Exercise the custody-aware affine preflight on the exact public fixture."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from audit_affine import check_component_receipts, check_custody, check_positions, need
from audit_footwear import json_bytes, load


def result(function):
    try:
        function()
    except (RuntimeError, ValueError, OSError, KeyError) as error:
        return str(error)
    return "ACCEPTED"


def controls(checkpoint):
    baseline = json_bytes(checkpoint)
    yield "original", baseline, baseline, "", True, True

    changed = deepcopy(checkpoint)
    changed["samples"][3]["source_ids"]["skin_l"].reverse()
    yield "reordered_ids", json_bytes(changed), baseline, "", True, False
    yield "rebound_reordered_ids", json_bytes(changed), json_bytes(changed), "", True, False

    changed = deepcopy(checkpoint)
    del changed["samples"][3]["source_ids"]
    yield "missing_ids", json_bytes(changed), baseline, "", True, False

    changed = deepcopy(checkpoint)
    ids = [i + 5000 for i in changed["objects"]["skin_l"]["ids"]]
    changed["objects"]["skin_l"]["ids"] = ids
    for sample in changed["samples"]:
        sample["source_ids"]["skin_l"] = ids
    yield "relabelled_cohort", json_bytes(changed), baseline, "", True, False
    yield "rebound_relabelled_cohort", json_bytes(changed), json_bytes(changed), "", True, False

    changed = deepcopy(checkpoint)
    changed["samples"][3]["local"]["skin_l"][0][0] += 42
    yield "local_coordinates_changed", json_bytes(changed), baseline, "", True, False

    yield "missing_before", baseline, None, "", True, False
    yield "aliased_before", baseline, None, "alias", True, False
    yield "forged_witness_audit", baseline, baseline, "audit", True, False
    for mutation in ("pose_digest", "candidate_digest", "margins", "status"):
        yield mutation, baseline, baseline, mutation, False, False


def run(args):
    checkpoint, poses_sha = load(args.poses)
    geometry, _ = load(args.geometry_receipt)
    broadphase, _ = load(args.broadphase_receipt)
    need(not args.before.samefile(args.poses), "source references must be separately retained")
    need(args.before.read_bytes() == args.poses.read_bytes(), "original before/reopen capture differs")
    need(geometry["poses_sha256"] == broadphase["poses_sha256"] == poses_sha, "original receipts differ")
    args.out.mkdir()
    report = {}
    for name, pose, before, mutation, legacy_ok, checked_ok in controls(checkpoint):
        work = args.out / name
        work.mkdir()
        case = SimpleNamespace(poses=work / "reopened.json", before=work / "before.json",
                               geometry_receipt=work / "geometry.json", broadphase_receipt=work / "filter.json",
                               candidate_ids=args.candidate_ids, margins=broadphase["margins_m"])
        case.poses.write_bytes(pose)
        if before is not None:
            case.before.write_bytes(before)
        if mutation == "alias":
            case.before = case.poses
        pose_digest = hashlib.sha256(pose).hexdigest()
        retained = deepcopy(geometry)
        retained.update(poses_sha256=pose_digest, comparison_poses_sha256=pose_digest)
        filter_receipt = dict(broadphase, poses_sha256=pose_digest)
        if mutation == "audit":
            retained["witnesses"][0]["skin_source_id"] += 1
        elif mutation == "pose_digest":
            retained["poses_sha256"] = "0" * 64
        elif mutation == "candidate_digest":
            filter_receipt["candidate_ids_sha256"] = "0" * 64
        elif mutation == "margins":
            filter_receipt["margins_m"] = [0.0, 0.001]
        elif mutation == "status":
            retained["status"] = "unverified"
        case.geometry_receipt.write_bytes(json_bytes(retained))
        case.broadphase_receipt.write_bytes(json_bytes(filter_receipt))
        parsed = json.loads(pose)

        def legacy():
            check_positions(parsed)
            return check_component_receipts(case)

        old = result(legacy)
        new = result(lambda: check_custody(case, legacy()))
        need((old == "ACCEPTED") == legacy_ok and (new == "ACCEPTED") == checked_ok,
             f"unexpected custody result for {name}: {old} / {new}")
        report[name] = dict(digest_only=old, custody_aware=new)
    (args.out / "custody-controls.json").write_bytes(json_bytes(report))
    print(f"{len(report)} custody controls matched their expected outcomes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("poses", "before", "candidate-ids", "geometry-receipt", "broadphase-receipt", "out"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
