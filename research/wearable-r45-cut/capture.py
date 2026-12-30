import os,subprocess,sys,hashlib
from pathlib import Path
from cuts import CUTS,HERE,PLANS
root,cut,out=sys.argv[1:]
data=(Path(root)/'native-blender-sew-plane-20261209/screen.py').read_bytes()
if hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()!='7ce72b04fa1088b698ed7bcbc81fbbe8815486b9':
    raise ValueError('screen')
if cut not in CUTS:raise ValueError(cut)
Path(out).mkdir()
for p in PLANS:
    for n in (2,3):
        lane=f'relief-{n}-24'
        subprocess.run(['blender','-b','--factory-startup','--disable-autoexec','-t','2',
            '--python-exit-code','12','--python',HERE/'native.py','--',root,lane,lane+'-010',
            Path(out)/f'{cut}-{n}-{p}.bin'],env=dict(os.environ,CUT=cut,HISTORY=p,OMP_NUM_THREADS='2'),check=True,timeout=420)
