#!/usr/bin/env python3
"""Independent source-index/position degeneracy census for Écorché GLB.

Pure standard-library, exact source Git hash, no donor binary distribution.
Diagnoses Blender imported-face discrepancy without changing threshold.
"""
import argparse
import hashlib
import json
import math
import struct
from collections import Counter
from pathlib import Path

SHA="4360e0abeed7892e2585f257857b6d2d040af85d"
TYPES={5120:"b",5121:"B",5122:"h",5123:"H",5125:"I",5126:"f"}

def need(ok,message):
    if not ok: raise RuntimeError(message)

def blobhash(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\x00"+b).hexdigest()

def reader(raw,doc,binstart):
    views=doc.get("bufferViews",[])
    accessors=doc.get("accessors",[])
    def read(index):
        a=accessors[index]
        need("sparse" not in a,"unsupported sparse GLB accessor")
        view=views[a["bufferView"]]
        need(view.get("buffer",0)==0,"unexpected external GLB buffer")
        t=a["type"]
        width={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}.get(t,0)
        need(width>0,"invalid accessor type")
        kind=TYPES.get(a["componentType"])
        need(kind is not None,"unsupported accessor component type")
        fmt="<"+kind*width
        size=struct.calcsize(fmt)
        stride=view.get("byteStride",size)
        need(stride>=size,"invalid accessor stride")
        start=binstart+view.get("byteOffset",0)+a.get("byteOffset",0)
        n=a["count"]
        need(n>=0 and start+(n-1)*stride+size<=len(raw),
             "accessor extends outside original GLB")
        return [struct.unpack_from(fmt,raw,start+i*stride) for i in range(n)]
    return read

def is_degenerate_triangle(p,q,r):
    a=tuple(q[i]-p[i] for i in range(3))
    b=tuple(r[i]-p[i] for i in range(3))
    cross=(a[1]*b[2]-a[2]*b[1],
           a[2]*b[0]-a[0]*b[2],
           a[0]*b[1]-a[1]*b[0])
    return all(v==0 for v in cross)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True)
    args=parser.parse_args()
    raw=Path(args.source).read_bytes()
    need(blobhash(raw)==SHA,"GLB source hash mismatch")
    magic,version,total=struct.unpack_from("<4sII",raw,0)
    need(magic==b"glTF" and version==2 and total==len(raw),"invalid GLB")
    jlen,jtype=struct.unpack_from("<I4s",raw,12)
    need(jtype==b"JSON","missing JSON chunk")
    doc=json.loads(raw[20:20+jlen].decode().rstrip(" \x00"))
    offset=20+jlen
    nbytes,kind=struct.unpack_from("<I4s",raw,offset)
    need(kind==b"BIN\x00","missing GLB BIN chunk")
    binstart=offset+8
    need(binstart+nbytes<=len(raw),"BIN bounds invalid")
    read=reader(raw,doc,binstart)
    total=0;bad_index=0;bad_position=0;bad_area=0;other_modes=Counter()
    duplicate_index_faces=0
    duplicate_pos_faces=0
    reversed_orientation_duplicates=0
    unique_source_meshes=0
    for m in doc.get("meshes",[]):
        for primitive in m.get("primitives",[]):
            mode=primitive.get("mode",4)
            if mode!=4:
                other_modes[mode]+=1
                continue
            unique_source_meshes+=1
            pos=read(primitive["attributes"]["POSITION"])
            idx=read(primitive["indices"])
            indices=[z[0] for z in idx]
            seen_index_faces=set()
            seen_pos_faces={}
            need(len(indices)%3==0,"index stream not triangles")
            need(all(0<=i<len(pos) for i in indices),"invalid vertex index")
            for k in range(0,len(indices),3):
                total+=1
                a,b,c=indices[k:k+3]
                if len({a,b,c})<3:
                    bad_index+=1
                elif pos[a]==pos[b] or pos[a]==pos[c] or pos[b]==pos[c]:
                    bad_position+=1
                elif is_degenerate_triangle(pos[a],pos[b],pos[c]):
                    bad_area+=1
                else:
                    index_face=tuple(sorted((a,b,c)))
                    if index_face in seen_index_faces:
                        duplicate_index_faces+=1
                    seen_index_faces.add(index_face)
                    posface=tuple(sorted((pos[a],pos[b],pos[c])))
                    orientation=(pos[a],pos[b],pos[c])
                    rotations=(orientation,orientation[1:]+orientation[:1],
                               orientation[2:]+orientation[:2])
                    oriented=min(rotations)
                    if posface in seen_pos_faces:
                        duplicate_pos_faces+=1
                        if seen_pos_faces[posface]!=oriented:
                            reversed_orientation_duplicates+=1
                    else:
                        seen_pos_faces[posface]=oriented
    need(total==984688,"unexpected original GLB triangle count")
    source_degenerate=bad_index+bad_position+bad_area
    # Observe, do not auto-waive source-to-Blender diff even if the
    # geometric category happens to explain it. Underlying positions
    # may be quantized, import may weld/change polygon representation.
    output={
      "scope":"read-only original donor glTF2 degenerate triangle diagnostic, not native Blender fidelity acceptance",
      "source_sha256":hashlib.sha256(raw).hexdigest(),
      "mesh_primitives_examined":unique_source_meshes,
      "source_triangles_total":total,
      "degenerate_repeated_indices":bad_index,
      "degenerate_duplicate_positions":bad_position,
      "degenerate_exact_collinear_positions":bad_area,
      "total_exact_degenerate_triangles":source_degenerate,
      "nondegenerate_source_triangles":total-source_degenerate,
      "duplicate_unordered_index_faces":duplicate_index_faces,
      "duplicate_unordered_position_faces_non_degenerate":duplicate_pos_faces,
      "different_orientation_duplicates":reversed_orientation_duplicates,
      "unique_non_degenerate_position_faces":total-source_degenerate-duplicate_pos_faces,
      "all_explained_by_degeneracy_and_duplicate_positions":source_degenerate+duplicate_pos_faces==total-981126,
      "observed_blender_polygon_count_previous_run":981126,
      "source_minus_blender_polygons":total-981126,
      "possible_explanation_matches_blender_difference":source_degenerate==total-981126,
      "other_primitive_modes":dict(other_modes),
      "blender_face_equivalence_gate":"HOLD_UNTIL_NATIVE_TRIANGULATION_READBACK",
      "rights":"CC BY-SA 4.0, ephemeral source-only"
    }
    print("R014_TOPOLOGY_DIAGNOSTIC_BEGIN")
    print(json.dumps(output,sort_keys=True,allow_nan=False))
    print("R014_TOPOLOGY_DIAGNOSTIC_END")

if __name__=="__main__":
    main()
