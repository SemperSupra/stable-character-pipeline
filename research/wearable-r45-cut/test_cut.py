from cuts import CUTS,HISTORY
import unittest,sys
sys.path.insert(0,str(HISTORY.parent/'wearable-r40-isolation'))
import factors

class TestCuts(unittest.TestCase):
    def test_budget(self):
        for v in CUTS.values():
            self.assertEqual((len(v),sum(v),v[0],v[-1]),(11,66,6,6))
            self.assertTrue(all(4<=a<=9 for a in v))
            self.assertEqual(sum(abs(a-b) for a,b in zip(v,factors.EASE)),4)
