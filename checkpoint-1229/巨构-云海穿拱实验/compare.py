"""Make matched, ungraded comparison boards and a brief numerical check of visibility."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import numpy as np, json,hashlib
P=Path(__file__).resolve().parent
def still_meta(name):
    path=P/(name+'.png')
    with Image.open(path) as im:
        im.load()
        def stamp(key):
            try:return im.text[key].encode('latin-1').decode('utf8')
            except UnicodeError:return im.text[key]
        png=dict(file=path.name,origin=stamp('File'),frame=int(stamp('Frame')),camera=stamp('Camera'),
                 samples=int(stamp('cycles.ViewLayer.samples')),size=list(im.size),
                 sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    side=path.with_suffix('.json')
    if side.exists():
        data=json.loads(side.read_text(encoding='utf8'))
        for key,v in png.items():assert data[key]==v,(key,data[key],v)
        return data
    # Blender writes the PNG before returning to the Python post-render callback.
    # Record the actual embedded fields separately from the verified scene settings.
    base=json.loads((P/'基底核对.json').read_text(encoding='utf8'))
    check=json.loads((P/'工程复核.json').read_text(encoding='utf8'))
    assert png['camera']==base['camera']==check['camera']
    assert png['frame']==base['frame']==1006
    assert png['samples']==6 and png['size']==[1280,720]
    assert check['lens']==base['lens'] and check['sun']==base['energy']
    assert check['world']==base['world'] and check['view']==base['view']
    if name=='原版':
        assert Path(png['origin']).name=='雪线巨拱_联合08_雪山.blend'
        assert png['sha256']=='708ac0765217ba0ed328ae9f146ace07ad18f58770b1fbc90bfcb5798a6e5f79'
    else:assert Path(png['origin'])==Path(check['file']) and check['tests']['1006_True']==[18,1.0]
    scene=dict(lens=base['lens'],cam_matrix=base['matrix'],world=base['world'],sun=base['energy'],exp=base['view'][2])
    evidence={'PNG':png,'基底核对与工程复核':scene,'说明':'PNG 写出后未取得独立渲染记录，未比较采样种子。'}
    (P/(name+'_图内核对.json')).write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf8')
    return {**png,**scene}
A,B=[still_meta(k) for k in ['原版','实验']]
if 'seed' in A and 'seed' in B:assert A['seed']==B['seed']
for k in ('size','frame','camera','lens','cam_matrix','world','sun','exp','samples'):
    if k=='cam_matrix':
        assert np.allclose(A[k],B[k],rtol=0,atol=.0002),k
    else:assert A[k]==B[k],k
for m in (A,B):
    assert hashlib.sha256((P/m['file']).read_bytes()).hexdigest()==m['sha256']
    with Image.open(P/m['file']) as img:img.verify()
a,b=[Image.open(P/m0['file']).convert('RGB') for m0 in (A,B)]
assert a.size==b.size==tuple(A['size'])
w,h=a.size
font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',21)
index=ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf',21)
meta=ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf',17)
def board(dest,y=0):
    bar=55
    base=Image.new('RGB',(w,2*(bar+h-y)),(12,20,29))
    dr=ImageDraw.Draw(base)
    for j,(src,tag,name) in enumerate([(a,'A','联合 08   ·   原版'),(b,'B','联合 08   ·   云海穿拱')]):
        top=j*(bar+h-y)
        dr.text((22,top+bar/2+1),tag,font=index,anchor='lm',fill=(149,194,213))
        dr.line((56,top+18,56,top+bar-18),fill=(68,93,106),width=1)
        dr.text((76,top+bar/2),name,font=font,anchor='lm',fill=(222,230,235))
        dr.text((w-23,top+bar/2+1),'07     /     F 1006       ·       30.85 mm',anchor='rm',fill=(158,177,190),font=meta)
        base.paste(src.crop((0,y,w,h)),(0,top+bar))
    base.save(P/dest,icc_profile=a.info.get('icc_profile'))
    with Image.open(P/dest) as chk:
        for j,src in enumerate([a,b]):
            top=j*(bar+h-y)+bar
            assert np.array_equal(np.asarray(chk.crop((0,top,w,top+h-y))),np.asarray(src)[y:,:,:])
board('1006_同机位对照.png')
board('1006_桥下局部对照.png',int(.506*h))
roi={'天空':(.03,.025,.43,.225),'拱顶':(.425,.22,.76,.345),'拱内透空':(.35,.427,.526,.505),'拱脚':(.025,.755,.215,.95),'塔前':(.55,.64,.686,.795),'近谷':(.38,.825,.79,1),'右山':(.758,.585,.98,.78),'下三分之一':(.0,.667,1.,1.)}
metrics={}
for name,(x0,y0,x1,y1) in roi.items():
    arrays=[np.asarray(im,dtype=float)[int(y0*h):int(y1*h),int(x0*w):int(x1*w)] for im in (a,b)]
    ya,yb=[arr@np.array([.2126,.7152,.0722]) for arr in arrays]
    metrics[name]=dict(rect=[x0,y0,x1,y1],Y=[round(float(ar.mean()),2) for ar in (ya,yb)],std=[round(float(ar.std()),2) for ar in (ya,yb)],
      RGB=[ar.mean(axis=(0,1)).round(1).tolist() for ar in arrays],change=round(float(np.abs(ya-yb).mean()),2),delta_gt_12=round(float((np.abs(ya-yb)>12).mean()),3))
    print(name,metrics[name])
(P/'画面对比.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2),encoding='utf8')
