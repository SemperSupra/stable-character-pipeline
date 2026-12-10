"""Independently audit exact projected footwear witnesses and captured identities."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path


OBJECTS = ("skin_l", "shoe_l", "skin_r", "shoe_r")
SIDES = ("l", "r")
TICKS = tuple(range(9))


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def keyed_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, f"duplicate JSON key {key}")
        result[key] = value
    return result


def nonfinite(token):
    raise ValueError(f"nonfinite JSON value {token}")


def load(path):
    payload = path.read_bytes()
    receipt = json.loads(payload, object_pairs_hook=keyed_object, parse_constant=nonfinite)
    return receipt, hashlib.sha256(payload).hexdigest()


def json_bytes(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + bytes([10])


def id_digest(ids):
    return hashlib.sha256(json_bytes(ids)).hexdigest()


def indexed(value, count, label):
    need(type(value) is int and 0 <= value < count, f"invalid index in {label}")
    return value


def feature_rows(rows, width, count, label):
    need(isinstance(rows, list) and rows, f"{label} must contain indexed features")
    parsed = []
    normalized = set()
    for row in rows:
        need(isinstance(row, list) and len(row) == width, f"{label} feature width")
        indices = tuple(indexed(i, count, label) for i in row)
        need(len(set(indices)) == width, f"{label} repeated vertex")
        canonical = tuple(sorted(indices))
        need(canonical not in normalized, f"{label} duplicate feature")
        normalized.add(canonical)
        parsed.append(indices)
    return parsed, normalized


def topology(key, obj):
    ids = obj["ids"]
    need(isinstance(ids, list) and ids and all(type(value) is int for value in ids),
         f"{key} invalid ordered source IDs")
    need(len(set(ids)) == len(ids), f"{key} duplicate source ID")
    faces, _ = feature_rows(obj["faces"], 3, len(ids), f"{key} faces")
    _, declared = feature_rows(obj["edges"], 2, len(ids), f"{key} edges")
    owners = defaultdict(list)
    for face_index, face in enumerate(faces):
        for a, b in zip(face, face[1:] + face[:1], strict=True):
            owners[tuple(sorted((a, b)))].append(face_index)
    need(set(owners) == declared, f"{key} declared edges differ from triangle sides")
    need(set().union(*map(set, faces)) == set(range(len(ids))), f"{key} unreferenced source vertex")
    neighbors = [set() for _ in faces]
    for incidence in owners.values():
        for face in incidence:
            neighbors[face].update(incidence)
    visited = {0}
    pending = [0]
    while pending:
        for face in neighbors[pending.pop()] - visited:
            visited.add(face)
            pending.append(face)
    need(len(visited) == len(faces), f"{key} is disconnected by shared triangle edges")
    regions = obj["regions"]
    need(isinstance(regions, list) and len(regions) == len(faces)
         and all(value in ("plantar", "dorsal", "side") for value in regions), f"{key} face regions")
    need("plantar" in regions, f"{key} missing plantar faces")
    return dict(vertices=len(ids), faces=len(faces), edges=len(owners),
                shared_edges=sum(len(v) >= 2 for v in owners.values()),
                boundary_edges=sum(len(v) == 1 for v in owners.values()),
                ordered_ids_sha256=id_digest(ids), regions=Counter(regions))


def positions(rows, count, context):
    need(isinstance(rows, list) and len(rows) == count, f"{context} coordinate row count")
    converted = []
    for point in rows:
        need(isinstance(point, list) and len(point) == 3, f"{context} coordinate width")
        need(all(type(v) in (int, float) and math.isfinite(v) for v in point), f"{context} invalid coordinate")
        converted.append(tuple(Fraction(v) for v in point))
    return converted


def determinant(a, b):
    return a[0] * b[1] - a[1] * b[0]


def projected_gap(vertex, face):
    a, b, c = face
    ab = (b[0] - a[0], b[1] - a[1])
    ac = (c[0] - a[0], c[1] - a[1])
    ap = (vertex[0] - a[0], vertex[1] - a[1])
    area2 = determinant(ab, ac)
    need(area2 != 0, "projected support triangle is degenerate")
    beta, gamma = determinant(ap, ac) / area2, determinant(ab, ap) / area2
    barycentric = (1 - beta - gamma, beta, gamma)
    need(min(barycentric) > 0, "vertex is not interior to the projected support triangle")
    return vertex[2] - sum(w * point[2] for w, point in zip(barycentric, face, strict=True)), barycentric


def audit(receipt):
    objects = receipt["objects"]
    need(set(objects) == set(OBJECTS), "both feet must have one skin and one shoe mesh")
    meshes = {key: topology(key, objects[key]) for key in OBJECTS}
    samples = receipt["samples"]
    need(isinstance(samples, list) and len(samples) == len(TICKS), "missing sampled ticks")
    world = {}
    local_count = world_count = 0
    captured_ids_count = 0
    for tick, sample in zip(TICKS, samples, strict=True):
        need(type(sample["tick"]) is int and sample["tick"] == tick, "sample tick order")
        need(sample["phase"] == ("stance" if tick <= 4 else "transition"), f"phase map mismatch at tick {tick}")
        need(type(sample["frame"]) in (int, float) and sample["frame"] == 1 + tick / 2,
             f"sample frame mismatch at tick {tick}")
        need(sample["source"] == ("integer" if tick % 2 == 0 else "offkey"), f"sample type at tick {tick}")
        for space in ("world", "local", "source_ids"):
            need(set(sample[space]) == set(OBJECTS), f"missing {space} object at tick {tick}")
        world[tick] = {}
        for key in OBJECTS:
            ids = sample["source_ids"][key]
            need(isinstance(ids, list) and all(type(value) is int for value in ids)
                 and ids == objects[key]["ids"], f"captured ordered source IDs differ at tick {tick} {key}")
            captured_ids_count += len(ids)
            count = meshes[key]["vertices"]
            world[tick][key] = positions(sample["world"][key], count, f"tick {tick} {key} world")
            positions(sample["local"][key], count, f"tick {tick} {key} local")
            local_count += count
            world_count += count

    plantar_vertices = {
        side: {vertex for face, region in zip(objects[f"skin_{side}"]["faces"], objects[f"skin_{side}"]["regions"])
               if region == "plantar" for vertex in face}
        for side in SIDES
    }
    truth = receipt["truth"]
    need(isinstance(truth, list), "witness cohort must be a list")
    observed = {}
    phases = defaultdict(Counter)
    kinds = defaultdict(Counter)
    for witness in truth:
        tick, side, expected = (witness[key] for key in ("tick", "side", "kind"))
        need(type(tick) is int and tick in TICKS and side in SIDES, "invalid witness tick or side")
        need(expected in ("clear", "touch", "overlap"), "invalid witness kind")
        need((tick, side) not in observed, "duplicate plantar witness")
        skin, shoe = f"skin_{side}", f"shoe_{side}"
        vi = indexed(witness["skin_vertex"], meshes[skin]["vertices"], "witness skin vertex")
        fi = indexed(witness["shoe_face"], meshes[shoe]["faces"], "witness shoe face")
        need(vi in plantar_vertices[side] and objects[shoe]["regions"][fi] == "plantar",
             "witness must belong to both plantar features")
        face_indices = objects[shoe]["faces"][fi]
        vertex = world[tick][skin][vi]
        face = [world[tick][shoe][i] for i in face_indices]
        signed_gap, barycentric = projected_gap(vertex, face)
        actual = "clear" if signed_gap > 0 else "overlap" if signed_gap < 0 else "touch"
        need(actual == expected, f"wrong witness kind at tick {tick} {side}: expected {expected}, computed {actual}")
        for field in ("expected_gap_m", "observed_gap_m"):
            if field in witness:
                recorded = witness[field]
                need(type(recorded) in (int, float) and math.isfinite(recorded)
                     and Fraction(recorded) == signed_gap, f"wrong receipt gap {field} at tick {tick} {side}")
        phase = samples[tick]["phase"]
        phases[phase][side] += 1
        kinds[side][actual] += 1
        observed[tick, side] = dict(tick=tick, phase=phase, side=side, kind=actual,
                                    skin_vertex=vi, skin_source_id=objects[skin]["ids"][vi],
                                    shoe_face=fi, shoe_source_ids=[objects[shoe]["ids"][i] for i in face_indices],
                                    signed_gap_m=str(signed_gap), barycentric=list(map(str, barycentric)))

    need(set(observed) == {(tick, side) for tick in TICKS for side in SIDES}, "incomplete witness tick/side cohort")
    need(set(phases) == {"stance", "transition"}
         and phases["stance"] == {"l": 5, "r": 5} and phases["transition"] == {"l": 4, "r": 4},
         "incomplete phase/side witness cohort")
    need(all(set(kinds[side]) == {"clear", "touch", "overlap"} for side in SIDES), "missing witness control kind per side")
    return dict(status="verified_sampled_projected_witnesses", continuous_native_status="unknown", meshes=meshes,
                sampled_ticks=len(samples), integer_ticks=5, offkey_ticks=4, world_vertex_samples=world_count, local_vertex_samples=local_count,
                captured_ids_checked=captured_ids_count, witness_count=len(observed), phases=phases, kinds=kinds,
                witnesses=[observed[key] for key in sorted(observed)])


MUTATIONS = {
    "lost_frame": "missing sampled ticks",
    "reordered_frame": "sample tick order",
    "reordered_ids": "captured ordered source IDs differ",
    "lost_id": "captured ordered source IDs differ",
    "lost_witness": "incomplete witness tick/side cohort",
    "false_witness": "wrong witness kind",
    "outside_support": "vertex is not interior",
    "vertex_only_connection": "disconnected by shared triangle edges",
}


def mutate(receipt, name):
    changed = deepcopy(receipt)
    samples = changed["samples"]
    if name == "lost_frame":
        samples.pop(3)
    elif name == "reordered_frame":
        samples[2], samples[3] = samples[3], samples[2]
    elif name == "reordered_ids":
        ids = samples[0]["source_ids"]["skin_l"]
        ids[0], ids[1] = ids[1], ids[0]
    elif name == "lost_id":
        samples[0]["source_ids"]["skin_l"].pop()
    elif name == "lost_witness":
        changed["truth"].pop()
    elif name == "false_witness":
        witness = changed["truth"][0]
        witness["kind"] = "clear" if witness["kind"] != "clear" else "touch"
    elif name == "outside_support":
        witness = changed["truth"][0]
        skin = "skin_" + witness["side"]
        samples[witness["tick"]]["world"][skin][witness["skin_vertex"]][0] += 100
    elif name == "vertex_only_connection":
        changed["objects"]["skin_l"] = dict(ids=list(range(5)), regions=["plantar"] * 2,
                                            faces=[[0, 1, 2], [0, 3, 4]],
                                            edges=[[0, 1], [1, 2], [0, 2], [0, 3], [3, 4], [0, 4]])
    return changed


def negative_controls(valid):
    controls = {}
    for name, why in MUTATIONS.items():
        try:
            audit(mutate(valid, name))
        except ValueError as error:
            need(why in str(error), f"{name} rejected by unexpected check: {error}")
            controls[name] = str(error)
        else:
            raise ValueError(f"{name} was incorrectly accepted")
    return controls


def self_fixture():
    objects, samples, truth = {}, [], []
    for index, key in enumerate(OBJECTS):
        objects[key] = dict(ids=list(range(index * 10, index * 10 + 4)),
                            faces=[[0, 1, 2], [1, 3, 2]],
                            edges=[[0, 1], [0, 2], [1, 2], [1, 3], [2, 3]], regions=["plantar"] * 2)
    for tick in TICKS:
        world, local = {}, {}
        for side, offset in (("l", 0), ("r", 4)):
            gap = (0.125, 0, -0.125)[(tick + offset) % 3]
            kind = "clear" if gap > 0 else "overlap" if gap < 0 else "touch"
            truth.append(dict(tick=tick, side=side, kind=kind, skin_vertex=0, shoe_face=0,
                              expected_gap_m=gap, observed_gap_m=gap))
            shoe = [[0, 0, 0], [2, 0, 0], [0, 2, 0], [2, 2, 0]]
            skin = [[0.25, 0.25, gap], [2, 0, gap], [0, 2, gap], [2, 2, gap]]
            for role, points in (("shoe", shoe), ("skin", skin)):
                key = f"{role}_{side}"
                local[key] = points
                world[key] = [[x + offset, y, z] for x, y, z in points]
        samples.append(dict(tick=tick, phase="stance" if tick <= 4 else "transition",
                            frame=1 + tick / 2, source="integer" if tick % 2 == 0 else "offkey",
                            world=world, local=local,
                            source_ids={key: obj["ids"][:] for key, obj in objects.items()}))
    return dict(objects=objects, samples=samples, truth=truth)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--receipt", type=Path)
    source.add_argument("--self-test", action="store_true")
    parser.add_argument("--compare", type=Path, help="Pre-save readback expected to byte-match the reopened receipt")
    parser.add_argument("--negative-controls", action="store_true")
    parser.add_argument("--inject", choices=MUTATIONS, help="Intentionally fail one validation control")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.self_test:
        receipt = self_fixture()
        digest = hashlib.sha256(json_bytes(receipt)).hexdigest()
    else:
        receipt, digest = load(args.receipt)
    if args.inject:
        receipt = mutate(receipt, args.inject)
    result = audit(receipt)
    result["poses_sha256"] = digest
    result["scope"] = "sampled world-space XY projection with exact rational arithmetic on captured coordinates"
    if args.compare:
        _, comparison_digest = load(args.compare)
        need(comparison_digest == digest, "saved/reopened JSON is not byte-identical")
        result["comparison_poses_sha256"] = comparison_digest
    if args.negative_controls or args.self_test:
        result["negative_controls"] = negative_controls(receipt)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(json_bytes(result))
    print(json.dumps({key: result[key] for key in ("poses_sha256", "status", "witness_count", "kinds")}, sort_keys=True))


if __name__ == "__main__":
    main()
