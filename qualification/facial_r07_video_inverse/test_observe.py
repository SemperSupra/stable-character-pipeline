"""Hostile R07 controls executed on the ACTUAL source-original H264 bytes, not mocks."""
import os
import unittest
from pathlib import Path
from observe_video import FRAME_BYTES, N, W, decode, infer, measure

class SourceBlindedAdversarialTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  path=os.environ.get('R07_ORIGINAL_VIDEO')
  if not path:raise unittest.SkipTest('Only actual source-original H264 negative controls are admitted')
  cls.actual=decode(Path(path))
 def test_actual_video_has_evidence_without_source(self):
  r=infer(self.actual,'a'*64)
  self.assertEqual(r['status'],'VISUAL_FEATURES_UNCALIBRATED',r['abstention_reasons'])
  self.assertEqual(len(r['candidate_visual_events']),4)
  self.assertEqual(len(r['observations']),48)
  self.assertGreaterEqual(r['statistics']['unique_decoded_frames'],30)
 def test_static_frame_flickering_corner_abstains(self):
  first=self.actual[:FRAME_BYTES];frames=[]
  for i in range(N):
   f=bytearray(first);f[0]=i
   frames.append(f)
  r=infer(b''.join(frames),'b'*64)
  self.assertEqual(r['statistics']['unique_decoded_frames'],48)
  self.assertEqual(r['status'],'ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT')
  self.assertFalse(r['candidate_visual_events'])
 def test_reverse_actual_video_refused_as_phase_order(self):
  frames=[self.actual[i*FRAME_BYTES:(i+1)*FRAME_BYTES] for i in reversed(range(N))]
  r=infer(b''.join(frames),'c'*64)
  self.assertEqual(r['status'],'ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT')
  self.assertIn('PHASE_ORDER_UNSUPPORTED',r['abstention_reasons'])
 def test_eye_region_completely_occluded_abstains(self):
  r=bytearray(self.actual)
  for frame in range(N):
   start=frame*FRAME_BYTES
   for y in range(70,133):
    row=start+y*W*3
    r[row+50*3:row+205*3]=b'\0'*((205-50)*3)
  result=infer(bytes(r),'d'*64)
  self.assertEqual(result['status'],'ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT')
  self.assertFalse(result['candidate_visual_events'])
 def test_lip_region_frozen_while_eye_moves_abstains(self):
  r=bytearray(self.actual)
  first=self.actual[:FRAME_BYTES]
  for frame in range(1,N):
   start=frame*FRAME_BYTES
   for y in range(122,189):
    row=y*W*3
    r[start+row+75*3:start+row+180*3]=first[row+75*3:row+180*3]
  result=infer(bytes(r),'e'*64)
  self.assertEqual(result['status'],'ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT')
 def test_short_or_truncated_frame_data_rejected(self):
  with self.assertRaises(ValueError):measure(self.actual[:-1])

if __name__=='__main__':unittest.main()
