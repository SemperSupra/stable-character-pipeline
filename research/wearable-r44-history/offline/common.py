"""Common material coordinates on the original bilinear panel, independent of display diagonals."""
from pathlib import Path
import numpy as np,zipfile,json,hashlib
def need(test):
    if not test:raise ValueError('replay')
def sample(raw,n):
    h,b=raw.split(b'\n',1);h=json.loads(h);w=24*n;v=w*(10*n+1)
    t=np.frombuffer(b,dtype=[('f','<u4'),('s','<f4',(720,3)),('v','<f4',(v,3)),('d','u1',v-w)])
    x=t['v'].astype(float).reshape(-1,10*n+1,w,3)
    # 2 through 5, 1/6 axial steps. Split each hoop edge into equal subedges.
    a=np.arange(12,31)*n
    i=a//6
    m=(a%6)[None,:,None,None]/6
    y=x[:,i]*(1-m)+x[:,i+1]*m
    e=np.linalg.norm(np.roll(y,-1,2)-y,axis=3)
    z=np.repeat(e/(6//n),6//n,axis=2)
    s=z.reshape(len(x),19,24,6).sum(-1)
    # Intersect the actual diagonal of each quad at the same axial coordinate.
    mask=t['d'].reshape(len(x),10*n,w)[:,i,:,None]
    left=x[:,i]; top=x[:,i+1]
    diag0=left*(1-m)+np.roll(top,-1,2)*m
    diag1=np.roll(left,-1,2)*(1-m)+top*m
    hit=np.where(mask,diag1,diag0)
    split=np.linalg.norm(hit-y,axis=3)+np.linalg.norm(hit-np.roll(y,-1,2),axis=3)
    need(np.all(split+1e-12>=e))
    tri=split.reshape(len(x),19,24,n).sum(-1)
    need(np.max(abs(tri[:,::6]-s[:,::6]))<1e-12)
    return [100*(r[-36:]/r[0]-1) for r in (s,z,tri)]
def peak(d):
    f,j,k=np.unravel_index(abs(d).argmax(),d.shape)
    return [int(f+1),round(float(2+j/6),3),int(k),round(float(d[f,j,k]),4)]
def main():
    index=json.loads(Path('research/wearable-r44-history/offline/manifest.json').read_text())
    for key,entry in sorted(index.items()):
        if key.startswith('52823942302') or key=='52824044912/r44-12-111.zip':continue
        p=Path('evidence')/key
        need(hashlib.sha256(p.read_bytes()).hexdigest()==entry['sha256'])
        with zipfile.ZipFile(p) as a:
            for plan in entry['result']['mesh']:
                if plan=='68r':continue
                prefix=p.stem[4:]
                def read(n):
                    k=f'relief-{n}-{prefix}' if p.stem.startswith('r44') else f'{prefix}-{n}'
                    return sample(a.read(f'raw/{k}-{plan}.bin'),n)
                (s,x,t),(r,y,u)=read(2),read(3)
                d=s-r
                need(abs(peak(d[:,0:13:6])[3]-entry['result']['mesh'][plan][0])<.000051)
                print(prefix,plan,entry['result']['mesh'][plan][0],peak(d[:,:13]),peak(d),peak(x-y),peak((t-u)[:,:13]))
if __name__=='__main__':main()
