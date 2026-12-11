"""Cold Blender 4.5 source-original proxy intersection observation.

This does NOT decide tissue contact, seal, collision response, or biology.
It compares immutable original and separately derived disposable R19 .blend files.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SOURCE_SHA = 'c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a'
PARTS = ('R03_UpperLip', 'R03_LowerLip', 'R03_UpperTeeth', 'R03_Tongue', 'R03_Straw', 'R03_Cup', 'R03_Jaw')
PAIR_TARGETS = PARTS[1:]
FRAMES = range(1, 49)


def need(value, reason):
    if not value:
        raise RuntimeError(reason)


def geometry(ob):
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = ob.evaluated_get(deps)
    mesh = evaluated.to_mesh()
    need(mesh is not None, 'MESH_EVALUATION')
    try:
        vertices = [evaluated.matrix_world @ v.co for v in mesh.vertices]
        faces = []
        for poly in mesh.polygons:
            face = list(poly.vertices)
            for k in range(1, len(face)-1):
                faces.append([face[0], face[k], face[k+1]])
        need(len(vertices) >= 4 and len(faces) >= 4, 'BAD_GEOMETRY_BUDGET')
        need(len(vertices) <= 8192 and len(faces) <= 16384, 'GEOMETRY_RESOURCE_CAP')
        bv = BVHTree.FromPolygons(vertices, faces, all_triangles=True, epsilon=0.0)
        mins = [min(v[i] for v in vertices) for i in range(3)]
        maxs = [max(v[i] for v in vertices) for i in range(3)]
        return {
            'vertices': vertices, 'faces': faces, 'bvh': bv,
            'bbox': [mins[0], maxs[0], mins[1], maxs[1], mins[2], maxs[2]],
            'vertex_count': len(vertices), 'triangle_count': len(faces)
        }
    finally:
        evaluated.to_mesh_clear()


def min_surface_sample(a, b):
    # Vertex->surface plus reciprocal vertex->surface is a proximity lower-sample.
    # It cannot establish a full signed distance or certify nonintersection.
    minimum = float('inf')
    for first, second in ((a, b), (b, a)):
        for v in first['vertices']:
            hit = second['bvh'].find_nearest(v)
            if hit is not None:
                minimum = min(minimum, float(hit[3]))
    need(minimum != float('inf'), 'NO_NEAREST_VERTEX_SURFACE')
    return minimum


def collect(path, expected_derived):
    need(path.is_file() and path.stat().st_size < 32 * 1024 * 1024, 'BLEND_RESOURCE_BUDGET')
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    scene = bpy.context.scene
    need((scene.render.fps, scene.frame_start, scene.frame_end) == (24, 1, 48), 'ORIGINAL_SOURCE_CLOCK')
    upper = bpy.data.objects['R03_UpperLip']
    shape = upper.data.shape_keys.key_blocks
    need('Basis' in shape and 'Purse' in shape, 'SOURCE_SHAPE_KEYS')
    need(('VolumeComp_R19' in shape) == expected_derived, 'SOURCE_DERIVATION_NOT_BOUND')
    out = []
    for frame in FRAMES:
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        measures = {}
        for name in PARTS:
            o = bpy.data.objects.get(name)
            need(o is not None and o.type == 'MESH', 'MISSING_COMPONENT_' + name)
            measures[name] = geometry(o)
        lip = measures[PARTS[0]]
        pairs = []
        for name in PAIR_TARGETS:
            other = measures[name]
            intersections = lip['bvh'].overlap(other['bvh'])
            need(len(intersections) < 40000, 'TRIANGLE_PAIR_CAP')
            pairs.append({
                'other': name,
                'triangle_intersection_pairs': len(intersections),
                'sampled_min_vertex_surface_distance': min_surface_sample(lip, other),
                'target_triangle_count': lip['triangle_count'],
                'other_triangle_count': other['triangle_count']
            })
        out.append({
            'frame': frame,
            'source_sample_index': (frame - 1) * 2000,
            'purse': float(shape['Purse'].value),
            'volume_key': float(shape['VolumeComp_R19'].value) if expected_derived else None,
            'parts': {name: {'bbox': measures[name]['bbox'], 'vertex_count': measures[name]['vertex_count'],
                             'triangle_count': measures[name]['triangle_count']} for name in PARTS},
            'pairs': pairs
        })
    return out


def main():
    p = argparse.ArgumentParser()
    for key in ('original', 'derived', 'fixture', 'out'):
        p.add_argument('--' + key, required=True, type=Path)
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    need(bpy.app.version[:3] == (4, 5, 0), 'WRONG_BPY_VERSION')
    need(a.fixture.is_file() and hashlib.sha256(a.fixture.read_bytes()).hexdigest() == SOURCE_SHA, 'SOURCE_FIXTURE_ID')
    src = json.loads(a.fixture.read_text())
    need(src['rights'] == 'ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC' and src['actor'] == 'fictional_actor_a', 'SOURCE_RIGHTS_ACTOR')
    original = collect(a.original, False)
    derived = collect(a.derived, True)
    receipt = {
        'schema': 'vocal_r21_native_dynamic_proxy_contact.v0',
        'status': 'MEASURED_PROXY_BVH_ONLY',
        'source_fixture_sha256': SOURCE_SHA,
        'original_blend_sha256': hashlib.sha256(a.original.read_bytes()).hexdigest(),
        'derived_blend_sha256': hashlib.sha256(a.derived.read_bytes()).hexdigest(),
        'actor': src['actor'], 'rights': src['rights'],
        'sample_rate_hz': 48000, 'fps_num': 24, 'fps_den': 1,
        'geometry_units': 'BLENDER_WORLD_UNCALIBRATED',
        'anatomy': 'UNVERIFIED', 'material': 'UNMEASURED', 'contact': 'UNKNOWN',
        'airway_pressure_flow': 'UNMEASURED',
        'measurement_limits': ['BVH_TRIANGLE_SURFACE_OVERLAP_NOT_VOLUME_CONTAINMENT',
                               'RECIPROCAL_VERTEX_TO_SURFACE_PROXIMITY_NOT_SIGNED_CONTACT'],
        'parts': list(PARTS), 'pairs': list(PAIR_TARGETS),
        'original': original, 'derived': derived
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open('x') as out:
        json.dump(receipt, out, separators=(',', ':'), allow_nan=False)
        out.write('\n')
    print('R21_A_COLD_NATIVE_BVH_MEASURED', 48, len(PAIR_TARGETS),
          hashlib.sha256(a.out.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
