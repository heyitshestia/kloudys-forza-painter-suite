import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from line_fidelity import measure,stations

ref=np.zeros((30,70,3),np.uint8)
ref[14:17,2:66]=[240,50,10]
owner=np.zeros(ref.shape[:2],np.uint8)
owner[14:17,2:66]=1
owner[:,30:35]=0
ref[:,30:35]=[77,88,99]
fields=stations(ref,[{"name":"rail","owner":1,"points":[[3,15],[64,15]]}],owner)
def score(im):
    return measure(im,fields)["rail"]
perfect=score(ref)
assert perfect["hits"]==perfect["stations"] and perfect["longest_miss_px"]==0
broken=ref.copy()
broken[:,10:17]=0
miss=score(broken)
assert 6<=miss["longest_miss_px"]<=8 and miss["stations"]==perfect["stations"]
assert miss["width_mae_px"]>0 and miss["cross_section_rgb_mae"]>0
wide=ref.copy()
wide[13:18,40:55]=[240,50,10]
assert score(wide)["width_mae_px"]>0 and score(wide)["hits"]==perfect["hits"]
assert score(np.zeros_like(ref))["hits"]==0
print("Visible-reference, no-line, broken-line, intentional gap and over-wide controls passed")
