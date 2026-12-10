"""Capture stable source IDs on a small original evaluated surface in Blender."""

import argparse
import json
from pathlib import Path
import sys

import bpy


VERTICES = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
FACES = [(0, 1, 2), (0, 2, 3)]
POINT_IDS = [110, 231, 387, 492]
REGIONS = ["toe_outer", "toe_inner"]
ID_LAYER = "source_vertex_id"


def mesh_object(name, order, ids, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([VERTICES[i] for i in order], [], faces)
    mesh.update()
    if ids is not None:
        attribute = mesh.attributes.new(ID_LAYER, "INT", "POINT")
        attribute.data.foreach_set("value", ids)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def evaluated_patch(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
    try:
        attribute = mesh.attributes.get(ID_LAYER)
        point_ids = None if attribute is None else [item.value for item in attribute.data]
        if attribute is not None and (attribute.domain, attribute.data_type) != ("POINT", "INT"):
            raise RuntimeError("unexpected evaluated source ID attribute schema")
        if [v.index for v in mesh.vertices] != list(range(len(VERTICES))):
            raise RuntimeError("unexpected evaluated vertex enumeration")
        return {
            "vertices": [dict(zip("XYZ", list(evaluated.matrix_world @ v.co), strict=True))
                         for v in mesh.vertices],
            "triangles": [list(poly.vertices) for poly in mesh.polygons],
            "regions": REGIONS,
            "ids": point_ids,
        }
    finally:
        evaluated.to_mesh_clear()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    nominal = range(len(VERTICES))
    permuted = [0, 3, 2, 1]
    base = mesh_object("reference", nominal, POINT_IDS, FACES)
    deformed = mesh_object("deformed", nominal, POINT_IDS, FACES)
    deformed.shape_key_add(name="Basis")
    flexed = deformed.shape_key_add(name="Flex")
    flexed.data[1].co.z = 0.125
    flexed.value = 1
    cases = {
        "reference": base,
        "deformation": deformed,
        "remapped_source_order": mesh_object("remapped", permuted, [POINT_IDS[i] for i in permuted], FACES),
        "missing_ids": mesh_object("missing", nominal, None, FACES),
        "duplicate_ids": mesh_object("duplicate", nominal, [110, 231, 231, 492], FACES),
        "face_order": mesh_object("face_order", nominal, POINT_IDS, list(reversed(FACES))),
    }
    bpy.context.view_layer.update()
    result = {name: evaluated_patch(obj) for name, obj in cases.items()}
    if result["reference"]["vertices"] == result["deformation"]["vertices"]:
        raise RuntimeError("shape-key control did not deform evaluated geometry")
    args.out.write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
