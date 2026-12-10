#!/usr/bin/env python3
"""Compare authored componentwise and scalar swept-box evidence on the frozen footwear census."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import subprocess
import time

from endpoint_identity import read_pose

CHECKPOINT = "94944802b2b0602d89b4142286b4cb91c27941be"
PINS = {
    "model": "e19c81ee94d5e88524bdcdf0ce4ae8d08d5de4ab62b0bdb37a41d76fb239b5ee",
    "samples": "21fb9c05dc6f9d0e0831acb6c8a6b8e87026aab00b59d5de45db31abb360196c",
    "queries": "50ccba39656e4181bf55484afcd8c1d465e34a4a82e88872489652c77c5c1899",
    "oracle": "105b85be6641a2c82c3bcd599a3bb4ef41d5171379a2bcc3d4bb655c8b05613f",
    "scalar": "cb25fe962977e101dab912be8c9326fb7d9f28cf41a06265f7c58c11a29be200",
    "probe": "470a46f5bb72d3e13286f704b16fa17ff8f6640e011b85763e62f15984635781",
}
SIDES = ("l", "r")
GROUPS = {"skin_v-shoe_f": ("skin", "v", "shoe", "f"),
          "shoe_v-skin_f": ("shoe", "v", "skin", "f"),
          "ee": ("skin", "e", "shoe", "e")}
SCALE = 2 ** 80  # Checked exact for every binary64 input and every budget used.


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def up(value):
    nearest = float(value)
    rounded = nearest if F(nearest) >= value else math.nextafter(nearest, math.inf)
    require(F(rounded) >= value > F(math.nextafter(rounded, -math.inf)),
            "separation amount not rounded minimally outward")
    return rounded


def geometry_and_budgets(args):
    for name in ("model", "probe"):
        require(sha(getattr(args, name)) == PINS[name], f"wrong pinned {name}")
    geometry, pose_digest = read_pose(args.geometry)
    source, prior = (json.loads(getattr(args, name).read_bytes()) for name in ("model", "motion"))
    require(prior["model_receipt_sha256"] == PINS["model"] and
            prior["sample_receipt_sha256"] == PINS["samples"] and
            prior["endpoint_receipt_sha256"] == pose_digest and
            prior["scene_sha256"] == geometry["blend_sha256"] and
            prior["sampled_native_continuous_status"] == "UNKNOWN", "model provenance or native scope")
    meshes, poses = geometry["objects"], geometry["samples"]
    require([pose["tick"] for pose in poses] == list(range(9)) and
            set(meshes) == set(source) == {f"{part}_{s}" for part in ("skin", "shoe") for s in SIDES},
            "sample or object census")
    endpoint_error = defaultdict(list)
    for k, pose in enumerate(poses):
        seg = min(k // 2, 3)
        u = F(k, 2) - seg
        for name, model in source.items():
            require(pose["source_ids"][name] == meshes[name]["ids"], "unstable source point IDs")
            def affine(series):
                return F(series[seg]) * (1-u) + F(series[seg+1]) * u
            w = affine(model["weights"])
            t = [affine(axis) for axis in model["translations"]]
            ideal = [[F(x) * (1-w) + F(y) * w + z for x, y, z in zip(b, p, t, strict=True)]
                     for b, p in zip(model["base"], model["posed"], strict=True)]
            error = tuple(max(abs(p[axis]-F(q[axis])) for p, q in
                              zip(ideal, pose["world"][name], strict=True)) for axis in range(3))
            endpoint_error[name].append(error)
    table, record = {}, {}
    for side, k, margin_index in itertools.product(SIDES, range(8), range(2)):
        component = [tuple(max(errors[k][axis], errors[k+1][axis]) for axis in range(3))
                     for errors in (endpoint_error[f"skin_{side}"], endpoint_error[f"shoe_{side}"])]
        for part, allowance in zip(("skin", "shoe"), component, strict=True):
            require(max(allowance) == F(prior["bounds_linf_m"][k]["by_object"][f"{part}_{side}"]),
                    f"previous L-infinity allowance disagreeing for {side} {k} {part}")
        physical = tuple(map(sum, zip(*component, strict=True)))
        base = F((0., .002)[margin_index])
        axis_amount = tuple(base + delta for delta in physical)
        scalar_amount = (base + sum(map(max, component)),) * 3
        table[(side, k, margin_index)] = (axis_amount, scalar_amount)
        record[f"{side}:{k}-{k+1}:{margin_index}"] = {
            "surface_xyz": [[str(v) for v in c] for c in component],
            "axis_xyz": [str(v) for v in axis_amount], "scalar_xyz": [str(v) for v in scalar_amount],
            "axis_xyz_binary64_outward": [up(v) for v in axis_amount],
        }
    return meshes, poses, table, record, {name: [[str(v) for v in error] for error in rows]
                                         for name, rows in endpoint_error.items()}


def grid(value):
    amount = F(value) * SCALE
    require(amount.denominator == 1, "input lacks exact common dyadic representation")
    return amount.numerator


def exact_box(points):
    columns = [list(map(grid, values)) for values in zip(*points, strict=True)]
    return tuple(map(min, columns)), tuple(map(max, columns))


def exact_keep(a, b, margin):
    return all(max(alo-bhi, blo-ahi) <= m for alo, ahi, blo, bhi, m in
               zip(*a, *b, margin, strict=True))


def float_boxes(values, split):
    """Bounds from raw serialized endpoints, independent of indexed box construction."""
    first = values[:split] + values[12:12+split]
    second = values[split:12] + values[12+split:]
    return [(tuple(min(points[i::3]) for i in range(3)),
             tuple(max(points[i::3]) for i in range(3))) for points in (first, second)]


def float_keep(a, b, margin):
    for alo, ahi, blo, bhi, m in zip(*a, *b, margin, strict=True):
        if m:
            ahi = math.nextafter(ahi + m, math.inf)
            bhi = math.nextafter(bhi + m, math.inf)
        if ahi < blo or bhi < alo:
            return False
    return True


def indexed_boxes(meshes, poses):
    result = {}
    for name, obj in meshes.items():
        prim = {"v": [(i,) for i in range(len(obj["ids"]))], "f": obj["faces"], "e": obj["edges"]}
        for tick in range(8):
            w0, w1 = (poses[j]["world"][name] for j in (tick, tick + 1))
            for kind, indices in prim.items():
                rows = []
                for item in indices:
                    each = [tuple(itertools.chain.from_iterable(w[i] for i in item)) for w in (w0, w1)]
                    vertices = [w[i] for w in (w0, w1) for i in item]
                    rows.append((each, exact_box(vertices)))
                result[name, tick, kind] = rows
    return result


def census(args, meshes, poses, table):
    expect = indexed_boxes(meshes, poses)
    cohorts = {}
    for side, tick, m, group in itertools.product(SIDES, range(8), range(2), GROUPS):
        a_part, a_kind, b_part, b_kind = GROUPS[group]
        a = expect[f"{a_part}_{side}", tick, a_kind]
        b = expect[f"{b_part}_{side}", tick, b_kind]
        margins = table[side, tick, m]
        cohorts[f"{side}:{tick}-{tick+1}:{m}:{group}".encode()] = (
            a, b, tuple(tuple(map(grid, row)) for row in margins),
            [tuple(map(up, row)) for row in margins], 6 if group == "ee" else 3, m,
        )
    checksums = [hashlib.sha256() for _ in range(3)]
    groups, counts, seen = defaultdict(Counter), Counter(), set()
    with args.queries.open("rb") as query, args.oracle.open("rb") as oracle, args.scalar.open("rb") as scalar, (
        args.out / "candidates.tsv"
    ).open("wb") as retained:
        retained.write(b"id\taxis_box\tscalar_box\tbaseline_possible\tbaseline_above_target\t"
                       b"scalar_probe_possible\tscalar_probe_above_target\n")
        for q, n, s in zip(query, oracle, scalar, strict=True):
            ident, kind, base, eps, cap, *fields = q.split()
            group, i_token, j_token = ident.rsplit(b":", 2)
            a, b, integer, floating, split, margin_index = cohorts[group]
            i, j = int(i_token), int(j_token)
            require(ident not in seen and 0 <= i < len(a) and 0 <= j < len(b), f"duplicate or invalid ID {ident!r}")
            seen.add(ident)
            require(kind == (b"ee" if split == 6 else b"vf") and
                    (float(base), eps, cap, len(fields)) == ((0., .002)[margin_index], b"1e-06", b"2000", 24),
                    f"query settings {ident!r}")
            left, right = a[i], b[j]
            coordinates = tuple(map(float, fields))
            require(coordinates == left[0][0]+right[0][0]+left[0][1]+right[0][1], f"query coordinates {ident!r}")
            boxes = float_boxes(coordinates, split)
            float_axis, float_scalar = [float_keep(*boxes, m) for m in floating]
            axis, scalar_box = [exact_keep(left[1], right[1], m) for m in integer]
            require(not (axis and not float_axis or scalar_box and not float_scalar or axis and not scalar_box),
                    f"missed conservative box {ident!r}")
            pflags = []
            for row in (n, s):
                keys = row.rstrip(b"\n").split(b"\t")
                require(keys[:2] == [ident, kind] and len(keys) == 8 and
                        set(keys[2:5]) <= {b"0", b"1"}, f"comparator row {ident!r}")
                pflags.append((keys[4] == b"1", float(keys[6]) > float(eps)))
            (p0, hi0), (p1, hi1) = pflags
            incr = dict(rows=1, axis=axis, scalar_box=scalar_box, scalar_only=scalar_box and not axis,
                        axis_rounding_extras=float_axis and not axis,
                        scalar_rounding_extras=float_scalar and not scalar_box, nominal_possible=p0,
                        scalar_possible=p1, nominal_above_target=hi0, scalar_above_target=hi1,
                        nominal_possible_excluded=p0 and not float_axis, scalar_possible_excluded=p1 and not float_axis,
                        nominal_above_target_excluded=hi0 and not float_axis,
                        scalar_above_target_excluded=hi1 and not float_axis)
            groups[group.decode()].update(incr)
            counts.update(incr)
            if float_axis or float_scalar or p0 or p1 or hi0 or hi1:
                retained.write(ident+b"\t"+b"\t".join(b"1" if flag else b"0" for flag in
                               (float_axis,float_scalar,p0,hi0,p1,hi1))+b"\n")
            for h, row in zip(checksums, (q,n,s), strict=True):
                h.update(row)
    require({k.decode(): len(c[0])*len(c[1]) for k,c in cohorts.items()} ==
            {k: v["rows"] for k,v in groups.items()}, "incomplete Cartesian group")
    require(counts["rows"] == 523264 and len(groups) == 96 and counts["nominal_possible"] == 3666
            and counts["scalar_possible"] == 3666 and counts["scalar_above_target"] == 177, "frozen status census")
    for h, name in zip(checksums, ("queries", "oracle", "scalar"), strict=True):
        require(h.hexdigest() == PINS[name], f"wrong frozen {name} rows")
    return counts, groups


def controls(args, table):
    small, large = F(1,2**28), F(1,2**27)
    summed = small+large
    real = table["l",0,0][0]
    require(real[0] > 0 or real[1] > 0, "pure-Z adverse assumption should fail on the public first interval")
    require(up(F(1)+F(1,2**54)) == math.nextafter(1., math.inf), "nonrepresentable rounding control")
    require(not float_keep(((0.,0.,0.),(0.,0.,0.)),((math.nextafter(1., math.inf),0.,0.),(2.,0.,0.)),
                           (0.,0.,0.)), "strict zero-axis gap")
    records, expected = [], {}
    for group in ("vf", "ee"):
        split = 3 if group == "vf" else 6
        if group == "vf":
            close = ((.25,.25,float(summed)),(0,0,0),(1,0,0),(0,1,0))
            sideways = ((-float(large),.25,0),(0,0,0),(1,0,0),(0,1,0))
        else:
            close = ((.25,0,float(summed)),(.25,1,float(summed)),(0,.25,0),(1,.25,0))
            sideways = ((-float(large),0,0),(-float(large),1,0),(0,.25,0),(1,.25,0))
        for mode, points, allowance, axis_expected, scalar_expected in (
            ("underbudget",close,large,False,False), ("exact-touch",close,summed,True,True),
            ("scalar-loose",sideways,summed,False,True),
        ):
            xyz = tuple(itertools.chain.from_iterable(points*2))
            boxes = float_boxes(xyz, split)
            axis = float_keep(*boxes,(0.,0.,up(allowance)))
            scalar = float_keep(*boxes,(up(allowance),)*3)
            require((axis,scalar) == (axis_expected,scalar_expected), f"adverse {group} {mode}")
            ident = f"{group}-{mode}"
            expected[ident] = [axis,scalar]
            records.append(" ".join((ident,group,str(up(allowance)),"1e-06","2000",*map(str,xyz))))
    require(small+large == summed and F(float(summed))-small-large == 0,
            "opposing pure Z midpoint motions must make exact contact")
    result = subprocess.run([str(args.probe.resolve())], input=("\n".join(records)+"\n").encode(),
                            capture_output=True, timeout=15, check=True).stdout
    for name, row in zip(expected, result.splitlines(), strict=True):
        cells = row.decode().split("\t")
        require(cells[0] == name and (cells[4] == "1") == expected[name][1] and float(cells[6]) <= 1e-6,
                f"pinned scalar comparator adverse control {name}: {cells!r}")
        expected[name].append(cells[4] == "1")
    (args.out/"control-requests.txt").write_text("\n".join(records)+"\n")
    (args.out/"control-results.tsv").write_bytes(result)
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("public", "geometry", "model", "motion", "queries", "oracle", "scalar", "probe", "out"):
        parser.add_argument(f"--{key}", type=Path, required=True)
    parser.add_argument("--qualify-pure-z", action="store_true")
    args = parser.parse_args()
    args.out.mkdir()
    start = time.perf_counter()
    commit = subprocess.check_output(["git","-C",str(args.public),"rev-parse",CHECKPOINT+"^{commit}"],
                                     text=True, timeout=15).strip()
    require(commit == CHECKPOINT, "public checkpoint")
    meshes, poses, table, budget_record, endpoint_errors = geometry_and_budgets(args)
    if args.qualify_pure_z:
        for name, rows in endpoint_errors.items():
            for tick, (x, y, _) in enumerate(rows):
                if F(x) or F(y):
                    raise SystemExit(f"pure Z assumption rejected for {name} tick {tick}: ({x}, {y}) m")
    staged = time.perf_counter()
    result, groups = census(args, meshes, poses, table)
    checked = time.perf_counter()
    witnesses = controls(args, table)
    finished = time.perf_counter()
    inputs = PINS | {"geometry": sha(args.geometry), "motion": sha(args.motion)}
    payload = dict(checkpoint=commit, source_sha256=sha(Path(__file__)), inputs=inputs, counts=result,
                   groups=groups, budgets=budget_record, endpoint_errors=endpoint_errors, controls=witnesses,
                   control_columns=["axis_box","scalar_box","scalar_probe_possible"],
                   candidates_sha256=sha(args.out/"candidates.tsv"),
                   times_s=[staged-start, checked-staged, finished-checked, finished-start],
                   time_columns=["stage","census","controls","total"],
                   native_continuous_status="UNKNOWN")
    (args.out/"summary.json").write_text(json.dumps(payload, sort_keys=True, indent=2)+"\n")
    print(json.dumps({"counts":result,"controls":witnesses,"times_s":payload["times_s"]}, sort_keys=True))


if __name__ == "__main__":
    main()
