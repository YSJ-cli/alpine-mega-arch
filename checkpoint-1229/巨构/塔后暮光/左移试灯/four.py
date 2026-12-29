"""Package the four completed iterations with their reference. No render jobs."""
import hashlib,json,zipfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
R=Path(__file__).resolve().parent
tags={'A':'3','C':'6.5','D':'8','E':'11.8'}
orig=R.parent/'1280-4'/'T09-1486-5x.png'
def check(path):
    rec=json.loads(path.with_suffix('.json').read_text(encoding='utf8'))
    assert rec['sha256']==hashlib.sha256(path.read_bytes()).hexdigest()
    return rec
base=check(orig)
def font(size,bold=False):
    return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',size)
bundle={'00_原位_5倍.png':orig,'试灯说明.md':R/'试灯说明.md'}
for label,prefix in [('原渲染','T09-1486-'),('柔光','柔光-')]:
    full=Image.new('RGB',(2008,1268),'#101317')
    close=Image.new('RGB',(1328,856),'#101317')
    for i,(tag,deg) in enumerate(tags.items()):
        path=R/(prefix+tag+'.png')
        if label=='原渲染':
            r=check(path)
            assert r['id']==tag and r['shift_deg']==float(deg) and r['spp']==4
            for key in ['camera','frame','matrix','lens','exposure','shutter','device','seed']:
                assert r[key]==base[key]
        im=Image.open(path);im.load();assert im.mode=='RGB' and im.size==(1280,720)
        bundle[f'{label}/{tag}_{deg}度.png']=path
        for panel,frame,margin,top in [(full,im.resize((968,545),Image.Resampling.LANCZOS),24,76),
                                      (close,im.crop((268,225,908,585)),16,58)]:
            x=margin+i%2*(frame.width+margin);y=(i//2)*(top+frame.height)
            panel.paste(frame,(x,y+top))
            draw=ImageDraw.Draw(panel)
            draw.text((x,y+top//2),tag+'   左移 '+deg+'°',anchor='lm',fill='#F7EBD9',font=font(round(top*.44),True))
            draw.text((x+frame.width,y+top//2),label+'   /   5× 暮光   ·   1486 帧',anchor='rm',fill='#B5BFC8',font=font(round(top*.30)))
    for panel,tag in [(full,'同帧'),(close,'塔边')]:
        dest=R/f'四个位置_{label}_{tag}.jpg'
        panel.save(dest,quality=94,optimize=True,subsampling=0)
        Image.open(dest).verify();bundle[dest.name]=dest
        print(dest.name,dest.stat().st_size)
dest=R/'第11镜_原位和四个位置_原渲染与柔光.zip'
with zipfile.ZipFile(dest,'w',zipfile.ZIP_STORED) as z:
    for name,path in bundle.items():z.write(path,name)
with zipfile.ZipFile(dest) as z:
    assert z.testzip() is None and len(z.namelist())==14
    assert all(z.read(name)==p.read_bytes() for name,p in bundle.items())
print('verified',dest,dest.stat().st_size)
