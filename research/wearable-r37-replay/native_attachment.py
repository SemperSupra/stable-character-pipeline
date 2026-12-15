"""Blender observer for the original moving support fixture. No pass/fail labels."""
import json
import math
from pathlib import Path
import sys

import bpy


def mesh(name, points, faces=(), parent=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    return obj


def snapshot(obj, graph):
    obj = obj.evaluated_get(graph)
    data = obj.to_mesh()
    try:
        return dict(xyz_m=[list(obj.matrix_world @ v.co) for v in data.vertices],
                    triangles=[list(p.vertices) for p in data.polygons])
    finally:
        obj.to_mesh_clear()


def capture():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 72
    scene.render.fps, scene.render.fps_base = 24, 1
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1
    # Analytic sphere described by six evaluated signed poles, no polygon proxy.
    poles = [(x, 0, 0) for x in (.1, -.1)] + [(0, y, 0) for y in (.1, -.1)] + [
        (0, 0, z) for z in (.1, -.1)]
    body = mesh('SpherePoles', poles)
    points = [(x, y, .102) for y in (-.10, -.04, .02, .08) for x in (-.08, -.02, .04, .10)]
    faces = []
    for i in (0, 1, 2, 4, 5, 6, 8, 9, 10):
        faces.extend([(i, i+1, i+5), (i, i+5, i+4)])
    layers = {key: mesh(key, points, faces, body) for key in ('intact', 'lift', 'dent')}
    for frame in range(1, 73):
        phase = math.tau * (frame-1) / 72
        body.location = (.04*math.sin(phase), .02*math.cos(phase), .8)
        body.rotation_euler.y = .3*math.sin(phase)
        body.keyframe_insert('location', frame=frame)
        body.keyframe_insert('rotation_euler', frame=frame)
    for frame, height in ((24, 0.), (25, .012), (26, 0.)):
        layers['lift'].location.z = height
        layers['lift'].keyframe_insert('location', frame=frame)
    dent = layers['dent']
    dent.shape_key_add(name='Basis')
    key = dent.shape_key_add(name='Inward')
    for i in (5, 6, 9, 10):
        key.data[i].co.z -= .003
    for frame, value in ((36, 0.), (37, 1.), (38, 0.)):
        key.value = value
        key.keyframe_insert('value', frame=frame)
    frames = []
    for frame in range(1, 73):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        frames.append(dict(frame=scene.frame_current,
                           time_s=(scene.frame_current_final-1)*scene.render.fps_base/scene.render.fps,
                           support=snapshot(body, graph),
                           layers={k: snapshot(o, graph) for k, o in layers.items()}))
    return dict(schema='moving-layer/v1', blender=list(bpy.app.version),
                fps=scene.render.fps/scene.render.fps_base, frames=frames)


if __name__ == '__main__':
    dest, = sys.argv[sys.argv.index('--')+1:]
    with Path(dest).open('x') as out:
        json.dump(capture(), out, sort_keys=True, allow_nan=False, separators=(',', ':'))
