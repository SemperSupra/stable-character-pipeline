"""Offline, independent NumPy replay of R44 provider archives."""
from pathlib import Path
import hashlib,json,sys,zipfile
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from capture import plans
from audit import need
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'wearable-r38-sleeve'))
from clearance import measure

def gap(x,faces,mask,profile):
    # For each face use the radial projection on the centroid direction.
    # Projection <= radius. Subtract the largest profile radius in its z interval.
    # Only faces whose lower bound can beat the best vertex need exact minimization.
    z,r=profile.T
    need(np.all(np.diff(z)>0) and x[:,2].min()>=z[0] and x[:,2].max()<=z[-1],'profile')
    vertex=np.hypot(*x[:,:2].T)-np.interp(x[:,2],z,r)
    index=np.where(mask[:,None,None],faces[:,[[0,1,3],[1,2,3]]],faces[:,[[0,1,2],[0,2,3]]]).reshape(-1,3)
    t=x[index]
    mid=t[:,:,:2].mean(1)
    normal=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    need(np.all(np.linalg.norm(normal,axis=1)>1e-14),'degenerate')
    inward=int((np.sum(normal[:,:2]*mid,axis=1)<=0).sum())
    unit=mid/np.maximum(np.linalg.norm(mid,axis=1)[:,None],1e-30)
    proj=np.einsum('ijk,ik->ij',t[:,:,:2],unit).min(1)
    lo=t[:,:,2].min(1);hi=t[:,:,2].max(1)
    upper=np.maximum(np.interp(lo,z,r),np.interp(hi,z,r))
    for height,radius in profile[1:-1]:
        np.maximum(upper,radius,out=upper,where=(lo<=height)&(height<=hi))
    chosen=index[proj-upper<=vertex.min()+1e-12]
    ids,inv=np.unique(chosen.ravel(),return_inverse=True)
    g=measure(x[ids].tolist(),inv.reshape(-1,3).tolist(),profile.tolist())
    return float(g['gap_m']*1000),inward

def decode(raw,n,q,bits,plan,geometry,corrected):
    header,data=raw.split(b'\n',1)
    h=json.loads(header);c=h['case']
    need(h['build']=='5f2fd03c4701' and h['blender']==[5,2,5] and h['fps']==24 and h['units_m']==1,'build')
    need(c['id']==f'relief-{n}-{q}-{bits}' and c['plan']==plan and c['rim']==('corrected' if corrected else 'direct') and h['settings']['quality']==int(q),'case')
    w=n*24; v=w*(10*n+1)
    faces=np.array(h['faces'])
    i=np.arange(v-w);j=i-i%w+(i+1)%w
    need(np.array_equal(faces,np.stack([i,j,j+w,i+w],1)),'faces')
    t=np.frombuffer(data,dtype=[('f','<u4'),('s','<f4',(720,3)),('v','<f4',(v,3)),('d','u1',v-w)])
    frames=36 if plan=='08' else 72
    need(np.array_equal(t['f'],np.arange(1,frames+1)) and np.all(t['d']<=1),'clock')
    s=t['s'].astype(float).reshape(frames,15,48,3);x=t['v'].astype(float)
    need(np.isfinite(s).all() and np.isfinite(x).all(),'finite')
    phase=np.arange(frames)%36*np.pi/18
    theta=.08*np.sin(phase)*int(bits[2])
    rad=np.hypot(s[...,0],s[...,1]).mean(2)
    height=s[...,2].mean(2)
    amplitude=np.where((np.arange(frames)<36)&(frames==72),int(plan[0]),int(plan[1]))
    command=amplitude*int(bits[1])*np.sin(phase/2)**2
    need(np.max(abs((rad-rad[0]).max(1)*1000-command))<.0001,'pulse')
    pin=x[:,h['pins']]
    need(pin.shape[1]==w,'pins')
    z=pin[...,0]+1j*pin[...,1]
    track=np.hypot(abs(z-z[0]*np.exp(1j*theta[:,None])),pin[...,2]-pin[0,:,2])*1e6
    ring=x.reshape(frames,10*n+1,w,3)[:,2*n:5*n:n]
    edge=np.linalg.norm(np.roll(ring,-1,axis=2)-ring,axis=3)
    length=edge.reshape(frames,3,24,n).sum(-1)
    strain=(length[-36:]/length[0]-1)*100
    stats={'payload':hashlib.sha256(data).hexdigest(),'rim_um':round(float(track.max()),5)}
    allrings=x.reshape(frames,10*n+1,w,3)
    lengths=np.linalg.norm(np.roll(allrings,-1,axis=2)-allrings,axis=3)
    hoop=100*abs(lengths/lengths[0]-1)
    stats['peak_hoop_pct']=round(float(hoop.max()),6)
    stats['last_hoop_pct']=round(float(hoop[-36:].max()),6)
    if geometry:
        results=[gap(x[f],faces,t['d'][f],np.stack([height[f],rad[f]],1)) for f in range(frames)]
        stats.update(min_mm=round(min(g for g,k in results),6),inward_frames=sum(k>0 for g,k in results))
    return strain,s[-36:],pin[-36:],x[0],stats

def report(d):
    i,j,k=np.unravel_index(abs(d).argmax(),d.shape)
    return [round(float(d[i,j,k]),6),int(i+1),int(j+2),int(k),int((abs(d)>5).sum())]

def replay(path,source,geometry=False):
    lane=path.stem[4:];q,bits=lane.split('-')
    rows={};result={'cases':{},'mesh':{},'change':{},'lane':lane}
    with zipfile.ZipFile(path) as a:
        need(a.read('source.txt').decode().strip()==source,'source')
        files={f'raw/relief-{n}-{lane}-{p}.bin' for n in (2,3) for p in plans(bits)}
        need({f for f in a.namelist() if f.endswith('.bin')}==files and len(a.namelist())==len(set(a.namelist())),'census')
        for p in plans(bits):
            for n in (2,3):
                raw=a.read(f'raw/relief-{n}-{lane}-{p}.bin')
                row=decode(raw,n,q,bits,p,geometry,source.startswith('91ff18cf'))
                rows[n,p]=row
                need(np.array_equal(row[3],rows[n,'68'][3]),'rest')
                result['cases'][f'{n}-{p}']=row[-1]
            need(np.array_equal(rows[2,p][1],rows[3,p][1]),'support')
            result['mesh'][p]=report(rows[2,p][0]-rows[3,p][0])
        if bits!='000':
            for p,b in [('68r','68'),('88','68'),('68','08'),('88','08'),('86','66')]:
                changes=[]
                for n in (2,3):
                    u,v=rows[n,p],rows[n,b]
                    need(np.max(np.linalg.norm(u[1]-v[1],axis=-1))<1e-7,'support change')
                    changes.append(u[0]-v[0])
                result['change'][p+'-'+b]=[report(z) for z in changes+[changes[0]-changes[1]]]
            result['fresh_pin_delta_um']=max(float(np.linalg.norm(rows[n,'08'][2]-rows[n,'68'][2],axis=-1).max()*1e6) for n in (2,3))
        if 'receipt.json' in a.namelist() and a.getinfo('receipt.json').file_size:
            receipt=json.loads(a.read('receipt.json'))
            need(all(receipt[k]==result[k] for k in ('lane','mesh','change')),'provider disagreement')
            need(all(receipt['cases'][k]['payload']==v['payload'] for k,v in result['cases'].items()),'payload')
            result['receipt']=True
        else:
            result['receipt']=False
    return result

if __name__=='__main__':
    print(json.dumps(replay(Path(sys.argv[1]),sys.argv[2],'--geometry' in sys.argv),sort_keys=True))
