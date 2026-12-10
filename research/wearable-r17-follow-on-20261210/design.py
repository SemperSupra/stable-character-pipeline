"""R17-A DOE and prescribed kinematics. No Blender imports or response fitting."""
import ast
from collections import Counter
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics

import numpy as np


PATH = Path(__file__).resolve().parent
BLOBS = {
    "r16_target.py": "e198a2321be6d9c0cf71432d602f05354f9a8e86",
    "r15_target.py": "18b648d2565222722ac71b736cb384dc6d91ee06",
    "holdout.py": "c99d406366a495c63da3f20735bc419ff6c99a92",
    "coupon_directional.py": "4df5a38581e4e3cb1594a3c5255deb935e85725e",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def isolated_defs(name, assignments=(), functions=()):
    contents = (PATH / name).read_bytes()
    blob = hashlib.sha1(f"blob {len(contents)}\0".encode() + contents).hexdigest()
    require(blob == BLOBS[name], f"source blob mismatch: {name}")
    parsed = ast.parse(contents)
    selected = []
    for node in parsed.body:
        if isinstance(node, ast.Assign):
            names = {part.id for target in node.targets for part in ast.walk(target)
                     if isinstance(part, ast.Name)}
            if names and names.issubset(assignments):
                selected.append(node)
        if isinstance(node, ast.FunctionDef) and node.name in functions:
            selected.append(node)
    env = {"math": math, "statistics": statistics,
           "c": type("Controls", (), {"need": staticmethod(require)})}
    exec(compile(ast.Module(body=selected, type_ignores=[]), name, "exec"), env)
    return env


def mesh(source, nx, nz, layout, redistribute=None):
    stock_layout = layout if layout in source["DIAGONALS"] else "single"
    source["geometry_controls"](nx, nz, stock_layout)
    verts, faces, pins = source["fixture"](nx, nz, stock_layout)
    if layout in ("mirror", "stripe"):
        for j in range(nz - 1):
            for i in range(nx - 1):
                if layout == "mirror" or i % 2:
                    a = j * nx + i
                    b, e, d = a + 1, a + nx, a + nx + 1
                    face = 2 * (j * (nx - 1) + i)
                    faces[face:face + 2] = [(a, b, e), (b, d, e)]
    if redistribute == "x":
        pitch = source["W"] / (nx - 1)
        verts = [(x + (pitch / 4 if i % nx % 2 else 0), y, z)
                 for i, (x, y, z) in enumerate(verts)]
    if redistribute == "z":
        pitch = source["L"] / (nz - 1)
        verts = [(x, y, z + (pitch / 4 if i // nx % 2 else 0))
                 for i, (x, y, z) in enumerate(verts)]
    return np.array(verts), faces, pins


def edges_with_faces(faces):
    shared = {}
    for face, vertices in enumerate(faces):
        a, b, c = vertices
        for edge in ((a, b), (a, c), (b, c)):
            shared.setdefault(tuple(sorted(edge)), []).append(face)
    return shared


def geometry(source, nx, nz, layout, redistribute=None):
    verts, faces, pins = mesh(source, nx, nz, layout, redistribute)
    require(len(pins) == nx, "pin census")
    cross = np.cross(verts[np.array(faces)[:, 1]] - verts[np.array(faces)[:, 0]],
                     verts[np.array(faces)[:, 2]] - verts[np.array(faces)[:, 0]])
    areas = np.linalg.norm(cross, axis=1) / 2
    hx, hz = source["W"] / (nx - 1), source["L"] / (nz - 1)
    require(np.all(cross[:, 1] < 0), "negative-Y consistent face winding")
    require(math.isclose(float(areas.sum()), source["W"] * source["L"], abs_tol=1e-14),
            "coupon footprint")
    edge_faces = edges_with_faces(faces)
    signs, angles = [], []
    for j in range(nz - 1):
        for i in range(nx - 1):
            a = j * nx + i
            plus = (a, a + nx + 1) in edge_faces
            minus = (a + 1, a + nx) in edge_faces
            require(plus != minus, "one diagonal per cell")
            signs.append(1 if plus else -1)
            lo, hi = (a, a + nx + 1) if plus else (a + 1, a + nx)
            dx, _, dz = verts[hi] - verts[lo]
            require((dx > 0) == plus and dz > 0, "diagonal sign")
            angles.append(math.atan2(dz, abs(dx)))
    field = np.array(signs).reshape(nz - 1, nx - 1)
    oppositions = np.concatenate(((field[1:, :] != field[:-1, :]).ravel(),
                                  (field[:, 1:] != field[:, :-1]).ravel()))
    return dict(nx=nx, nz=nz, layout=layout, redistribute=redistribute,
                hx=hx, hz=hz, mean_area=float(areas.mean()),
                min_area=float(areas.min()), max_area=float(areas.max()),
                area_cv=float(areas.std() / areas.mean()), face_count=len(faces),
                diag_sign_mean=statistics.mean(signs),
                mean_abs_diag_angle_deg=math.degrees(statistics.mean(angles)),
                abs_diag_angle_sd_deg=math.degrees(statistics.pstdev(angles)),
                angle_residual_deg=math.degrees(statistics.mean(angles) - math.atan2(hz, hx)),
                adjacent_diag_opposition=float(oppositions.mean()))


def rank(matrix, center_scale=False):
    a = np.array(matrix, dtype=float)
    if center_scale:
        means, spreads = a[:, 1:].mean(axis=0), a[:, 1:].std(axis=0)
        spreads[spreads < 1e-12] = 1
        a[:, 1:] = (a[:, 1:] - means) / spreads
    singular = np.linalg.svd(a, compute_uv=False)
    count = int((singular > 1e-10 * singular[0]).sum())
    return dict(shape=list(a.shape), rank=count, singular=singular.tolist(),
                full_column_condition=float(singular[0] / singular[-1])
                if count == a.shape[1] else None)


def old_geometry_row(row, mode):
    return [1, math.log(row["hx"]), math.log(row["hz"]), math.log(row["mean_area"]),
            int(row["layout"] == "single"), row["diag_sign_mean"],
            row["adjacent_diag_opposition"], row["area_cv"], int(mode == "coupled_frozen")]


def proposed_geometry_row(row):
    return [1, math.log(math.sqrt(row["hx"] * row["hz"])),
            math.log(row["hz"] / row["hx"]), row["diag_sign_mean"],
            row["adjacent_diag_opposition"], row["area_cv"], row["angle_residual_deg"]]


def modal_test(source, nx, nz, layout, redistribute):
    verts, faces, pins = mesh(source, nx, nz, layout, redistribute)
    shared = edges_with_faces(faces)
    edge_index = np.array(list(shared))
    edge_delta = verts[edge_index[:, 1]] - verts[edge_index[:, 0]]
    rest = np.linalg.norm(edge_delta, axis=1)
    triangles = np.array(faces)
    hinges = [(edge, neighbors) for edge, neighbors in shared.items() if len(neighbors) == 2]
    first, second = np.array([pair for _, pair in hinges]).T
    hinge_edges = np.array([edge for edge, _ in hinges])
    hinge_delta = verts[hinge_edges[:, 1]] - verts[hinge_edges[:, 0]]
    hinge_lengths = np.linalg.norm(hinge_delta, axis=1)
    axial_step, bend_step = .01, .05
    top = float(verts[pins[0], 2])
    crease = float(verts[(nz // 2) * nx, 2])
    crease_hinges = np.all(np.isclose(verts[hinge_edges, 2], crease, atol=1e-14, rtol=0), axis=1)
    require(int(crease_hinges.sum()) == nx - 1, "interior crease hinge count")
    vertical_edges = np.isclose(edge_delta[:, 0], 0, atol=1e-14, rtol=0)

    extended = verts.copy()
    extended[:, 2] = top + (verts[:, 2] - top) * (1 + axial_step)
    folded = verts.copy()
    below = verts[:, 2] < crease
    offset = verts[below, 2] - crease
    folded[below, 1] = -offset * math.sin(bend_step)
    folded[below, 2] = crease + offset * math.cos(bend_step)

    readout, energy, control = [], [], []
    for moved in (extended, folded):
        strains = np.linalg.norm(moved[edge_index[:, 1]] - moved[edge_index[:, 0]], axis=1) / rest - 1
        normals = np.cross(moved[triangles[:, 1]] - moved[triangles[:, 0]],
                           moved[triangles[:, 2]] - moved[triangles[:, 0]])
        normals /= np.linalg.norm(normals, axis=1)[:, None]
        angles = np.arctan2(np.linalg.norm(np.cross(normals[first], normals[second]), axis=1),
                            np.sum(normals[first] * normals[second], axis=1))
        require(float(np.max(np.abs(moved[pins] - verts[pins]))) <= 1e-14, "top pins moved")
        readout.append([float(np.average(strains[vertical_edges], weights=rest[vertical_edges]) / axial_step),
                        float(np.average(angles[crease_hinges], weights=hinge_lengths[crease_hinges]) / bend_step)])
        energy.append([float(np.dot(rest, strains ** 2)), float(np.dot(hinge_lengths, angles ** 2))])
        projected_strain = source["response"](moved, verts, nx, nz)[0]
        control.append(dict(max_edge_strain=float(np.max(np.abs(strains))),
                            max_noncrease_angle_rad=float(np.max(angles[~crease_hinges])),
                            old_projected_axial_strain=float(projected_strain)))
    require(energy[0][0] > 0 and energy[1][1] > 0, "zero modal energy")
    require(control[1]["max_edge_strain"] < 1e-13, "fold stretches an edge")
    require(control[1]["max_noncrease_angle_rad"] < 1e-13, "fold moves a noncrease hinge")
    false_strain = (crease - verts[0, 2]) * (1 - math.cos(bend_step)) / source["L"]
    require(math.isclose(control[1]["old_projected_axial_strain"], -false_strain, abs_tol=1e-14),
            "projected fold contamination")
    sensitivity = np.array(energy) / np.array([energy[0][0], energy[1][1]])
    require(np.allclose(readout, np.eye(2), atol=1e-12, rtol=0), "modal gauge contamination")
    require(np.allclose(sensitivity, np.eye(2), atol=1e-12, rtol=0), "modal energy contamination")
    return dict(readout=readout, normalized_energy_sensitivity=sensitivity.tolist(),
                paired=rank(sensitivity), axial_repeat=rank([sensitivity[0], sensitivity[0]]),
                shared_k=rank(np.sum(sensitivity, axis=1)[:, None]),
                shared_k_as_two_columns=rank(np.repeat(np.sum(sensitivity, axis=1)[:, None], 2, axis=1)),
                control=control)


def main():
    source = isolated_defs("coupon_directional.py", ("L", "W", "FRAMES", "DIAGONALS"),
                           ("fixture", "geometry_controls", "response"))
    r16 = isolated_defs("r16_target.py", ("K_VALUES", "GRIDS"))
    r15 = isolated_defs("r15_target.py", ("TARGET", "GRID"))
    frozen = isolated_defs("holdout.py", ("GRIDS", "MODES"))
    old = [(5, 5, "alternating", "inverse_axial")]
    old += [(nx, nz, layout, mode) for (nx, nz), layout, mode
            in itertools.product(r16["GRIDS"], source["DIAGONALS"], frozen["MODES"])]
    old_rows = [old_geometry_row(geometry(source, nx, nz, layout), mode)
                for nx, nz, layout, mode in old]
    old_matrix = np.array(old_rows)
    require(np.max(np.abs(old_matrix[:, 3] - old_matrix[:, 1] - old_matrix[:, 2] + math.log(2))) < 1e-14,
            "old mean area alias")
    require(np.max(np.abs(old_matrix[:, 4] - old_matrix[:, 5])) < 1e-14, "old layout/sign alias")
    require(np.max(np.abs(old_matrix[:, 6] + old_matrix[:, 5] - 1)) < 1e-14, "old connectivity alias")
    old_rank = rank(old_rows, center_scale=True)
    require(len(old) == 9 and old_rank["rank"] == 5, "old alias census")
    require(r16["K_VALUES"] == (.065, .085, .11) and r15["TARGET"] == .00022, "R16 frozen input")

    treatments = [(7, 9, "alternating", None), (9, 7, "alternating", None),
                  (13, 17, "alternating", None), (17, 13, "alternating", None),
                  (7, 9, "single", None), (7, 9, "mirror", None), (7, 9, "stripe", None),
                  (7, 9, "alternating", "x"), (7, 9, "alternating", "z")]
    old_grids = set(r16["GRIDS"]) | set(r15["GRID"]) | set(frozen["GRIDS"])
    require(all((nx, nz) not in old_grids for nx, nz, _, _ in treatments), "frozen grid reused")
    rows = [geometry(source, *treatment) for treatment in treatments]
    geometry_rows = [proposed_geometry_row(row) for row in rows]
    geometry_rank = rank(geometry_rows, center_scale=True)
    no_redistribution = rank(geometry_rows[:-2], center_scale=True)
    one_redistribution = rank(geometry_rows[:-1], center_scale=True)
    no_new_layouts = rank([x for i, x in enumerate(geometry_rows) if i not in (5, 6)], center_scale=True)
    require(geometry_rank["rank"] == 7, "paired geometry rank")
    require(no_redistribution["rank"] == 5 and one_redistribution["rank"] == 6 and
            no_new_layouts["rank"] == 6, "geometry negative controls")
    require(rows[4]["diag_sign_mean"] == -rows[5]["diag_sign_mean"] == 1 and
            rows[4]["adjacent_diag_opposition"] == rows[5]["adjacent_diag_opposition"] == 0,
            "mirrored layout pairing")
    require(rows[0]["diag_sign_mean"] == rows[6]["diag_sign_mean"] == 0 and
            rows[0]["adjacent_diag_opposition"] == 1 and rows[6]["adjacent_diag_opposition"] < 1,
            "striped layout pairing")
    require(all(math.isclose(r["mean_area"], rows[0]["mean_area"], abs_tol=1e-14)
                for r in rows[4:]), "base-pair area mean")
    ancestral_area_alias = np.column_stack((geometry_rows, [math.log(r["mean_area"]) for r in rows]))
    require(rank(ancestral_area_alias, center_scale=True)["rank"] == 7, "mean area cannot be independent")
    modal = [modal_test(source, *treatment) for treatment in treatments]
    require(all(m["paired"]["rank"] == 2 and m["axial_repeat"]["rank"] == 1
                and m["shared_k_as_two_columns"]["rank"] == 1 for m in modal),
            "paired load or rank negative")

    print(json.dumps(dict(old=list(zip(old, old_rows)), old_rank=old_rank, treatments=rows,
                          geometry_rank=geometry_rank, no_redistribution=no_redistribution,
                          one_redistribution=one_redistribution, no_new_layouts=no_new_layouts,
                          include_mean_area=rank(ancestral_area_alias, center_scale=True),
                          prescribed_amplitudes=dict(axial_strain=.01, fold_radians=.05),
                          modal=modal), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
