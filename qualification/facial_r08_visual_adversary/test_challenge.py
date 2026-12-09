"""Actual R06 H264 source-supported manipulation and anti-leakage tests."""
import hashlib,os,unittest
from pathlib import Path
from challenge import decode,frames,mutate,infer,FRAME_BYTES,N

class ActualOriginalChromaAdversary(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  video=os.environ.get("R08_ADMITTED_PUBLIC_H264")
  if not video:raise unittest.SkipTest("Requires separately admitted exact public synthetic H264")
  cls.raw=decode(Path(video))
 def test_actual_original_still_supported(self):
  r=infer(self.raw,"a"*64)
  self.assertEqual(r["status"],"VISUAL_FEATURES_UNCALIBRATED")
  self.assertEqual(len(r["candidate_visual_events"]),4)
 def test_mirror_is_involution(self):
  a=mutate(self.raw,"horizontal_mirror")
  self.assertEqual(mutate(a,"horizontal_mirror"),self.raw)
  self.assertNotEqual(hashlib.sha256(a).digest(),hashlib.sha256(self.raw).digest())
 def test_channel_swap_is_involution(self):
  a=mutate(self.raw,"red_blue_channel_swap")
  self.assertEqual(mutate(a,"red_blue_channel_swap"),self.raw)
 def test_temporal_reverse_is_involution(self):
  a=mutate(self.raw,"reverse_frame_order")
  self.assertEqual(mutate(a,"reverse_frame_order"),self.raw)
 def test_flicker_does_not_create_activity(self):
  a=mutate(self.raw,"static_image_corner_flicker")
  r=infer(a,"b"*64)
  self.assertEqual(r["statistics"]["unique_decoded_frames"],N)
  self.assertEqual(r["status"],"ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT")
 def test_reverse_has_to_abstain(self):
  r=infer(mutate(self.raw,"reverse_frame_order"),"c"*64)
  self.assertEqual(r["status"],"ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT")
 def test_shift_is_pixel_difference_not_resampling(self):
  a=mutate(self.raw,"camera_shift_right_12")
  self.assertEqual(len(a),len(self.raw))
  self.assertNotEqual(a,self.raw)
  left0=self.raw[0:FRAME_BYTES];left1=a[:FRAME_BYTES]
  for y in (0,100,200):
   i=y*256*3
   self.assertEqual(left1[i+36:i+48],left0[i:i+12])
 def test_invalid_or_short_source_refused(self):
  with self.assertRaises(ValueError):frames(self.raw[:-1])
  with self.assertRaises(ValueError):mutate(self.raw,"dangerous_undocumented_transform")

if __name__=="__main__":unittest.main()
