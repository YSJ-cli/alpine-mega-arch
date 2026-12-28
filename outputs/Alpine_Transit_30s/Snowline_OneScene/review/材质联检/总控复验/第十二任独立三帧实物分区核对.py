"""独立镜同次结果暗部对照。只读复验证据与已核对的两组像素，不输出图像。"""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='2'
from pathlib import Path
from PIL import Image
import numpy as np
import io,hashlib,json,runpy
def read(f):return json.loads(f.read_text('utf-8-sig'))
def get(o,*ix):
 for k in ix:o=list(o.values())[k] if type(o)==dict else o[k]
 return o
def check(k):
 if not k:raise ValueError('独立镜证据待核')
def view(paths,key):
 f=paths[key];check(0<f.stat().st_size<1000000)
 b=f.read_bytes();check(0<len(b)<1000000 and hashlib.sha256(b).hexdigest()==key)
 with Image.open(io.BytesIO(b)) as src:
  check(src.size==(1024,576));a=np.asarray(src.convert('RGB'),dtype=np.int16)
 return a
def block(z):
 return z.reshape(6,96,8,128).transpose(0,2,1,3).reshape(6,8,-1)
def stats(z):
 if z.size==0:return []
 return np.percentile(z,[0,5,25,50,75,95,100]).tolist()
def run(d,want):
 inspect=runpy.run_path(str(d/'第十二任抽样归属复核.py'))['inspect']
 status=inspect(d)
 check(not status['未归属实物数'] and not status['未读超限或空图数'])
 imgs={}
 for f in d.parent.rglob('*'):
  if f.suffix.lower() not in ['.png','.jpg','.jpeg','.webp']:continue
  check(0<f.stat().st_size<1000000)
  data=f.read_bytes();check(0<len(data)<1000000)
  imgs[hashlib.sha256(data).hexdigest()]=f
 ev={get(q,0):q for q in [read(f) for f in d.glob('第十一任*独立*复验*.json')]}
 check(all(k in ev for k in want))
 results=[]
 for k in want:
  e=ev[k]
  check(k in [21,70,119] and get(e,1)==240+k and len(get(e,8))==48)
  a,b=[view(imgs,get(e,i)) for i in (2,3)]
  dlt=b-a
  w=np.array([2126,7152,722]);u=(a@w)/10000.;v=(b@w)/10000.
  dz=v-u;changed=np.any(dlt!=0,axis=2)
  check(np.all(dz[~changed]==0) and np.all(np.isfinite(dz)))
  grid=block(dz);gg=block(changed)
  bands=[]
  limits=[0,8,16,24,32,48,64,80,96,128,160,192,224,256]
  for x,y in zip(limits,limits[1:]):
   mask=(u>=x)&(u<y);z=dz[mask];nc=int(np.count_nonzero(changed&mask))
   bands.append(dict(下界=x,上界不含=y,像素=int(mask.sum()),变化数=nc,亮度差分位=stats(z),变化比例=nc/max(1,int(mask.sum()))))
  total=int(changed.sum())
  check(sum(q['变化数'] for q in bands)==total and int(gg.sum())==total)
  edges=[]
  for axis in [0,1]:
   dx=np.diff(u,axis=axis);dy=np.diff(v,axis=axis)
   sel=abs(dx)>=4
   edges.append(dict(强边像素对=int(sel.sum()),方向翻转=int(np.sum((dx*dy<0)&sel)),变平=int(np.sum((dy==0)&sel)),
    强边对比变化分位=stats((abs(dy)-abs(dx))[sel]),局部变化梯度分位=stats(abs(dx-dy))))
  # 对亮度低于三十二级的变化做独立的整数码值检查。色度用通道差分，避免在接近黑色时除以亮度。
  dark=u<32;sh=(u<64);hi=(u>=128)
  chrom=np.ptp(dlt,axis=2)
  extra=np.any((b==255)&(a<255),axis=2);newblack=np.any((b==0)&(a>0),axis=2)
  summary=dict(局部帧=k,源帧=240+k,像素=u.size,有变像素=total,有变比例=total/u.size,
    亮度下降像素=int(np.sum(dz<0)),新增顶白像素=int(extra.sum()),新增零通道像素=int(newblack.sum()),
    任一通道下降像素=int(np.any(dlt<0,axis=2).sum()),色差改变最大码值=int(chrom.max()),
    受影响亮度范围=stats(u[changed]),提升码值分布=stats(dz[changed]),每通道绝对最大差=int(abs(dlt).max()),
    暗区像素=int(dark.sum()),暗区有变像素=int((dark&changed).sum()),低于六十四级有变像素=int((sh&changed).sum()),
    中间亮度以上变化像素=int((hi&changed).sum()),全局亮度中位差=float(np.median(v)-np.median(u)),
    全局逐像素差中位=float(np.median(dz)),任意变化分区=int((gg.sum(axis=2)>0).sum()),
    分区中位有变数=int((np.median(grid,axis=2)!=0).sum()),分区有变像素数=gg.sum(axis=2).tolist(),
    分区最大提亮=grid.max(axis=2).tolist(),相邻像素检查=edges,亮度区间=bands)
  results.append(summary)
 return dict(解释='同一帧的一次渲染结果与其暗部候选。亮度是八位显示域加权读数。变化不等于主观提升。三十二、六十四、一百二十八级和相邻差四级仅用于统计分层。',分位顺序=[0,5,25,50,75,95,100],样本=results,
  变化像素总计=sum(q['有变像素'] for q in results),总像素=sum(q['像素'] for q in results),
  亮度下降合计=sum(q['亮度下降像素'] for q in results),新增顶白合计=sum(q['新增顶白像素'] for q in results),
  中间亮度以上变化合计=sum(q['中间亮度以上变化像素'] for q in results),
  强边翻转合计=sum(t['方向翻转'] for q in results for t in q['相邻像素检查']))
if __name__=='__main__':
 d=Path(__file__).resolve().parent;out=run(d,[21,70,119]);dest=d/'第十二任独立三帧实物分区核对.json'
 if dest.is_file():check(read(dest)==out)
 else:
  with dest.open('x',encoding='utf-8') as f:json.dump(out,f,ensure_ascii=False,indent=2,allow_nan=False)
