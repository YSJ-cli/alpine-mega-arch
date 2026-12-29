"""Check light orientation, provenance and render statistics. No adjustments to the frames."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,hashlib,zipfile,sys
import numpy as np

R=Path(__file__).resolve().parent
STOPS={'O':0,'A':3,'B':5.5,'C':6.5,'D':8,'E':11.8}
def read(path):return json.loads(path.read_text(encoding='utf8'))
files={'O':R.parent/'1280-4'/'T09-1486-5x.png'}
checks={r['id']:r for r in read(R/'重开验证.json') if r['frame']==1486}
base=read(files['O'].with_suffix('.json'))
images={};meas={}
for k,deg in STOPS.items():
    path=files.get(k,R/f'T09-1486-{k}.png')
    log=path.with_suffix('.json')
    if not log.exists():continue
    m=read(log)
    assert m['sha256']==hashlib.sha256(path.read_bytes()).hexdigest()
    for field in ('camera','frame','matrix','lens','exposure','shutter','device','seed'):
        assert m[field]==base[field],(field,m[field],base[field])
    if k!='O':
        assert m['id']==k and m['shift_deg']==deg and m['local_glow']==1.
        assert m['sun']==checks[k]['sun'] and m['halo_xy']==checks[k]['halo_xy'] and m['spp']==4
        assert abs(m['energy']-base['sun'])<.0001
    im=Image.open(path);im.load();assert im.mode=='RGB' and im.size==(1280,720)
    images[k]=im;files[k]=path
    a=np.asarray(im).astype('f')
    y=a@np.array([.2126,.7152,.0722],dtype='f')
    zone=y[300:468,350:660]
    def value(v):return round(float(v),2)
    def region(x0,y0,x1,y1):return value(y[y0:y1,x0:x1].mean())
    x0,y0=checks[k]['halo_xy']
    yy,xx=np.where(zone>=250)
    stats=dict(angle=deg,center=[x0,y0],bright_pixels=int(len(xx)),mean_bright_x=value((xx+350).mean()) if len(xx) else None,
               bright_240=int(np.sum(zone>=240)),pure_white=int(np.sum((a[300:468,350:660].min(2)>=254))),
               tower=region(665,270,737,425),truck=region(380,538,530,610),road=region(608,645,702,703),
               rim=region(567,380,595,420),right=region(932,128,1124,252),cloud=region(435,335,516,404))
    meas[k]=stats
    print(k,stats,flush=True)
    jpg=R/f'T09-1486-{k}.jpg'
    if not jpg.exists() or jpg.stat().st_mtime<path.stat().st_mtime:im.save(jpg,quality=96,subsampling=0,optimize=True)
if len(images)<6:sys.exit(0)
assert len({hashlib.sha256(p.read_bytes()).digest() for p in files.values()})==6
(R/'同帧核对.json').write_text(json.dumps(meas,ensure_ascii=False,indent=2),encoding='utf8')
def font(size,bold=False):
    return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',size)
def sheet(name,rect=None):
    panels=[im.crop(rect) if rect else im for im in images.values()]
    w,h=panels[0].size
    gap=12 if rect else 20
    cap=52 if rect else 78
    montage=Image.new('RGB',(w*2+3*gap,(h+cap)*3+gap*2),'#101317')
    pen=ImageDraw.Draw(montage)
    for i,(k,im) in enumerate(zip(images,panels)):
        x=gap+i%2*(w+gap);y=(i//2)*(h+cap)+gap//2
        montage.paste(im,(x,y+cap))
        tag='原位' if k=='O' else k+'   左移 '+str(STOPS[k])+'°'
        pen.text((x+1,y+cap/2),tag,font=font(round(cap*.46),True),anchor='lm',fill='#F4EEE3')
        pen.text((x+w-1,y+cap/2),'5× 暮光    /    '+('塔边局部' if rect else '第 11 镜    ·    1486 帧'),font=font(round(cap*.32)),anchor='rm',fill='#B3BDC8')
    dest=R/(name+'.jpg')
    for q in range(96,73,-2):
        montage.save(dest,quality=q,subsampling=0,optimize=True)
        if dest.stat().st_size<985000:break
    test=Image.open(dest);test.load()
    for i,panel in enumerate(panels):
        x=gap+i%2*(w+gap);y=(i//2)*(h+cap)+gap//2+cap
        err=np.abs(np.asarray(test.crop((x,y,x+w,y+h)),dtype='f')-np.asarray(panel)).mean()
        assert err<5
    print(dest.name,test.size,q,dest.stat().st_size)
    return dest
full=sheet('太阳左移_完整画面')
crop=sheet('太阳左移_塔边局部',(268,225,908,585))
pack=R/'第11镜_原位与五个左移位置.zip'
with zipfile.ZipFile(pack,'w',compression=zipfile.ZIP_STORED) as z:
    for f in [full,crop]:z.write(f,f.name)
    for k,f in files.items():z.write(f,'T09-1486-'+('原位' if k=='O' else k+'_'+str(STOPS[k])+'度')+'.png')
with zipfile.ZipFile(pack) as z:
    assert z.testzip() is None and len(z.namelist())==8
    assert all(z.read(filename)==p.read_bytes() for filename,p in zip(z.namelist()[2:],files.values()))
print('CHECKED',pack.name,pack.stat().st_size)
