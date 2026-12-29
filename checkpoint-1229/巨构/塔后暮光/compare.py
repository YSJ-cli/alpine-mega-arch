"""Assemble a matched proof sheet without grading or drawing on any of the frames."""
from pathlib import Path
import hashlib, json, sys, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parent
batch = root / (sys.argv[1] if len(sys.argv)>1 else '1280-4')
gains = (1,2,3,5,8,10)
pictures, records = {}, {}
for g in gains:
    file = batch/f'T09-1486-{g}x.png'
    rec = json.loads(file.with_suffix('.json').read_text(encoding='utf8'))
    assert rec['sha256']==hashlib.sha256(file.read_bytes()).hexdigest()
    assert rec['frame']==1486 and rec['gain']==g and abs(rec['sun']-.936*g)<.0001
    im = Image.open(file)
    im.load()
    assert im.size==(rec['width'],rec['height']) and im.mode=='RGB'
    pictures[g], records[g] = im,rec
assert len(set(rec['sha256'] for rec in records.values()))==len(gains)
for key in ['source','camera','frame','lens','matrix','seed','shutter','motion_blur','width','height','samples','exposure','look','transform','device']:
    assert all(rec[key]==records[1][key] for rec in records.values()),key

def panel(name,rect=None):
    ims = [pictures[k].crop(rect) if rect else pictures[k] for k in gains]
    w, h = ims[0].size
    header, margin, gap = (72,28,16) if rect is None else (52,18,12)
    rows = len(gains)//2
    sheet = Image.new('RGB',(2*w+gap+margin*2,rows*(h+header)+(rows-1)*gap+margin), '#121417')
    pen = ImageDraw.Draw(sheet)
    def font(size,bold=False):
        return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',size)
    keyfont = font(round(.48*header),True)
    micro = font(round(.31*header))
    for idx, (k,im) in enumerate(zip(gains,ims)):
        x = margin+(idx%2)*(w+gap)
        y = (idx//2)*(header+h+gap)
        sheet.paste(im, (x,y+header))
        pen.text((x+1,y+header//2),f'{k}×'+('  原强度' if k==1 else ''),font=keyfont,anchor='lm',fill='#F0F1F2')
        pen.text((x+w-2,y+header//2+1),'第 11 镜    /    1486 帧'+('    /    局部' if rect else ''),font=micro,anchor='rm',fill='#AEB5BF')
    path = root/(name+'.jpg')
    for q in [96,94,92,90,88,86,84,82,80,78]:
        sheet.save(path,quality=q,subsampling=0,optimize=True)
        if path.stat().st_size<995000: break
    with Image.open(path) as test:
        test.load()
        assert test.size==sheet.size
    print(name,sheet.size,q,path.stat().st_size)
    return path

def stats(im):
    a = np.array(im,dtype=np.float32)
    lum = a[:,:,0]*.2126 + a[:,:,1]*.7152 + a[:,:,2]*.0722
    w,h = im.size
    def part(x0,y0,x1,y1):
        ss = np.s_[round(y0*h/720):round(y1*h/720),round(x0*w/1280):round(x1*w/1280)]
        return [round(float(lum[ss].mean()),2),np.round(a[ss].mean((0,1)),1).tolist()]
    return dict(left=part(470,342,562,411),core=part(567,380,595,420),tower=part(665,270,737,425),
                clear=part(932,128,1124,252),truck=part(380,538,530,610),road=part(608,645,702,703),
                white=int((a.min(2)>=254).sum()),luma=np.round(np.percentile(lum,[.1,5,50,90,95,99,99.9]),2).tolist())
data = {g:stats(im) for g,im in pictures.items()}
for k,d in data.items(): print(k,d)
(root/'measurement.json').write_text(json.dumps(data,indent=2),encoding='utf8')
sheet = panel('塔后暮光_同帧对比')
scale = pictures[1].width/1280
crop = panel('塔后暮光_塔身局部',tuple(round(scale*x) for x in (302,165,942,525)))
with zipfile.ZipFile(root/'第11镜_塔后暮光_试灯图.zip','w',compression=zipfile.ZIP_STORED) as z:
    for item in [sheet,crop]+[batch/f'T09-1486-{k}x.png' for k in gains]:
        z.write(item,item.name)
with zipfile.ZipFile(root/'第11镜_塔后暮光_试灯图.zip') as z:
    assert z.testzip() is None
