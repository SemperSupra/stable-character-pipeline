"""Independent negative controls for exact provider ZIP/CAS and multiobjective dominance."""
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from audit import sha,verified_zip,nondominated

class ArchiveProofTests(unittest.TestCase):
 def makezip(self,name="clean.txt",value=b"original-public-source"):
  out=Path(tempfile.mkdtemp())/"fixture.zip"
  with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as z:
   z.writestr(name,value)
  return out
 def test_exact_good_zip(self):
  p=self.makezip()
  r=verified_zip(p,sha(p.read_bytes()))
  self.assertEqual(r["crc_ok_count"],1)
  self.assertEqual(r["sha256"],sha(p.read_bytes()))
 def test_one_bit_archive_tamper(self):
  p=self.makezip()
  good=sha(p.read_bytes())
  b=bytearray(p.read_bytes());b[-12]^=1
  p.write_bytes(b)
  with self.assertRaises(ValueError):
   verified_zip(p,good)
 def test_unsafe_path_denied(self):
  p=self.makezip("../escape.txt")
  with self.assertRaisesRegex(ValueError,"UNSAFE_ZIP_PATH"):
   verified_zip(p,sha(p.read_bytes()))
 def test_duplicate_member_name_denied(self):
  p=self.makezip()
  with zipfile.ZipFile(p,"a") as z:
   z.writestr("clean.txt",b"shadow",compress_type=zipfile.ZIP_DEFLATED)
  with self.assertRaisesRegex(ValueError,"DUPLICATE_ZIP_MEMBER"):
   verified_zip(p,sha(p.read_bytes()))
 def test_independent_pareto_competing_objectives(self):
  p=[
   {"id":"a","triangle_samples":2,"peak_correction_speed_m_s":8,"peak_relative_edge_change":2},
   {"id":"b","triangle_samples":3,"peak_correction_speed_m_s":1,"peak_relative_edge_change":1},
   {"id":"c","triangle_samples":4,"peak_correction_speed_m_s":2,"peak_relative_edge_change":2}]
  d=nondominated(p)
  self.assertEqual(d["a"],[])
  self.assertEqual(d["b"],[])
  self.assertEqual(d["c"],["b"])
 def test_numeric_nonfinite_rejected(self):
  with self.assertRaisesRegex(ValueError,"UNREASONABLE_OBJECTIVE"):
   nondominated([{"id":"nan","triangle_samples":1,"peak_correction_speed_m_s":float("nan"),"peak_relative_edge_change":1}])
if __name__=="__main__":unittest.main()
