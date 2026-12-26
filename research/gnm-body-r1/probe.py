"""GNM R1 native CPU experiment; hash-bound provider bytes; no model output upload."""
import hashlib, json, pathlib, sys, time, resource
import numpy as np
from gnm.shape import gnm_numpy
from contract import check_request

def check(ok,label):
    if not ok: raise RuntimeError(label)
def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def maxnorm(a):
    return float(np.max(np.linalg.norm(a,axis=-1)))
def run(model_file,receipt):
    t=time.monotonic()
    g=gnm_numpy.GNM.from_custom_file(model_file)
    names=list(g.identity_names); joints=list(g.joint_names)
    skeletal=[i for i,n in enumerate(names) if n.startswith("skel_")]
    body=[i for i,n in enumerate(names) if n.startswith("body_")]
    check((g.identity_dim,g.expression_dim,g.num_joints)==(352,383,64),"published dimensions")
    check(len(skeletal)==61 and len(body)==100,"identity partition")
    check(len(set(names))==352 and len(set(joints))==64,"unique names")
    i0=np.zeros(352,np.float32); e0=np.zeros(383,np.float32); r0=np.zeros((64,3),np.float32); t0=np.zeros(3,np.float32)
    check_request(i0.tolist(),e0.tolist(),r0.ravel().tolist(),t0.tolist(),skeletal)
    f=np.array(g.triangles)
    check(f.shape==(74000,3) and np.issubdtype(f.dtype,np.integer) and f.min()>=0 and f.max()<37105,"topology")
    check(not np.any((f[:,0]==f[:,1])|(f[:,1]==f[:,2])|(f[:,0]==f[:,2])),"face repeated index")
    def evaluate(i,r=r0,t=t0):
        v=np.asarray(g(identity=i,expression=e0,rotations=r,translation=t))
        check(v.shape==(37105,3) and np.isfinite(v).all(),"finite mesh")
        return v
    v0=evaluate(i0); j0=np.asarray(g.joint_positions_bind_pose(i0))
    check(j0.shape==(64,3) and np.isfinite(j0).all(),"finite joint array")
    check(maxnorm(evaluate(i0)-v0)<=1e-6,"repeatability <=1um")
    out={"status":"RUNNING","scope":"surface_geometry_only","topology_sha256":digest(f),"neutral_sha256":digest(v0),"neutral_extent_m":np.ptp(v0,axis=0).tolist(),"experiments":[]}
    def save(): pathlib.Path(receipt).write_text(json.dumps(out,indent=2,allow_nan=False))
    save()
    non_eye=[i for i,n in enumerate(joints) if n not in ("left_eye","right_eye")]
    for value in [-1.,1.]:
        i=i0.copy();i[body[0]]=value
        v=evaluate(i);j=np.asarray(g.joint_positions_bind_pose(i))
        m=maxnorm(v-v0); d=maxnorm((j-j0)[non_eye])
        out["experiments"].append({"type":"body","coefficient":value,"mesh_delta_m":m,"non_eye_joint_delta_m":d,"mesh_sha256":digest(v)});save()
        check(m>1e-5 and d<=1e-6,"surface edit not skeletal edit")
    for value in [-.05,.05]:
        i=i0.copy()
        for name in ("skel_left_knee","skel_right_knee"):i[names.index(name)]=value
        v=evaluate(i);j=np.asarray(g.joint_positions_bind_pose(i))
        ratios=[]
        for side in ("left","right"):
            a,b=joints.index(side+"_leg"),joints.index(side+"_knee")
            ratios.append(float(np.linalg.norm(j[b]-j[a])/np.linalg.norm(j0[b]-j0[a])))
        out["experiments"].append({"type":"bilateral_thigh","coefficient":value,"length_ratios":ratios,"mesh_delta_m":maxnorm(v-v0),"mesh_sha256":digest(v)});save()
        check(all(abs(x-(1+value))<=1e-4 for x in ratios),"skeletal axial ratio")
    for angle in [-.25,.25,1.2]:
        r=r0.copy();r[joints.index("left_knee"),0]=angle
        v=evaluate(i0,r)
        out["experiments"].append({"type":"pose","angle_rad":angle,"mesh_delta_m":maxnorm(v-v0),"mesh_sha256":digest(v)});save()
        check(maxnorm(v-v0)>1e-5,"pose response")
    shift=np.array([.1,-.2,.3],np.float32)
    error=maxnorm(evaluate(i0,t=shift)-v0-shift)
    out["translation_max_error_m"]=error;save()
    check(error<1e-5,"translation equivariance")
    # Static GLB, not rigged export. Verify mesh counts and bounds after import.
    import trimesh
    p=pathlib.Path(receipt).with_suffix(".glb")
    trimesh.Trimesh(vertices=v0,faces=f,process=False).export(p)
    loaded=trimesh.load(p,force="mesh",process=False)
    check(len(loaded.vertices)==37105 and len(loaded.faces)==74000,"static GLB counts")
    err=float(np.max(np.abs(loaded.bounds-np.stack([v0.min(axis=0),v0.max(axis=0)]))))
    out["static_glb"]={"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"bounds_error_m":err};save()
    check(err<1e-6,"static GLB bounds");p.unlink()
    out.update(status="PASS_NARROW",elapsed_seconds=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save()

if __name__=="__main__":
    run(sys.argv[1],sys.argv[2])
