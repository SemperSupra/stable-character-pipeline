import unittest
from observe_video import infer,measure_frames,FRAME_BYTES,FRAMES

class InverseTests(unittest.TestCase):
 def test_blank_video_abstains_not_fake_motion(self):
  raw=b"\0"*(FRAME_BYTES*FRAMES)
  r=infer(raw,"0"*64)
  self.assertEqual(r["status"],"ABSTAIN_INSUFFICIENT_PIXEL_EVIDENCE")
  self.assertEqual(r["observations"],[])
 def test_invalid_frame_length_rejects(self):
  with self.assertRaises(ValueError):
   measure_frames(b"\0"*FRAME_BYTES)
 def test_no_color_ambiguity_promoted(self):
  raw=bytes([40,40,40])*(256*256*FRAMES)
  r=infer(raw,"0"*64)
  self.assertEqual(r["status"],"ABSTAIN_INSUFFICIENT_PIXEL_EVIDENCE")
 def test_source_neutral_event_physical_claims(self):
  raw=b"\0"*(FRAME_BYTES*FRAMES)
  r=infer(raw,"1"*64)
  self.assertFalse(any("SWALLOW_OBSERVED" in k for k in r["claims"]))
if __name__=="__main__":unittest.main()
