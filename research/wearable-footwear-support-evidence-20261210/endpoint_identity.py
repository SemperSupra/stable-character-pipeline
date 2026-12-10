"""Verify the frozen public footwear pose, topology and source identities."""

import hashlib
import json


POSE_SEMANTIC_SHA256 = "78766f8f3417f6c40e6425f62377e2d2cf3cbe1d835c353e4b995052132405a1"


def read_pose(path):
    raw = path.read_bytes()
    pose = json.loads(raw)
    if not isinstance(pose, dict) or "blend_sha256" not in pose:
        raise ValueError("pose receipt is missing its scene digest")
    values = {key: value for key, value in pose.items() if key != "blend_sha256"}
    stable = json.dumps(values, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if hashlib.sha256(stable).hexdigest() != POSE_SEMANTIC_SHA256:
        raise ValueError("frozen numerical endpoints and topology differ")
    return pose, hashlib.sha256(raw).hexdigest()
