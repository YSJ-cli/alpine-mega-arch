"""仅本机复核已验收同一底图配对。只出数值，不改图，不写回素材。"""
import os
for v in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[v]='1'
import json,io,hashlib
from pathlib import Path
import numpy as np
from PIL import Image
H=Path(__file__).resolve().parent
B=H.parent
files={int(k):B/v for k,v in {"13":"独立样片/70/处理前.jpg","14":"独立样片/70/处理后.jpg","15":"独立样片/70/暗部候选.png","16":"独立样片/70/独立回执.json","17":"独立样片/70/独立底图.png","18":"独立样片/70/验收.json"}.items()}
def req(b):
    if not b:raise RuntimeError('check')
def photo(i,r):
    path=files[i].resolve()
    req(path.is_relative_to(B.resolve()) and 0<path.stat().st_size<1000000)
    d=path.read_bytes()
    req(0<len(d)<1000000 and hashlib.sha256(d).hexdigest() in r)
    with Image.open(io.BytesIO(d)) as im:
        req(im.size==(1024,576))
        data=np.asarray(im.convert('RGB'),dtype=np.float64)/255
    req(np.isfinite(data).all())
    return data
w=np.array([.2126,.7152,.0722])
def lin(c):return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def enc(c):return np.where(c<=.0031308,12.92*c,1.055*np.maximum(0,c)**(1/2.4)-.055)
def y(c):return np.sum(c*w,axis=-1)
def lab(c):
    # 线性显示标准色域，标准日光白点，近似比较色差。非场景辐射量。
    t=c@np.array([[.4124564,.2126729,.0193339],[.3575761,.7151522,.119192],[.1804375,.072175,.9503041]])
    t/=np.array([.95047,1,1.08883]);f=np.where(t>(6/29)**3,np.cbrt(t),t*(29/6)**2/3+4/29)
    return np.stack((116*f[...,1]-16,500*(f[...,0]-f[...,1]),200*(f[...,1]-f[...,2])),axis=-1)
def quant(a):
    if not a.size:return None
    return np.quantile(a,[.01,.1,.5,.9,.99]).tolist()
def frac(m):return float(np.mean(m)) if m.size else None
def tile(a):
    return a.reshape(18,32,32,32).transpose(0,2,1,3)
def numeric(a,b):
    al=lin(a);bl=lin(b);ya=y(al);yb=y(bl);ea=y(a);eb=y(b)
    ab=lab(al);bb=lab(bl)
    de=np.linalg.norm(bb-ab,axis=2);chroma=np.linalg.norm(bb[...,1:]-ab[...,1:],axis=2)
    mid=(ea>=.10)&(ea<.65);spec=ea>=.8
    shadow=(ea>=.02)&(ea<.25)
    neutral=(np.ptp(a,axis=2)<.03)&(ea>.08)&(ea<.70)
    high=tile(ea);low=tile(eb)
    aavg=high.mean(axis=(2,3));bavg=low.mean(axis=(2,3))
    ah=high-aavg[...,None,None];bh=low-bavg[...,None,None]
    ast=np.sqrt(np.mean(ah**2,axis=(2,3)));bst=np.sqrt(np.mean(bh**2,axis=(2,3)))
    use=(ast>=2/255)&(bst>=2/255)
    rho=np.mean(ah*bh,axis=(2,3))/np.maximum(ast*bst,1e-12)
    sh=(aavg<.25)&use
    grad=[]
    for axis in (0,1):
        dg=np.diff(ea,axis=axis);dr=np.diff(eb,axis=axis)
        g=np.abs(dg)>=3/255
        gs=g&np.take(shadow,range(shadow.shape[axis]-1),axis=axis)
        grad.append(dict(strong=int(g.sum()),edge_flip=frac((dg*dr)[g]<0),
            shadow=int(gs.sum()),shadow_retain=quant(np.abs(dr[gs]/dg[gs])),shadow_flat=frac(np.abs(dr[gs])<1/255),
            global_retain=quant(np.abs(dr[g]/dg[g]))))
    bins=[0,.02,.05,.1,.2,.25,.35,.5,.65,.8,.95,1.001]
    bands=[]
    for l,h in zip(bins,bins[1:]):
        sel=(ea>=l)&(ea<h)
        if not sel.any():continue
        bands.append(dict(lo=l,n=int(sel.sum()),delta_code=quant(255*(eb-ea)[sel]),difference=quant(de[sel]),chroma=quant(chroma[sel])))
    return dict(tiles=int(use.sum()),shadow_tiles=int(sh.sum()),rho=quant(rho[use]),contrast_ratio=quant(bst[use]/ast[use]),
      shadow_contrast=quant(bst[sh]/ast[sh]),shadow_delta=quant(255*(eb-ea)[shadow]),lightness_change=quant(bb[...,0]-ab[...,0]),
      chroma_drift=quant(chroma),neutral_drift=quant(chroma[neutral]),mid_delta=quant(255*(eb-ea)[mid]),highlight_delta=quant(255*(eb-ea)[spec]),
      above_white_before=frac(np.max(a,axis=2)>=254/255),above_white_after=frac(np.max(b,axis=2)>=254/255),
      crushed_before=frac(np.max(a,axis=2)<=2/255),crushed_after=frac(np.max(b,axis=2)<=2/255),
      linear_difference=quant(yb-ya),changed=frac(np.any(a!=b,axis=2)),strong=frac(np.abs(eb-ea)>2/255),edge=grad,bands=bands)
def main():
    receipt=files[16].read_text(encoding='utf-8-sig')
    technical=files[18].read_text(encoding='utf-8-sig')
    req(list(json.loads(receipt).values())[0] and list(json.loads(technical).values())[0])
    a=photo(17,receipt);b=photo(15,receipt)
    stats=numeric(a,b)
    score=[[float(np.abs(photo(i,technical)-base).mean()*255) for base in (a,b)] for i in (13,14)]
    stats.update(preview_distance=score,units='display_rgb_approximation',original=True,single_pair=True)
    return stats
if __name__=='__main__':
    report=H/'第十任独立货车配对复验.json'
    data=main()
    with report.open('x',encoding='utf-8') as w:json.dump(data,w,ensure_ascii=False,allow_nan=False,indent=2)
