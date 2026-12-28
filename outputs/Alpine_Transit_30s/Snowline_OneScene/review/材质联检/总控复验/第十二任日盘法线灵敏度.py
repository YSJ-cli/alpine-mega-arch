"""仅分析原日盘畅通点。以确定性角向积分检查三十七点取样误差，建立试验法线角预算。"""
import os,runpy
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='2'
D=Path(__file__).resolve().parent
import numpy as np
from math import pi,sin,cos,radians,acos,degrees
def run(d):
 m=runpy.run_path(str(d/'第十二任双帧光学隔离量化.py'))
 read,get,guard,norm,serialize=(m[k] for k in ('read','get','guard','norm','serialize'))
 m['source'](d);origin=read(d/m['C']['rep']);doc=read(d/'第十二任双帧光学隔离量化.json')
 blob=doc['双帧'][1];guard(blob['帧']==1498 and blob['可判定样点']==14)
 sun=norm(np.array(blob['太阳方向']));angle=radians(blob['日盘直径度']*.5)
 U=norm(np.cross(sun,[0.,0.,1.]));V=np.cross(sun,U)
 def cone(nr,na):
  x,w=np.polynomial.legendre.leggauss(nr)
  mu=1-(1-x)*.5*(1-cos(angle))
  a=(np.arange(na)+.5)*2*pi/na
  v=np.cos(a[:,None])*U+np.sin(a[:,None])*V
  light=np.repeat(mu,na)[:,None]*sun+np.repeat(np.sqrt(1-mu**2),na)[:,None]*np.tile(v,(nr,1))
  wt=np.repeat(w*.5/na,na)
  guard(np.max(abs(np.linalg.norm(light,axis=1)-1))<1e-9 and abs(wt.sum()-1)<1e-9)
  guard(np.linalg.norm(wt@light-sun*(1+cos(angle))*.5)<1e-9)
  return (light,wt)
 test=(m['disk'](sun,angle),np.ones(37)/37)
 rings=[cone(3,12),cone(6,24),cone(12,48),cone(24,96)]
 def bank(v,src):
  l,w=src;h=norm(l+v)
  F=.04+.96*(1.-np.minimum(1.,h@v))**5
  def response(N,rs):
   nv=(N@v)[:,None];nl=N@l.T;nh=N@h.T
   guard(np.min(nv)>0 and np.min(nl)>0)
   denom=1.-nh*nh;vals=[]
   for rough in rs:
    a=rough**4
    dist=a/(pi*(denom+a*nh*nh)**2)
    g=nl*np.sqrt(a+(1-a)*nv*nv)+nv*np.sqrt(a+(1-a)*nl*nl)
    vals.append((.5*dist*nl/g)@(F*w))
   return np.column_stack(vals)
  return response
 def tilt(n,d,naz):
  t=norm(np.cross(n,[1.,0.,0.] if abs(n[0])<.8 else [0.,1.,0.]))
  a=np.arange(naz)[:,None]*2*pi/naz
  return cos(radians(d))*n+sin(radians(d))*(np.cos(a)*t+np.sin(a)*np.cross(n,t))
 # 第一列是最光滑的试验条件。所有粗糙度均为独立假设。
 rs=[.10,.15,.20,.25,.30,.35,.40,.50,.60,.70,.80,.90]
 angles=[1/64,1/32,1/16,1/8,.25,.5,.75,1.,1.25,1.5,1.75,2.]
 scans=[];total=0;support=[]
 for t in blob['明细']:
  if t['光照类']!='日盘畅通':continue
  i,j=t['格点'];q=get(origin,8,j*9+i)
  guard((get(q,0),get(q,1))==(i,j) and get(q,15).get('clear')==37 and list(get(q,14))==['clear']*3)
  v=-norm(np.array(get(q,3)));n=norm(np.array(get(q,10,10)))
  if n@v<0:n=-n
  guard(abs(n@sun-t['余弦'])<1e-5 and min(t['不翻转保护角及反射保护角'])>2)
  dcenter=(n@sun)*.5*(1+cos(angle))
  values=[bank(v,s)(n[None,:],rs)[0] for s in [test]+rings]
  ref=values[-1];guard(min(ref)>0)
  rel=[float(np.max(abs(z/ref-1))) for z in values[:-1]]
  guard(rel[-1]<1e-6)
  for a0,b0 in zip(t['受光试验'],[0,2,5,7,9,11]):
   guard(abs(values[0][b0]-a0['单位日盘反射响应'])<1e-9)
  # 检查环带积分收敛，并同时记录两级方位密度的差异。
  slow=bank(v,rings[2]);fast=bank(v,rings[1]);pa=[]
  for z in angles:
   N=tilt(n,z,720);x=fast(N,rs);y=slow(N[::6],rs)
   diff=float(np.max(abs(x[::6]/y-1)));guard(diff<1e-5)
   err=abs(x/ref-1);maxerr=np.max(err,axis=0)
   azdiff=float(np.max(maxerr-np.max(err[::2],axis=0)))
   de=float(np.max(abs(N@sun/(n@sun)-1)))
   total+=len(N)*len(rs)
   pa.append(dict(试验倾角=z,漫反射相对偏移=de,镜面相对偏移=maxerr.tolist(),
     镜面绝对偏移=np.max(abs(x-ref),axis=0).tolist(),积分加密差=diff,方位加密差=azdiff))
  def budget(cols,pct):
   selected=0
   for row in pa:
    if max(row['漫反射相对偏移'],max(row['镜面相对偏移'][k] for k in cols))>pct:break
    selected=row['试验倾角']
   return selected
  b=[]
  for eps in (.01,.02,.05,.10):
   b.append(dict(相对偏移试验值=eps,全粗糙度最大通过测试角=budget(range(len(rs)),eps),
     粗糙度不低于三成的最大通过测试角=budget(range(4,len(rs)),eps)))
  ratios=np.array([max(r['镜面相对偏移']) for r in pa])
  guard(np.all(np.isfinite(ratios)))
  support.append(dict(格点=[i,j],计算组序=t['同材质序位'],日盘余弦均值=dcenter,原三十七点最大相对偏差=rel[0],
   三层积分相对偏差=rel[1:],原法线反射参考=ref.tolist(),灵敏度测量=pa,限幅试验=b))
 guard(len(support)==3)
 # 排除遮挡、背向、动态输入或不带法线链的表面，禁止将试验参数写回。
 lt=[min(t['限幅试验'][k]['全粗糙度最大通过测试角'] for t in support) for k in range(4)]
 gt=[min(t['限幅试验'][k]['粗糙度不低于三成的最大通过测试角'] for t in support) for k in range(4)]
 return dict(用途='有限日盘隔离收敛及法线灵敏度。仅作角度试验，未向任何材质写入。',
  限制='采用均匀亮度日盘和各向同性介质微表面近似。可见性固定为实测通过状态，光照响应是相对量。测试角只覆盖离散假设，不能当作当前材质粗糙度或强度，零表示最小试验角也未通过。',
  有效格点=len(support),不适用格点=14-len(support),测试粗糙度=rs,光照扰动组合数=total,基准日盘方向数=2304,
  试验相对限值=[.01,.02,.05,.10],跨点最小通过角=lt,中高粗糙度跨点最小通过角=gt,逐点结果=support)
if __name__=='__main__':
 import json
 out=run(D);dest=D/'第十二任日盘法线灵敏度.json'
 if dest.is_file():
  if json.loads(dest.read_text('utf-8'))!=out:raise ValueError('复验差异')
 else:
  with dest.open('x',encoding='utf-8') as f:json.dump(out,f,ensure_ascii=False,indent=2,allow_nan=False)
