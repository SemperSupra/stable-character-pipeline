"""Verify retained ZIP bytes, native replay and trial identity against the manifest."""
from pathlib import Path
import hashlib,json,sys
from replay import need,replay
from cuts_replay import screen

def verify(root,index,full):
    results={}
    for key,record in sorted(index.items()):
        path=root/key
        need(hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256'],'archive '+key)
        if path.name.startswith('r45'):
            result=screen(path)
        else:
            result=replay(path,record['source'],full and not key.startswith('52823942302/'))
        expected=record['result']
        for field in ('mesh','change','receipt'):
            if field in expected:need(result[field]==expected[field],key+' '+field)
        need(result['cases'].keys()==expected['cases'].keys(),'cases')
        for k,r in result['cases'].items():
            for field,value in r.items():
                need(value==expected['cases'][k][field],key+' '+k+' '+field)
        results[key]=result
        print(key,'replayed',flush=True)
    for key,r in results.items():
        if key.startswith('52823942302/'):
            other=results[key.replace('52823942302','52824044912')]
            need(all(v['payload']==other['cases'][k]['payload'] for k,v in r['cases'].items()),'repeat')
    print('All archive and repeat checks passed')

if __name__=='__main__':
    verify(Path(sys.argv[1]),json.loads(Path(__file__).with_name('manifest.json').read_text()),'--full' in sys.argv)
