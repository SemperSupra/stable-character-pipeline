"""Independent read-only archive/CAS/numeric audit for public R03 #867 source-original evidence.
Does not invoke Blender, native solver, evaluator or its code; scientific HOLD preserved.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import zipfile

EXPECTED={
 16270098231:"2f4077e2bac91878057ea67dc9d9dac7f8f6e4cd15b95649f1213aaa84e0e78a",
 16270577837:"bb35e7229d54580a8a830b0ce94156264d7d3534ad8bdd9deb7bb5b76488ebd4",
 16270588686:"938a57f312c92fa54e8c2f8e01faf5503e6ac0cc959d3de9396b6d281c9db095",
 16271366386:"146c95d185cdcfd46d3808a5fe1c5d744603bd55b2299101504f70bd96474ae5",
 16271545914:"d5c4bb206b5ef9f106ee9093d7ecc4022a806449225347e2b1611045693a7ecf",
}
WITNESS_SHA="b262e0de1a623cce3b4b65fd135fa7d07178d093b7d455d5fade61a2fb873767"

def sha(blob):
 return hashlib.sha256(blob).hexdigest()

def verified_zip(path,expected):
 path=Path(path)
 raw=path.read_bytes()
 if sha(raw)!=expected:raise ValueError("ARCHIVE_SHA_MISMATCH")
 with zipfile.ZipFile(path) as z:
  names=z.namelist()
  if len(names)!=len(set(names)):raise ValueError("DUPLICATE_ZIP_MEMBER")
  if any(n.startswith("/") or ".." in Path(n).parts for n in names):raise ValueError("UNSAFE_ZIP_PATH")
  if z.testzip() is not None:raise ValueError("ARCHIVE_CRC_FAIL")
  return {"size_bytes":len(raw),"sha256":sha(raw),"crc_ok_count":len(names)}

def coord_delta(a,b):
 if len(a)!=len(b):raise ValueError("VERTEX_COUNT_DRIFT")
 return max(abs(float(x)-float(y)) for v,w in zip(a,b) for x,y in zip(v,w))

def nondominated(points):
 result={}
 for row in points:
  c=(row["triangle_samples"],row["peak_correction_speed_m_s"],row["peak_relative_edge_change"])
  if any(not math.isfinite(float(x)) or x<0 for x in c):raise ValueError("UNREASONABLE_OBJECTIVE")
  rivals=[]
  for other in points:
   if other["id"]==row["id"]:continue
   v=(other["triangle_samples"],other["peak_correction_speed_m_s"],other["peak_relative_edge_change"])
   if all(y<=x for y,x in zip(v,c)) and any(y<x for y,x in zip(v,c)):
    rivals.append(other["id"])
  result[row["id"]]=sorted(rivals)
 return result

def audit(root):
 root=Path(root)
 archive={}
 for artifact_id in sorted(EXPECTED):
  archive[str(artifact_id)]=verified_zip(root/(str(artifact_id)+".zip"),EXPECTED[artifact_id])
 with zipfile.ZipFile(root/"16270588686.zip") as z:
  raw=z.read("native_holdout.json")
  if sha(raw)!=WITNESS_SHA:raise ValueError("NATIVE_WITNESS_CAS")
  doc=json.loads(raw)
 if doc["physical_contact"]!="UNKNOWN" or doc["treatment_selected"] is not False or doc["physical_or_activity_acceptance"] is not False:
  raise ValueError("UNSUPPORTED_SCIENTIFIC_ACCEPTANCE")
 variants={v["id"]:v for v in doc["variants"]}
 if set(variants)!={"reference","rest_asymmetry","prop_delay","combined"}:raise ValueError("VARIANT_DISAGREEMENT")
 for v in variants.values():
  if len(v["rest"])!=362 or len(v["edges"])!=744 or len(v["triangles"])!=720 or len(v["poses"])!=96:raise ValueError("ORIGINAL_GEOMETRY_SHAPE")
  if [p["sample"] for p in v["poses"]]!=list(range(0,96000,1000)):raise ValueError("SOURCE_TIMELINE")
  if any(len(p["baseline"])!=362 or len(p["corrected"])!=6 or any(len(c)!=362 for c in p["corrected"]) for p in v["poses"]):raise ValueError("SOURCE_TREATMENT_SHAPE")
 r=variants["reference"];m=variants["rest_asymmetry"];d=variants["prop_delay"];c=variants["combined"]
 if coord_delta(r["rest"],d["rest"])>1e-12 or coord_delta(m["rest"],c["rest"])>1e-12:raise ValueError("REST_TRANSFORM_MISBIND")
 morph_delta=coord_delta(r["rest"],m["rest"])
 if not .01<morph_delta<.10:raise ValueError("NO_GENUINE_NATIVE_MORPHOLOGY")
 for v0,v1 in ((r,d),(m,c)):
  if coord_delta(v0["poses"][12]["baseline"],v1["poses"][12]["baseline"])>1e-12:raise ValueError("PROP_CHANGES_FACE_GEOMETRY")
 delayed=max(coord_delta(d["poses"][i]["prop_vertices"],r["poses"][max(0,i-1)]["prop_vertices"]) for i in range(96))
 both=max(coord_delta(c["poses"][i]["prop_vertices"],m["poses"][max(0,i-1)]["prop_vertices"]) for i in range(96))
 if delayed!=0 or both!=0:raise ValueError("PROP_DELAY_SOURCE_MISMATCH")
 with zipfile.ZipFile(root/"16270577837.zip") as z:
  obs=json.loads(z.read("native_holdout_observer.json"))
 if obs["witness_sha256"]!=WITNESS_SHA or obs["physical_contact"]!="UNKNOWN" or obs["physical_or_activity_acceptance"] is not False or obs["treatment_selected"] is not False:
  raise ValueError("OBSERVER_AUTHORITY_OR_CAS")
 if obs["poses_per_variant"]!=96 or obs["negative_controls"]!=3:raise ValueError("NEGATIVE_CONTROL_DRIFT")
 by={}; count=0
 expected={"reference":(756,704,4),"rest_asymmetry":(760,670,6),"prop_delay":(750,698,4),"combined":(756,666,6)}
 for v in obs["variants"]:
  id=v["id"]
  if id not in variants or len(v["objectives"])!=6 or len(v["dominance"])!=6:raise ValueError("UNEXPECTED_TREATMENT")
  ps=v["objectives"]
  dom=nondominated(ps)
  if any(sorted(x["dominated_by"])!=dom[x["id"]] for x in v["dominance"]):raise ValueError("DOMINANCE_ORACLE_MISMATCH")
  if any(x["affected_poses"]!=41 for x in ps):raise ValueError("UNSUPPORTED_POSE_COUNTS")
  baseline=v["baseline_triangle_samples"]
  best=min(x["triangle_samples"] for x in ps)
  better=sum(x["triangle_samples"]<baseline for x in ps)
  if (baseline,best,better)!=expected[id]:raise ValueError("COUNT_REPLAY_DRIFT")
  by[id]={"baseline_triangle_samples":baseline,"best_corrected_triangle_samples":best,
          "improvements_over_baseline":better,"all_treatments_still_interfere":True,
          "nondominated":[x["id"] for x in ps if not dom[x["id"]]]}
  count+=len(ps)
 if count!=24:raise ValueError("MISSING_OBJECTIVE")
 return {
  "schema":"scp.r06.independent_public_archive_custody_audit.v0",
  "source_pr":867,
  "source_head_sha":"c5ff5d5b71e22586d9f281ca73b4593400386e63",
  "source_github_run":48277963960,
  "archives":archive,"archive_sha_and_crc_passed":len(archive),
  "native_witness_sha256":WITNESS_SHA,
  "original_morph_rest_max_delta_m":morph_delta,
  "native_prop_clock_delay_replay_m":max(delayed,both),
  "pareto_rows_independently_recomputed":count,"variants":by,
  "physical_contact":"UNKNOWN","treatment_selected":False,
  "unverified":["CONTINUOUS_TIME_CONTACT","ANATOMICAL_FIDELITY","NEW_ACTIVITY_SOURCE","PHYSIOLOGICAL_BEHAVIOR","OWNER_RELEASE"]
 }

if __name__=="__main__":
 parser=argparse.ArgumentParser()
 parser.add_argument("--archives",required=True,type=Path)
 parser.add_argument("--out",required=True,type=Path)
 args=parser.parse_args()
 if args.out.exists():raise SystemExit("REFUSE_OVERWRITE")
 result=audit(args.archives)
 args.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
 print("R06_INDEPENDENT_ALL_FIVE_ARCHIVES_CAS_CRC_PASS",len(result["archives"]),"PARETO_ROWS",result["pareto_rows_independently_recomputed"])
