import numpy as np,zipfile,json,pathlib
def peak(raw):
 h,b=raw.split(b'\n',1);h=json.loads(h);n=h['case']['mesh'];w=n*24;v=w*(10*n+1)
 t=np.frombuffer(b,dtype=[('f','<u4'),('s','<f4',(720,3)),('v','<f4',(v,3)),('d','u1',v-w)])
 x=t['v'].astype(float).reshape(-1,10*n+1,w,3)
 e=np.linalg.norm(np.roll(x,-1,2)-x,axis=3)
 z=100*(e/e[0]-1)
 f,j,s=np.unravel_index(abs(z).argmax(),z.shape)
 path=e.reshape(len(x),10*n+1,24,n).sum(-1)
 g=100*(path/path[0]-1)
 return [f+1,round(j/n,3),s//n,s%n,round(float(z[f,j,s]),4),round(float(g[f,j,s//n]),4),round(float(z.min()),4),round(float(z.max()),4)]
for p in sorted(pathlib.Path('evidence').glob('*/*.zip')):
 if p.parent.name=='52823942302' or (p.parent.name=='52824044912' and '12-111' in p.name):continue
 with zipfile.ZipFile(p) as a:
  result={name:peak(a.read(name)) for name in a.namelist() if name.endswith('.bin')}
  k=max(result,key=lambda k:abs(result[k][4]))
  print(k,result[k])
