"""R7: original synthetic independent channel-clock groups, not separate actors/actions."""
import json
import math
from pathlib import Path
import struct
import sys
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import portable_roundtrip as r6

require = r6.require
EPS = r6.EPS
# R6 source witness uses 320 ticks/frame over frames 1..21.
# Scene ticks advance in multiples of five so 4/5 right-track mapping is exact.
SCENE_TICKS = range(0, 29 * r6.PER_FRAME + 1, 5)
SHIFT = r6.PER_FRAME * 4
RIGHT_DELAY = r6.PER_FRAME

def source_tick(side, scene_tick, delayed=False):
    if side == "left":
        return max(0, min(r6.TICKS - 1, scene_tick))
    elapsed = scene_tick - SHIFT - (RIGHT_DELAY if delayed else 0)
    require(elapsed % 5 == 0, "nonintegral test grid")
    return max(0, min(r6.TICKS - 1, elapsed * 4 // 5))

def build(root, delayed):
    src = root / "native-aligned.glb"
    witness = json.loads(src.with_suffix(".json").read_text())
    require(witness["glb"] == r6.hash_file(src), "unbound R6 aligned source")
    doc, old = r6.parse_glb(src)
    before = [r6.accessor(doc, old, i) for i in range(len(doc["accessors"]))]
    binary = bytearray(old)
    require(len(binary) % 4 == 0, "unaligned buffer")
    require(len(doc["animations"]) == 1, "unexpected clip count")
    animation = doc["animations"][0]
    nodes = doc["nodes"]
    expected = list(before)
    clocks = {}
    seen = set()
    for channel in animation["channels"]:
        target = channel["target"]
        name = nodes[target["node"]].get("name")
        sampler = animation["samplers"][channel["sampler"]]
        values = before[sampler["output"]]
        if name not in r6.BONES:
            require(all(v == values[0] for v in values), "non-bone animated channel")
            continue
        times0 = before[sampler["input"]]
        r6.emit("r7_channel",bone=name,path=target["path"],count=len(times0),
                start=times0[0][0],end=times0[-1][0],constant=all(v == values[0] for v in values))
        if target["path"] != "rotation":
            require(all(v == values[0] for v in values), "varying nonrotation not admitted")
            continue
        seen.add(name)
        if not name.startswith("right_"):
            continue
        old_idx = sampler["input"]
        if old_idx not in clocks:
            times = before[old_idx]
            require(len(times) >= 3 and abs(times[0][0] - 1/24) < 1e-6
                    and abs(times[-1][0] - 21/24) < 1e-6, "source epoch mismatch")
            start = (6 if delayed else 5) / 24
            payload = b"".join(struct.pack("<f", start + (t[0] - 1/24) * 1.25)
                               for t in times)
            rows = list(struct.iter_unpack("<f", payload))
            require(all(a[0] < b[0] for a,b in zip(rows, rows[1:])), "clock order")
            vid = len(doc["bufferViews"])
            doc["bufferViews"].append({"buffer":0, "byteOffset":len(binary),
                                       "byteLength":len(payload)})
            binary.extend(payload)
            idx = len(doc["accessors"])
            doc["accessors"].append({"bufferView":vid, "componentType":5126,
                                      "count":len(rows), "type":"SCALAR",
                                      "min":[rows[0][0]],"max":[rows[-1][0]]})
            expected.append(rows)
            clocks[old_idx] = idx
        clone = dict(sampler, input=clocks[old_idx])
        channel["sampler"] = len(animation["samplers"])
        animation["samplers"].append(clone)
    require(seen == set(r6.BONES) and clocks, "incomplete independent rotations")
    doc["buffers"][0]["byteLength"] = len(binary)
    name = "r7-shift-right" if delayed else "r7-stagger"
    path = root / (name + ".glb")
    r6.write_glb(path, doc, binary)
    actual, raw = r6.parse_glb(path)
    require([r6.accessor(actual, raw, i) for i in range(len(expected))] == expected,
            "non-time accessor changed or incorrect appended clock")
    for ch in actual["animations"][0]["channels"]:
        n = nodes[ch["target"]["node"]].get("name")
        sm = actual["animations"][0]["samplers"][ch["sampler"]]
        require((sm["input"] >= len(before)) == (n in r6.BONES and n.startswith("right_") and ch["target"]["path"]=="rotation"),
                "wrong channel clock assignment")
    r6.emit("r7_build", cell=name, glb=r6.hash_file(path), source=r6.hash_file(src),
            preserved_accessors=len(before), appended_clocks=len(clocks))

def replay(root, delayed):
    name = "r7-shift-right" if delayed else "r7-stagger"
    path = root / (name + ".glb")
    source = root / "native-24.glb"
    ref = json.loads(source.with_suffix(".json").read_text())
    require(ref["glb"] == r6.hash_file(source), "unbound trajectory")
    require(set(ref["samples"]) == {str(i) for i in range(r6.TICKS)}, "incomplete trajectory")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 24
    require("FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path)), "native import failure")
    rigs = [o for o in scene.objects if o.type == "ARMATURE"]
    require(len(rigs) == 1 and rigs[0].animation_data and rigs[0].animation_data.action,
            "active fixture action absent")
    left, right, own = [], [], []
    for tick in SCENE_TICKS:
        scene.frame_set(1 + tick//r6.PER_FRAME, subframe=(tick%r6.PER_FRAME)/r6.PER_FRAME)
        bpy.context.view_layer.update()
        for side, dst in (("left",left),("right",right)):
            points = r6.point_cloud(side)
            require(all(math.isfinite(x) for p in points for x in p), "nonfinite geometry")
            wanted = ref["samples"][str(source_tick(side,tick))][side]
            dst.append(r6.cloud_delta(wanted, points))
            if side == "right":
                shifted = ref["samples"][str(source_tick(side,tick,delayed))][side]
                own.append(r6.cloud_delta(shifted, points))
    require(len(left) == len(right) == len(own) == 1857, "sample coverage")
    for offset in range(0,len(left),120):
        r6.emit("r7_block",cell=name,offset=offset,
                left=left[offset:offset+120],right=right[offset:offset+120],
                treatment_right=own[offset:offset+120])
    result = dict(cell=name,glb=r6.hash_file(path),n=len(left),left_max=max(left),
                  right_max=max(right),treatment_right_max=max(own),
                  right_over=sum(x>=EPS for x in right))
    r6.emit("r7_result",**result)
    path.with_suffix(".result").write_text(json.dumps(result,allow_nan=False))
    require(max(left)<EPS and max(own)<EPS, "independent treatment motion mismatch")
    if delayed:
        require(max(right)>.001 and sum(x>=EPS for x in right)>100, "shift negative missed")
    else:
        require(max(right)<EPS, "stagger mismatch")

if __name__ == "__main__":
    require(tuple(bpy.app.version)==(5,2,5),"unadmitted Blender version")
    phase,directory=sys.argv[sys.argv.index("--")+1:]
    root=Path(directory)
    require(phase in ("build","positive","negative"),"unknown phase")
    if phase=="build":
        for delayed in (False,True):
            build(root,delayed)
    else:
        replay(root,phase=="negative")

