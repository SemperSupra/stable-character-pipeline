"""Verify the frozen R45 pair, including observed rest apothems."""
from replay import decode,report,np,need,Path,json,zipfile,sys,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'wearable-r45-cut'))
from cuts import CUTS

def screen(path):
    name=path.stem[4:]
    result={'cut':name,'mesh':{},'cases':{}}
    with zipfile.ZipFile(path) as a:
        need(a.read('source.txt').decode().strip()=='686bc315bc6f5b1cb15b414d506c3ae8597092d7','source')
        receipt=json.loads(a.read('receipt.json'))
        need(receipt['mm']==list(CUTS[name]) and receipt['cut']==name,'cut')
        for p in ['08','68']:
            pair=[]
            for n in (2,3):
                key=f'{name}-{n}-{p}'
                raw=a.read(f'raw/{key}.bin')
                need(hashlib.sha256(raw).hexdigest()==receipt['sha'][key],'digest')
                strain,skin,pin,rest,stats=decode(raw,n,'24','010',p,True,False)
                x=rest.reshape(10*n+1,24*n,3)[::n,::n,:2]
                mid=(x+np.roll(x,-1,axis=1))/2
                r=np.linalg.norm(skin[0,2:-2,:,:2],axis=2).mean(1)
                mm=1000*(np.linalg.norm(mid,axis=2)-r[:,None])
                need(np.max(abs(mm-np.array(CUTS[name])[:,None]))<.0001,'rest apothems')
                result['cases'][key]=stats
                pair.append(strain)
            result['mesh'][p]=report(pair[0]-pair[1])
        need(result['mesh']==receipt['mesh'],'path')
    return result

if __name__=='__main__':
    print(json.dumps(screen(Path(sys.argv[1])),sort_keys=True))
