#!/usr/bin/env python3
"""Native noncoplanar original sewing with fixed outer-edge anchors."""
import math,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from screen import fresh,grid,mesh_object,cloth,eval_points,structural_edges,observe,need

def fixture(n,angle):
    theta=math.radians(angle);width=.18;span=width*math.cos(theta);rise=width*math.sin(theta);half_gap=.02
    a,fa=grid(n,-span-half_gap,-half_gap,-.12,.12,.25,0)
    b,fb=grid(n,half_gap,span+half_gap,-.12,.12,.25,n*n)
    a=[(x,y,z+rise*(x+span+half_gap)/span) for x,y,z in a]
    b=[(x,y,z+rise*(span+half_gap-x)/span) for x,y,z in b]
    v=a+b;faces=fa+fb
    pairs=[(j*n+n-1,n*n+j*n) for j in range(n)]
    pins=[j*n for j in range(n)]+[n*n+j*n+n-1 for j in range(n)]
    return v,faces,pairs,pins

def validate_pair(v,pairs,n):
    need(len(pairs)==n and len(set(a for a,b in pairs))==n and len(set(b for a,b in pairs))==n,"seam identity")
    need(all(a%n==n-1 and b>=n*n and (b-n*n)%n==0 and a<n*n for a,b in pairs),"wrong seam column")
    need(all(abs(v[a][1]-v[b][1])<1e-10 and abs(v[a][2]-v[b][2])<1e-10 for a,b in pairs),"wrong corresponding endpoint")

def run(n,angle,enabled):
    s=fresh((0,0,0),60);v,f,pairs,pins=fixture(n,angle)
    validate_pair(v,pairs,n)
    bad=list(zip([a for a,b in pairs],[b for a,b in pairs][::-1]))
    try:validate_pair(v,bad,n)
    except RuntimeError:negative=True
    else:raise RuntimeError("reversed seam pairing passed")
    o=mesh_object("OriginalPinnedNoncoplanarSewing",v,f,pairs)
    links=structural_edges(f)
    native={tuple(sorted(e.vertices)) for e in o.data.edges}
    need(native-set(links)==set(pairs),"native loose edge identity")
    vg=o.vertex_groups.new(name="ExactOuterPins");vg.add(pins,1.,"REPLACE")
    mod=cloth(o,10,enabled,20.,False,60)
    mod.settings.vertex_group_mass=vg.name
    need(mod.settings.vertex_group_mass==vg.name,"native pin group binding")
    need(all(abs(vg.weight(i)-1.)<1e-8 for i in pins),"native pin weights")
    rows=[];max_pin=0.;peak_strain=0.;peak_displacement=0.
    free=set(range(len(v)))-set(pins)
    for i in range(1,61):
        s.frame_set(i);bpy.context.view_layer.update();p=eval_points(o)
        row=observe(p,v,links,pairs)
        pin=max(math.dist(p[j],v[j]) for j in pins)
        free_disp=max(math.dist(p[j],v[j]) for j in free)
        # Observe pin and free-vertex displacement separately.
        row.update(pin_drift_m=pin,max_free_displacement_m=free_disp)
        max_pin=max(max_pin,pin);peak_strain=max(peak_strain,row["max_abs_edge_strain"]);peak_displacement=max(peak_displacement,free_disp)
        if i in (1,5,10,20,40,60):rows.append(dict(frame=i,**row))
    need(abs(rows[0]["mean_seam_gap_m"]-.04)<1e-6,"initial gap")
    return dict(n=n,angle_deg=angle,sewing=enabled,pin_count=len(pins),seam_count=len(pairs),reversed_pair_rejected=negative,
        max_pin_drift_m=max_pin,peak_edge_strain=peak_strain,peak_free_displacement_m=peak_displacement,rows=rows,final=rows[-1])

def main():
    rows=[];contrasts=[]
    for n in (5,8):
        for angle in (30,50):
            off=run(n,angle,False);on=run(n,angle,True);rows.extend((off,on))
            a,b=off["final"],on["final"]
            stable=abs(a["mean_seam_gap_m"]-.04)<.001 and off["peak_free_displacement_m"]<.001
            pinned=max(off["max_pin_drift_m"],on["max_pin_drift_m"])<=1e-5
            closes=b["mean_seam_gap_m"]<.01 and b["max_seam_gap_m"]<.02 and b["max_free_displacement_m"]>.005
            contrasts.append(dict(n=n,angle_deg=angle,off_final_gap_m=a["mean_seam_gap_m"],on_final_gap_m=b["mean_seam_gap_m"],
              on_max_gap_m=b["max_seam_gap_m"],on_peak_strain=on["peak_edge_strain"],on_peak_free_displacement_m=on["peak_free_displacement_m"],
              max_pin_drift_m=max(off["max_pin_drift_m"],on["max_pin_drift_m"]),off_stable=stable,pins_preserved=pinned,closes=closes,
              qualified=stable and pinned and closes))
    print("PINNED_SEW_RECEIPT_BEGIN")
    print(json.dumps({"scope":"actual Blender noncoplanar pinned original sewing, no gravity, body or contact","blender":bpy.app.version_string,
      "cases":rows,"contrasts":contrasts,"qualified_contrasts":sum(c["qualified"] for c in contrasts)},sort_keys=True,allow_nan=False))
    print("PINNED_SEW_RECEIPT_END")
if __name__=="__main__":main()
