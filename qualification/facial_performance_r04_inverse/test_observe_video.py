import unittest
import os
from pathlib import Path
from observe_video import infer,measure_frames,extract_video,FRAME_BYTES,FRAMES

class InverseTests(unittest.TestCase):
 def test_blank_video_abstains_not_fake_motion(self):
  raw=b"\0"*(FRAME_BYTES*FRAMES)
  r=infer(raw,"0"*64)
  self.assertEqual(r["status"],"ABSTAIN_INSUFFICIENT_PIXEL_EVIDENCE")
  self.assertEqual(r["observations"],[])
 def test_actual_video_static_with_flickering_corner_abstains(self):
  # Real source-original H264 first image; 48 distinct hashes from lighting/corner flicker.
  # No physical/cup/lip/iris movement occurs; distinct frames must not certify activity.
  path=os.environ.get("R04_PUBLIC_VIDEO_FIXTURE")
  if not path:self.skipTest("run source-supplied H264 negative only on admitted public GHA video")
  real=extract_video(Path(path))
  still=real[:FRAME_BYTES]
  scenes=[]
  for i in range(FRAMES):
   frame=bytearray(still)
   frame[0]=i # outside all fixed analytical camera ROIs
   scenes.append(frame)
  r=infer(b"".join(scenes),"2"*64)
  self.assertEqual(r["distinct_frames"],FRAMES)
  self.assertEqual(r["status"],"ABSTAIN_INSUFFICIENT_PIXEL_EVIDENCE",
     "STATIC_FLICKER_FALSE_ACTIVITY_APPROVAL")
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
