"""Display-referred comparison grade of the real T09 camera renders.

Mix only the measured difference to the unshifted plate. The two masks follow
the projected cloud opening, in pixels on this specific 1280 x 720 frame.
No transfer to other frames or alteration of the source files.
"""
from pathlib import Path
import numpy as np
from PIL import Image
import io, json, hashlib,zipfile
R=Path(__file__).resolve().parent
orig=R.parent/'1280-4'/'T09-1486-5x.png'
def read(p):return json.loads(p.read_text(encoding='utf8'))
def frame(p):
    assert hashlib.sha256(p.read_bytes()).hexdigest()==read(p.with_suffix('.json'))['sha256']
    return np.asarray(Image.open(p),dtype='f')
def lum(im):
    return im@np.array([.2126,.7152,.0722],dtype='f')
base=frame(orig)
L=lum(base);Y,X=np.mgrid[0:720,0:1280].astype('f')
cloud=np.clip((L-95)/95,0,1);cloud=cloud**2*(3-2*cloud)
def soften(im,x,y):
    def falloff(w,h):return np.exp(-.5*(((X-x)/w)**2+((Y-y)/h)**2))
    wide=falloff(193,135)
    near=falloff(64,49)
    edge=falloff(21,19)
    w=.080+.068*wide+.235*near+.250*edge+cloud*(.08+.115*wide+.235*near)
    # Keep the local reductions of luminance that occur when the sun shifts away.
    w=np.maximum(w,np.clip((L-lum(im))*.021,0,.72))
    return np.rint(np.clip(base+(im-base)*np.clip(w,0,1)[:,:,None],0,255)).astype('uint8')

def export():
    summary={};picks={'O':orig}
    for k in 'ABCDE':
        path=R/f'T09-1486-{k}.png'
        if not path.with_suffix('.json').exists():continue
        meta=read(path.with_suffix('.json'));x,y=meta['halo_xy']
        final=soften(frame(path),x,y)
        dest=R/f'柔光-{k}.png'
        im=Image.fromarray(final)
        im.save(dest,compress_level=5);im.save(dest.with_suffix('.jpg'),quality=96,optimize=True,subsampling=0)
        a=lum(final)
        def avg(z):return round(float(z.mean()),1)
        summary[k]=dict(shift=meta['shift_deg'],center=[x,y],tower=avg(a[270:425,665:737]),truck=avg(a[538:610,380:530]),
            road=avg(a[645:703,608:702]),rim=avg(a[380:420,567:595]),cloud=avg(a[335:404,435:516]),
            n240=int((a[300:468,350:660]>=240).sum()),n250=int((a[300:468,350:660]>=250).sum()))
        assert np.array_equal(final,np.asarray(Image.open(dest)))
        print(k,summary[k],flush=True);picks[k]=dest
    if len(picks)!=6:return
    (R/'柔光核对.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
    import review
    review.images={k:Image.open(p) for k,p in picks.items()}
    full=review.sheet('柔光_原位与五个左移位置')
    close=review.sheet('柔光_塔边局部',(268,225,908,585))
    dest=R/'第11镜_五个位置_柔光与原渲染.zip'
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_STORED) as z:
        z.write(orig,'00_原位_5倍.png')
        for p in [full,close,R/'太阳左移_完整画面.jpg',R/'太阳左移_塔边局部.jpg',R/'试灯说明.md']:
            if p.exists():z.write(p,p.name)
        for k in 'ABCDE':
            tag=k+'_'+str(review.STOPS[k])+'度.png'
            z.write(picks[k],'柔光/'+tag)
            z.write(review.files[k],'原渲染/'+tag)
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        assert len([n for n in z.namelist() if n.endswith('png')])==11
        for n in z.namelist():
            if n.endswith('png'):Image.open(io.BytesIO(z.read(n))).verify()
        print('CHECKED',dest.name,dest.stat().st_size)
if __name__=='__main__':export()
