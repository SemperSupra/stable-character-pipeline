"""Independent hostile source + numerical evidence controls.
A synthetic fake receipt never qualifies native Blender correctness.
"""
import json,math,os,shutil,tempfile,unittest
from pathlib import Path
from score_independent import ACTORS,GRID,SOURCE_SHA,SCRIPT_SHA,RIGHTS,audit_actor

class SourceGuardTests(unittest.TestCase):
 def test_pinned_rights_and_distinct_original_morphology(self):
  self.assertEqual(len(SCRIPT_SHA),64)
  self.assertEqual(RIGHTS,"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC")
  self.assertNotEqual(ACTORS["lumen"],ACTORS["morrow"])
 def test_frozen_local_lip_dose_not_jaw(self):
  self.assertEqual(GRID,(0.0,0.012,0.024,0.036))
 def test_without_real_artifacts_cannot_accept(self):
  with self.assertRaises(ValueError):
   audit_actor("lumen",Path("/tmp/nonexistent-r09-original-not-a-file"))
 def test_source_receipt_tampering_with_actual_artifacts(self):
  rootenv=os.environ.get("R09_REPLAY_ROOT")
  if not rootenv:self.skipTest("requires original source frozen public native bundles")
  root=Path(rootenv)
  with tempfile.TemporaryDirectory() as tmp:
   copied=Path(tmp)
   for section in ("original","native","visual"):
    original=root/section/"lumen"
    target=copied/section/"lumen"
    target.mkdir(parents=True)
    for src in original.iterdir():
     dest=target/src.name
     if src.name=="r09_local_lip_native_receipt.json":
      shutil.copy2(src,dest)
     else:
      dest.symlink_to(src.absolute(),target_is_directory=src.is_dir())
   receipt=copied/"native/lumen/r09_local_lip_native_receipt.json"
   actual=json.loads(receipt.read_text())
   for label,field,value,expected in [
    ("rights","rights","PRIVATE_REAL_PERSON","LOCAL_LIP_RECEIPT_SCHEMA_RIGHTS"),
    ("source_sha","original_blend_sha256","0"*64,"LOCAL_LIP_SOURCE_CAS"),
    ("auto_adopt","candidate_disposition","ADOPTED","FALSE_TREATMENT_PROMOTION"),
    ("no_source_proof","no_original_keyframe_saved",False,"SOURCE_IMMUTABILITY_UNPROVEN"),
    ("wrong_mesh","target_mesh","R06_Head","NOT_LOCALIZED_LIP_ONLY"),
    ("wrong_clock","audio_hz",44100,"ORIGINAL_48K_CLOCK"),
   ]:
    with self.subTest(label=label):
     x=dict(actual);x[field]=value
     receipt.write_text(json.dumps(x))
     with self.assertRaisesRegex(ValueError,expected):audit_actor("lumen",copied)
   x=dict(actual);x["evaluated_world_surface_rows"]=list(actual["evaluated_world_surface_rows"])
   x["evaluated_world_surface_rows"][11*len(GRID)]=dict(x["evaluated_world_surface_rows"][11*len(GRID)])
   x["evaluated_world_surface_rows"][11*len(GRID)]["native_lip_surface_triangle_intersections"]=0
   receipt.write_text(json.dumps(x))
   with self.assertRaisesRegex(ValueError,"ORIGINAL_58_AND_722_GEOMETRY_RED_NOT_REPRODUCED"):
    audit_actor("lumen",copied)
 if True:pass
if __name__=="__main__":unittest.main()
