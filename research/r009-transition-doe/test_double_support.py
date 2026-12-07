import copy
import hashlib
import tempfile
import unittest
from pathlib import Path
from verify_double_support import check,read_bound
from paired_envelope import SCHEMA,MARKERS,schedule

def packet(kind):
    rows=[]
    for tick in schedule([[40,80]]):
        u=max(0.,1-abs(tick/32-60)/20)
        shift=.03*(6*u**5-15*u**4+10*u**3) if kind!='ref' else 0.
        actors={}
        for actor,y in [('a',0.),('b',2.)]:
            x=shift if actor=='a' else 0.
            markers={m:[x,y,1.] for m in MARKERS}
            feet={side:{str(i):[vx+(x if side=='R' and kind=='old' else 0.),y+vy+offset,0.] for i,(vx,vy) in enumerate([(-.06,-.04),(.06,-.04),(.06,.04),(-.06,.04)])} for side,offset in [('L',-.1),('R',.1)]}
            actors[actor]=dict(markers=markers,feet=feet)
        rows.append(dict(tick=tick,actors=actors))
    return dict(schema=SCHEMA,source_class='ORIGINAL_SYNTHETIC',scene_sha256=hashlib.sha256(kind.encode()).hexdigest(),fps=60,subdiv=32,physical_contact_accepted=False,protected_likeness_used=False,rows=rows)

class Support(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref,cls.old,cls.new=(packet(k) for k in ('ref','old','new'))
    def test_positive(self):
        r=check(self.ref,self.old,self.new)
        self.assertEqual(r['candidate_left_m'],0.)
        self.assertEqual(r['candidate_right_m'],0.)
        self.assertAlmostEqual(r['adverse_right_m'],.03)
        self.assertFalse(r['physical_contact_accepted'])
    def test_unilateral(self):
        with self.assertRaisesRegex(ValueError,'^DOUBLE_SUPPORT_RIGHT$'):check(self.ref,self.old,self.old)
    def test_body_changed(self):
        p=copy.deepcopy(self.new);p['rows'][500]['actors']['a']['markers']['torso'][0]+=.001
        with self.assertRaisesRegex(ValueError,'^DOUBLE_SUPPORT_BODY_CHANGED$'):check(self.ref,self.old,p)
    def test_control_changed(self):
        p=copy.deepcopy(self.new);p['rows'][500]['actors']['b']['feet']['R']['1'][0]+=.001
        with self.assertRaisesRegex(ValueError,'^DOUBLE_SUPPORT_CONTROL_CHANGED$'):check(self.ref,self.old,p)
    def test_reused_scene(self):
        p=copy.deepcopy(self.new);p['scene_sha256']=self.old['scene_sha256']
        with self.assertRaisesRegex(ValueError,'^DOUBLE_SUPPORT_DISTINCT_SCENES$'):check(self.ref,self.old,p)
    def test_shifted_tick(self):
        p=copy.deepcopy(self.new);p['rows'][500]['tick']+=1
        with self.assertRaisesRegex(ValueError,'^SAMPLE_CLOCK$'):check(self.ref,self.old,p)
    def test_wrong_scene_digest(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'candidate.json').write_text(json.dumps(self.new));(root/'candidate.blend').write_bytes(b'wrong synthetic placeholder')
            with self.assertRaisesRegex(ValueError,'^DOUBLE_SUPPORT_SCENE_DIGEST$'):read_bound(root,'candidate')
if __name__=='__main__':unittest.main()
