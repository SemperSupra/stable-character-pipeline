"""Source-neutral GNM R1 measurement gate; no dependency on upstream."""
import math
import unittest

def check_request(identity, expression, rotation, translation, skeletal):
    if (len(identity),len(expression),len(rotation),len(translation)) != (352,383,192,3):
        raise ValueError("dimension")
    if len(skeletal)!=61 or len(set(skeletal))!=61 or any(type(i) is not int or not 0<=i<352 for i in skeletal):
        raise ValueError("skeletal mapping")
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in (*identity,*expression,*rotation,*translation)):
        raise ValueError("nonfinite")
    if any(identity[i]<=-1 for i in skeletal):
        raise ValueError("collapsed or reversed bone")
    return True

class Controls(unittest.TestCase):
    def test_baseline(self):
        self.assertTrue(check_request([0]*352,[0]*383,[0]*192,[0]*3,list(range(61))))
    def test_refusals(self):
        baseline=([0]*352,[0]*383,[0]*192,[0]*3,list(range(61)))
        for arg,index,value in [(0,0,-1),(0,0,-2),(0,0,float("nan")),(1,0,float("inf")),(2,0,float("-inf")),(3,0,True),(4,1,0),(4,1,352)]:
            data=[list(x) for x in baseline];data[arg][index]=value
            with self.subTest(arg=arg,value=value),self.assertRaises(ValueError): check_request(*data)
        for arg in range(5):
            data=[list(x) for x in baseline];data[arg].pop()
            with self.subTest(arg=arg),self.assertRaises(ValueError): check_request(*data)
    def test_not_joint_count(self):
        with self.assertRaises(ValueError): check_request([0]*352,[0]*383,[0]*264,[0]*3,list(range(61)))

if __name__=="__main__":
    unittest.main()
