"""R2: all GNM Body identity joint effects, independent distance oracle."""
import hashlib,json,pathlib,sys,time,resource
import numpy as np
from gnm.shape import gnm_numpy

def require(test,label):
    if not test: raise RuntimeError(label)
def run(path,receipt):
    start=time.monotonic()
    require(hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()=="262c7a3ff1a3b28926b3b251324a58c465eace7a8d1950c9da28f41db3556353","R1 model mismatch")
    g=gnm_numpy.GNM.from_custom_file(path)
    names=list(g.identity_names); joints=list(g.joint_names)
    parents=np.asarray(g.joint_parent_indices,dtype=int)
    require(len(names)==352 and len(joints)==64 and len(set(names))==352 and len(set(joints))==64,"dimensions")
    skeletal={k:joints.index(n.removeprefix("skel_")) for k,n in enumerate(names) if n.startswith("skel_")}
    require(len(skeletal)==61 and len(set(skeletal.values()))==61 and all(j>0 and 0<=parents[j]<64 for j in skeletal.values()),"bijection")
    surface=[k for k in range(352) if k not in skeletal]
    keep=[j for j,n in enumerate(joints) if n not in ("left_eye","right_eye")]
    z=np.zeros(352,np.float32)
    baseline=np.asarray(g.joint_positions_bind_pose(z),dtype=np.float64)
    def lens(a):
        return np.linalg.norm(a[...,1:,:]-a[...,parents[1:],:],axis=-1)
    base=lens(baseline)
    require(np.isfinite(baseline).all() and np.all(base>1e-8),"nondegenerate bind bones")
    out={"status":"RUNNING","scope":"bind_joint_geometry_not_anatomical_truth","surface_modes":len(surface),"skeletal_modes":len(skeletal),"checks":[]}
    def save():pathlib.Path(receipt).write_text(json.dumps(out,indent=2,allow_nan=False))
    save()
    # all surface/part identity modes, both positive and negative one-sigma.
    for scale in (-1.,1.):
        x=np.zeros((len(surface),352),np.float32);x[np.arange(len(surface)),surface]=scale
        p=np.asarray(g.joint_positions_bind_pose(x),dtype=np.float64)
        require(p.shape==(291,64,3) and np.isfinite(p).all(),"surface batch shape/finite")
        err=np.linalg.norm((p-baseline)[:,keep,:],axis=-1).max(axis=1)
        out["checks"].append({"kind":"surface","scale":scale,"max_non_eye_delta_m":float(err.max()),"count_over_1um":int(np.count_nonzero(err>1e-6))})
        save();require(err.max()<=1e-6,"surface mode moves non-eye joint")
    # Independent distances between named child / parent joints, no upstream length API.
    for scale in (-.05,.05):
        ks=list(skeletal)
        x=np.zeros((61,352),np.float32);x[np.arange(61),ks]=scale
        p=np.asarray(g.joint_positions_bind_pose(x),dtype=np.float64)
        require(p.shape==(61,64,3) and np.isfinite(p).all(),"skeletal batch shape/finite")
        ratios=lens(p)/base
        target=np.array([skeletal[k]-1 for k in ks])
        err=np.abs(ratios[np.arange(61),target]-(1+scale))
        off=np.abs(ratios-1)
        off[np.arange(61),target]=0
        # Eye lengths can co-adapt; report all and restricted to other anatomical bones.
        non_eye_bones=[j-1 for j in keep if j>0]
        worst=int(np.argmax(err))
        out["checks"].append({"kind":"skeletal","scale":scale,"target_ratio_max_error":float(err.max()),"target_count_over_1e_4":int(np.count_nonzero(err>1e-4)),"worst_mode":names[ks[worst]],"off_target_ratio_max_all":float(off.max()),"off_target_ratio_max_non_eye":float(off[:,non_eye_bones].max()),"target_ratios":[{"mode":names[k],"actual":float(ratios[i,target[i]])} for i,k in enumerate(ks)]})
        save();require(err.max()<=1e-4,"target length ratio")
        # Hard negative: intentionally assign left knee outcome to right knee. The mismatch must be detected.
        k=names.index("skel_left_knee");row=ks.index(k); wrong=joints.index("right_knee")-1
        wrong_error=float(abs(ratios[row,wrong]-(1+scale)))
        out["checks"].append({"kind":"swapped_side_control","scale":scale,"wrong_side_ratio":float(ratios[row,wrong]),"wrong_side_error":wrong_error})
        save();require(wrong_error>1e-4,"swapped-side false admission")
    out.update(status="PASS_NARROW",elapsed_seconds=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save()
if __name__=="__main__":run(sys.argv[1],sys.argv[2])
