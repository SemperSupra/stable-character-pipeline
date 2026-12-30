import unittest
from audit import paths,summary,sub,need,gap
from capture import plans

class TestHistory(unittest.TestCase):
    def test_cells(self):
        self.assertEqual(len(plans('010'))*8+len(plans('000'))*4,52)
    def test_local(self):
        self.assertEqual(summary([5]*2591+[-6]),[-6,36,4,23,1])
    def test_loop(self):
        for n in (2,3):
            x=[(i%(24*n),0,0) for i in range((10*n+1)*24*n)]
            self.assertEqual(paths(x,n),([n]*23+[25*n-2])*3)
    def test_reject(self):
        with self.assertRaises(ValueError): sub([0],[])
        with self.assertRaises(ValueError): need(gap([(0,0)],[(1,0)])<1e-7,'support')
    def test_equal_extremes_remain_local(self):
        delta=[0]*2592
        delta[23],delta[0]=-9,9
        self.assertEqual(summary(delta),[9,1,2,0,2])
    def test_restarts(self):
        self.assertEqual(plans('000'),('68',))
        self.assertEqual(set(plans('010')),{'08','68','68r','88','66','86'})
        self.assertEqual(plans('111'),plans('010'))
