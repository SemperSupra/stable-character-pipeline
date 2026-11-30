"""Independent pure-Python geometry falsifier for original analytic R03 contact case.
Does not call producer Go functions or use models/real media.
"""
import hashlib, json, math, sys
from pathlib import Path
source=Path(sys.argv[1]); receipt=Path(sys.argv[2])
p=json.loads(source.read_text());r=json.loads(receipt.read_text())
assert p["schema"]=="scp.synthetic_face_contact_probe.v0"
assert p["source_sha256"]==hashlib.sha256(b"fictional-r03-contact-analytic-fixture-v1\n").hexdigest()
assert r["source_sha256"]==p["source_sha256"]
assert r["input_sha256"]==hashlib.sha256(source.read_bytes()).hexdigest()
assert p["rights"]=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
assert p["clock_hz"]==48000 and p["duration_samples"]==96000
assert r["verdict"]=="HARD_RED"
assert r["candidate_decision"]=="NOT_ACCEPTED_OTHER_CONTACTS_UNCHECKED"
assert len(p["probes"])==4
assert len(r["baseline_findings"])==1
assert len(r["candidate_repairs"])==1
assert len(r["counterfactual_findings"])==0
q=p["probes"][0];f=r["baseline_findings"][0];candidate=r["candidate_repairs"][0]
assert q["id"]==f["probe_id"]==candidate["probe_id"]=="straw_gap"
def d(a,b):
 return math.sqrt(sum((a[i]-b[i])**2 for i in ("x","y","z")))
def gap(a,b,r1,r2):return d(a,b)-r1-r2
g=gap(q["a"],q["b"],q["radius_a_m"],q["radius_b_m"])
assert g>q["tolerance_m"] and abs(f["signed_gap_m"]-g)<1e-12
assert f["code"]=="EXPECTED_CONTACT_GAP" and f["severity"]=="HARD_RED"
newgap=gap(q["a"],candidate["proposed_b"],q["radius_a_m"],q["radius_b_m"])
assert abs(newgap)<1e-12 and abs(candidate["movement_m"]-.015)<1e-12
assert all(probe["source"]=="reference_geometry" for probe in p["probes"])
print("R03_INDEPENDENT_ANALYTIC_CONTACT_CRITIC_PASS",len(p["probes"]),"proposals",len(r["candidate_repairs"]))
