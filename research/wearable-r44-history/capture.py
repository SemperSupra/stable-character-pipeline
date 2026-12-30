"""One factory startup per history. No state or cache reuse between histories."""
import os
from pathlib import Path
import subprocess
import sys
import hashlib

HERE = Path(__file__).resolve().parent
def plans(bits):
    return ('68',) if bits=='000' else ('68','68r','88','08','66','86')

def run(root, lane, out):
    q,bits=lane.split('-')
    if q not in ('12','24') or bits not in ('010','111','000'):
        raise ValueError(lane)
    data=(root/'native-blender-sew-plane-20261209/screen.py').read_bytes()
    if hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()!='7ce72b04fa1088b698ed7bcbc81fbbe8815486b9':
        raise ValueError('screen')
    out.mkdir(exist_ok=False)
    for plan in plans(bits):
        for n in (2,3):
            cell=f'relief-{n}-{q}'
            name=f'{cell}-{bits}'
            print(name,plan,flush=True)
            subprocess.run(['blender','-b','--factory-startup','--disable-autoexec','-t','2',
                '--python-exit-code','12','--python',HERE/'native.py','--',root,cell,name,
                out/f'{name}-{plan}.bin'],env=dict(os.environ,HISTORY=plan,OMP_NUM_THREADS='2'),
                check=True,timeout=420)

if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(),sys.argv[2],Path(sys.argv[3]).resolve())
