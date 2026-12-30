from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
HISTORY=HERE.parent/'wearable-r44-history'
sys.path.insert(0,str(HISTORY))
CUTS={'shoulder':(6,4.5,5,8.5,9,8.5,5,4.5,4.5,4.5,6),
      'flank':(6,4.5,6,7.5,9,7.5,6,4.5,4.5,4.5,6)}
PLANS=('08','68')
