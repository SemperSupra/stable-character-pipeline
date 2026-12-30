"""Inject only the apothem allowance vector before the R44 capture."""
from pathlib import Path
import sys,os,runpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cuts import HISTORY,CUTS
sys.path.insert(0,str(HISTORY.parent/'wearable-r40-isolation'))
import factors
factors.EASE=CUTS[os.environ['CUT']]
runpy.run_path(str(HISTORY/'native.py'),run_name='__main__')
