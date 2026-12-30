"""Cross-check pruned triangle gap against exhaustive measurements."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from replay import gap,measure,need,np

def checks():
    rng=np.random.default_rng(433)
    profile=np.array([[0.,.08],[.1,.10],[.2,.08]])
    for i in range(40):
        points=rng.uniform([.08,-.06,0],[.16,.06,.2],size=(48,3))
        points[:4]=[[.099,-.03,0],[.099,.03,0],[.099,.03,.20],[.099,-.03,.20]]
        if not i:
            points[4:,0]+=.15
        faces=np.arange(48).reshape(-1,4)
        mask=rng.integers(0,2,len(faces))
        exact=[]
        for (a,b,c,d),bit in zip(faces.tolist(),mask):
            exact.extend([(a,b,d),(b,c,d)] if bit else [(a,b,c),(a,c,d)])
        reference=1000*measure(points.tolist(),exact,profile.tolist())['gap_m']
        fast,_=gap(points,faces,mask,profile)
        need(abs(reference-fast)<1e-8,'pruning')
        if not i:need(abs(fast+1)<1e-8,'missed face')
    print('40/40 matched, including a hidden 1 mm face penetration')

if __name__=='__main__': checks()
