"""Verify matching result pixels and their offset in planning screenshots."""
from PIL import Image
import json, pathlib
from collections import Counter
root=pathlib.Path(__file__).parent
out={}
for view in ('season','plan','window','draft','team','partners'):
 for w in (320,390,1280):
  a,b=[Image.open(root/f'{prefix}-{view}-{w}.png').convert('RGB') for prefix in ['before','after']]
  assert a.width==b.width==w
  def rows(img):
   indices={}
   for y in range(img.height):
    line=img.crop((0,y,img.width,y+1))
    if len(line.getcolors(1000) or [])>15:
     indices.setdefault(line.tobytes(),[]).append(y)
   return {r:i[0] for r,i in indices.items() if len(i)==1}
  first,second=rows(a),rows(b)
  shifts=Counter(second[r]-i for r,i in first.items() if r in second and 280<i<780)
  out[f'{view}-{w}']=dict(before_height=a.height,after_height=b.height,identical_distinct_rows_in_y281_to_779_by_vertical_shift=dict(shifts.most_common(4)))
(root/'visual-position-metrics.json').write_text(json.dumps(out,indent=2)+'\n')
