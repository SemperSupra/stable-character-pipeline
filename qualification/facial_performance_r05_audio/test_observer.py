import io
import json
import unittest
import wave
from observe_audio import observe,inspect_wav,detect,RATE,SAMPLES,BUCKET
class AcousticObserverTests(unittest.TestCase):
 def silent(self):
  out=io.BytesIO()
  with wave.open(out,"wb") as w:
   w.setnchannels(1);w.setframerate(RATE);w.setsampwidth(2)
   w.writeframes(b"\0"*(SAMPLES*2))
  return out.getvalue()
 def test_real_pcm_silence_abstains(self):
  r=observe(self.silent())
  self.assertEqual(r["status"],"ABSTAIN_SILENT_OR_NONDETECTABLE")
  self.assertEqual(r["events"],[])
  self.assertEqual(r["peak_pcm16"],0)
 def test_invalid_wave_does_not_create_events(self):
  for source in [b"NOT_A_WAV",b"\0"*200, self.silent()[:-100]]:
   with self.assertRaises(ValueError):inspect_wav(source)
 def test_source_clock_rejects_mismatched_sample_rate(self):
  out=io.BytesIO()
  with wave.open(out,"wb") as w:
   w.setnchannels(1);w.setframerate(44100);w.setsampwidth(2)
   w.writeframes(b"\0"*(SAMPLES*2))
  with self.assertRaises(ValueError):observe(out.getvalue())
 def test_no_inference_from_subthreshold_flicker(self):
  rms=[0.001]*800
  self.assertEqual(detect(rms),[])
 def test_minimum_evidence_length(self):
  rms=[0.0]*800
  rms[100:103]=[.1]*3
  self.assertEqual(detect(rms),[])
 def test_detect_two_separated_synthetic_envelopes(self):
  rms=[0.0]*800
  rms[100:200]=[.05]*100
  rms[400:450]=[.08]*50
  bands=detect(rms)
  self.assertEqual(len(bands),2)
  self.assertEqual((bands[0][0],bands[0][1]),(100*BUCKET,200*BUCKET))
  self.assertEqual((bands[1][0],bands[1][1]),(400*BUCKET,450*BUCKET))
if __name__=="__main__":unittest.main()
