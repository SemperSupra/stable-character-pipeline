"""Independent original-source hostile receipt controls.
When R08_REPLAY_ROOT is set, tests attack REAL artifact packets, not test doubles.
"""
import json,os,shutil,tempfile,unittest
from pathlib import Path
from score_temporal import ACTORS,GRID,SHA_SCRIPT,audit_actor

class SourceGuardTests(unittest.TestCase):
 def test_original_rights_and_source_pins(self):
  self.assertEqual(len(SHA_SCRIPT),64)
  self.assertEqual(set(ACTORS),{"lumen","morrow"})
  self.assertEqual(GRID,(0.0,0.025,0.050,0.075))
 def test_unavailable_source_cannot_fake_acceptance(self):
  with self.assertRaises(ValueError):
   audit_actor("lumen",Path("/source-does-not-exist"))
 def test_hostile_real_native_receipts(self):
  root=os.environ.get("R08_REPLAY_ROOT")
  if not root:self.skipTest("requires exact public-original native artifact bundle")
  root=Path(root)
  with tempfile.TemporaryDirectory() as td:
   scratch=Path(td)
   for section in ("original","native","observations"):
    p=root/section/"lumen"
    target=scratch/section/"lumen"
    target.mkdir(parents=True)
    for source in p.iterdir():
     path=target/source.name
     if source.name=="r08_temporal_doe_source_receipt.json":
      shutil.copy2(source,path)
     else:
      path.symlink_to(source.absolute())
   receipt=scratch/"native/lumen/r08_temporal_doe_source_receipt.json"
   data=json.loads(receipt.read_text())
   original=receipt.read_text()
   try:
    data["source_original_manifest_sha256"]="0"*64
    receipt.write_text(json.dumps(data))
    with self.assertRaisesRegex(ValueError,"NATIVE_SOURCE_CAS_DRIFT"):
     audit_actor("lumen",scratch)
    data=json.loads(original)
    data["source_original_manifest_sha256"]="a7b8404760b939ba0a0e343bcfb3b9b055ed011309f893a84a2a92bec4df3d49"
    data["rights"]="PRIVATE_REAL_CHARACTER"
    receipt.write_text(json.dumps(data))
    with self.assertRaisesRegex(ValueError,"NATIVE_RIGHTS_OR_SCHEMA"):
     audit_actor("lumen",scratch)
    data=json.loads(original)
    data["source_blend_never_mutated"]=False
    receipt.write_text(json.dumps(data))
    with self.assertRaisesRegex(ValueError,"SOURCE_OR_CANDIDATE_PROMOTION"):
     audit_actor("lumen",scratch)
   finally:
    receipt.write_text(original)

if __name__=="__main__":unittest.main()
