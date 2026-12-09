"""Independent stdlib oracle for R06 original-synthetic concurrent activity constraints.
No Go imports, anatomy or actual image/video/audio content.
"""
import hashlib,json,sys
from pathlib import Path
assert len(sys.argv)==5
base=Path(sys.argv[1]); original=Path(sys.argv[2])
other=Path(sys.argv[3]); counter=Path(sys.argv[4])
def binds_observation(observation,events,global_duration):
 event=events.get(observation["event_id"])
 if event is None:return False
 sample=observation["sample"]
 if not 0<=sample<=global_duration:return False
 if observation["modality"]=="text":
  return observation["origin"]=="intent" and observation["role"]=="descriptor" and sample==0
 if observation["origin"]=="intent":return False
 lo,hi=event["start_sample"],event["end_sample"]
 role=observation["role"]
 if observation["modality"]=="image" and role!="instant":return False
 if role=="instant":return lo<=sample<hi
 if role=="interval_start":return sample==lo
 if role=="interval_end":return sample==hi
 return False

def inspect(source,result):
 p=json.loads(source.read_text())
 r=json.loads(result.read_text())
 assert p["schema"]=="scp.r06.activity_observations.v0"
 assert p["rights"]=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
 assert p["source_sha256"]==hashlib.sha256(b"r06-original-overlap-athletic-breath-sleep-v1\n").hexdigest()
 assert r["input_sha256"]==hashlib.sha256(source.read_bytes()).hexdigest()
 assert r["source_sha256"]==p["source_sha256"]
 assert p["audio_hz"]==48000 and p["duration_samples"]==96000
 events={x["id"]:x for x in p["events"]}
 assert all(binds_observation(o,events,p["duration_samples"]) for o in p["evidence"]),"OUT_OF_EVENT_EVIDENCE_ORACLE"
 # Hostile independent source changes, not dependent on Go producer code:
 # a still at its event end is NOT inside [start,end), and an interval start
 # cannot be moved to another event while remaining in scene bounds.
 import copy
 mutated=copy.deepcopy(p["evidence"][1])
 mutated["sample"]=events[mutated["event_id"]]["end_sample"]
 assert not binds_observation(mutated,events,p["duration_samples"])
 moved=copy.deepcopy(p["evidence"][2])
 moved["sample"]=p["duration_samples"]-1
 assert not binds_observation(moved,events,p["duration_samples"])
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
 return len(hard),len(soft),overlap_pairs
a=inspect(base,original);b=inspect(other,counter)
assert a[:2]==(2,1) and b[:2]==(0,1),(a,b)
assert a[2]>=b[2]
print("R06_INDEPENDENT_CONCURRENT_GRAMMAR_ORACLE_PASS",a,b)
