from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math, json, hashlib
root=Path('results')
shots=sorted([*root.glob('views/**/*.png'), *root.glob('*/one-side.png')])
assert shots
stats=[]
for p in shots:
 with Image.open(p) as image:
    w,h=image.size
    stats.append(dict(path=p.relative_to(root).as_posix(),width=w,height=h,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
(root/'image-inventory.json').write_text(json.dumps(stats,indent=2))
print('SHOTS',len(shots))
for item in stats:print('IMAGE',item['path'],item['width'],item['height'])
out=root/'inspection'
out.mkdir()
font=ImageFont.truetype('DejaVuSans.ttf',14)
for group,items,cols,rows,width,height in [
 ('mobile',[r for r in stats if r['width']<1000],4,2,325,690),
 ('desktop',[r for r in stats if r['width']>=1000],2,2,680,490)]:
 for start in range(0,len(items),rows*cols):
    sheet=Image.new('RGB',(cols*(width+5),rows*(height+28)),'#eee')
    for j,item in enumerate(items[start:start+rows*cols]):
        x=(j%cols)*(width+5)
        y=(j//cols)*(height+28)
        pic=Image.open(root/item['path']).convert('RGB')
        if pic.height>1200:pic=pic.crop((0,0,pic.width,min(pic.height,980)))
        pic.thumbnail((width,height))
        ImageDraw.Draw(sheet).text((x,y+2),item['path'][-39:],fill='black',font=font)
        sheet.paste(pic,(x,y+24))
    sheet.save(out/f'{group}-{start//(rows*cols):02}.jpg',quality=87,optimize=True)
print('SHEETS',len(list(out.glob('*.jpg'))))

