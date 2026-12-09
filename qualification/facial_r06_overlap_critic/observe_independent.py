"""Independent stdlib oracle for R06 original-synthetic concurrent activity constraints.
No Go imports, anatomy or actual image/video/audio content.
"""
import hashlib,json,sys
from pathlib import Path
assert len(sys.argv)==5
base=Path(sys.argv[1]); original=Path(sys.argv[2])
other=Path(sys.argv[3]); counter=Path(sys.argv[4])
def validate_evidence_clock(p):
 events={e["id"]:e for e in p["events"]}
 for evidence in p["evidence"]:
  role=evidence["role"]; sample=evidence["sample"]; event=events[evidence["event_id"]]
  start,end=event["start_sample"],event["end_sample"]
  if type(sample) is not int or sample<0 or sample>p["duration_samples"]:
   raise ValueError("global evidence clock")
  allowed={"instant":sample in range(start,end),"interval_start":sample==start,"interval_end":sample==end,
           "descriptor":evidence["modality"]=="text" and evidence["origin"]=="intent" and sample==0}
  if not allowed.get(role,False):
   raise ValueError("event evidence clock")

def clock_controls(p):
 import copy
 tests=[(1,"instant",13000,True),(1,"instant",35000,False),(1,"instant",96000,False),
        (2,"interval_start",13000,True),(2,"interval_start",95000,False),
        (2,"interval_end",35000,True),(2,"interval_end",34999,False),(2,"descriptor",0,False)]
 for index,role,sample,want in tests:
  x=copy.deepcopy(p); x["evidence"][index].update(role=role,sample=sample)
  try: validate_evidence_clock(x); actual=True
  except ValueError: actual=False
  if actual!=want: raise RuntimeError("independent clock control")
 return len(tests)

def inspect(source,result):
 p=json.loads(source.read_text())
 r=json.loads(result.read_text())
 assert p["schema"]=="scp.r06.activity_observations.v0"
 assert p["rights"]=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
 assert p["source_sha256"]==hashlib.sha256(b"r06-original-overlap-athletic-breath-sleep-v1\n").hexdigest()
 assert r["input_sha256"]==hashlib.sha256(source.read_bytes()).hexdigest()
 assert r["source_sha256"]==p["source_sha256"]
 assert p["audio_hz"]==48000 and p["duration_samples"]==96000
 validate_evidence_clock(p)
 clock_count=clock_controls(p)
 events={x["id"]:x for x in p["events"]}
 overlap_pairs=sum(
  max(a["start_sample"],b["start_sample"]) < min(a["end_sample"],b["end_sample"])
  for i,a in enumerate(p["events"])
  for b in p["events"][i+1:]
 )
 assert r["overlap_pairs"]==overlap_pairs
 hard=[]
 soft=[]
 for c in p["constraints"]:
  a=events[c["a"]]
  if c["kind"]=="direct_support":soft.append(c["id"]);continue
  b=events[c["b"]]
  if c["kind"]=="mutex" and max(a["start_sample"],b["start_sample"])<min(a["end_sample"],b["end_sample"]):hard.append(c["id"])
  if c["kind"]=="before" and a["end_sample"]>b["start_sample"]:hard.append(c["id"])
 actual_hard=[x["constraint_id"] for x in r["findings"] if x["severity"]=="HARD_RED"]
 actual_soft=[x["constraint_id"] for x in r["findings"] if x["severity"]=="UNKNOWN"]
 assert hard==actual_hard and soft==actual_soft,(hard,actual_hard,soft,actual_soft)
 for fix in r["proposed_edits"]:
  assert fix["status"]=="UNTESTED_OTHER_CONSTRAINTS_UNKNOWN"
  assert fix["constraint_id"] in hard
  original_b=events[fix["event_id"]]
  assert fix["proposed_start_sample"]>original_b["start_sample"]
  assert fix["proposed_end_sample"]>original_b["end_sample"]
  assert fix["proposed_end_sample"]<=p["duration_samples"]
 assert len(r["unsupported_claims"])>=3
 return len(hard),len(soft),overlap_pairs,clock_count
a=inspect(base,original);b=inspect(other,counter)
assert a[:2]==(2,1) and b[:2]==(0,1),(a,b)
assert a[2]>=b[2]
print("R06_INDEPENDENT_CONCURRENT_GRAMMAR_ORACLE_PASS",a,b)
