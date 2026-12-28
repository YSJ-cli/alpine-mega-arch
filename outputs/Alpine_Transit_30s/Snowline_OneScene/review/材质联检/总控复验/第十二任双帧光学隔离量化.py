"""按原实物分析逆光、局部日盘、天空可见性和法线保护范围。只写独立量化表。"""
import io,json,hashlib,os,sys,math
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='2'
import numpy as np
from PIL import Image
from math import pi,acos,asin,degrees,radians,cos,sin,sqrt
D=Path(__file__).resolve().parent
def get(t,*xs):
 for x in xs:t=list(t.values())[x] if type(t) is dict else t[x]
 return t
def read(x):return json.loads(x.read_text('utf-8-sig'))
def guard(c):
 if not c:raise ValueError('数据不一致')
def norm(x):return x/np.linalg.norm(x,axis=-1,keepdims=True)
def degrees_acos(x):return degrees(acos(float(np.clip(x,-1,1))))
def w(a):return np.array(a,dtype=float)
Y=w([.2126,.7152,.0722])
def dist(a):
 if len(a)==0:return []
 return np.percentile(a,[0,25,50,75,100]).tolist()
def source(folder):
 rec=read(folder/C['stamp'])
 guard(get(rec,0)==0 and get(rec,1) is True)
 guard('已复验' in str(read(folder/C['gate'])))
 for key,digest in C['checks'].items():
  guard(hashlib.sha256((folder/C[key]).read_bytes()).hexdigest()==digest)
def picture(folder,fid):
 idx=folder.parent/C['index']
 rk=[x for x in get(read(idx),0) if get(x,0)==fid]
 guard(len(rk)==1)
 path=(idx.parent/get(rk[0],2)).resolve()
 guard(path.parent==idx.parent.resolve() and 0<path.stat().st_size<1_000_000)
 data=path.read_bytes()
 ev=read(folder/C['ev'+str(fid)])
 guard(0<len(data)<1_000_000 and hashlib.sha256(data).hexdigest()==get(ev,4) and get(ev,1)==get(rk[0],5))
 with Image.open(io.BytesIO(data)) as im:
  guard(im.size==(1024,576));im.load();z=np.array(im.convert('RGB'),float)/255.
 return z@Y
def patch(z,u,v):
 y=int((v+.5)*z.shape[0]/5);x=int((u+.5)*z.shape[1]/9)
 med=[];spread=[]
 for r in (2,5,10):
  a=z[y-r:y+r+1,x-r:x+r+1]
  med.append(np.median(a));spread.append(np.ptp(np.percentile(a,[10,90])))
 return dict(显示域亮度中位=med,十分至九十分位差=spread,跨窗口中位极差=np.ptp(med))
def skygrid(sun,table,order=2):
 # 旧隔离表存的是高度正弦和相对方位，按立体角积分，避免日盘重复贡献。
 z,phi,L=[w(get(table,q)) for q in (1,2,3)]
 guard(L.shape==(97,65,3) and np.min(L)>=0 and np.isfinite(L).all())
 guard(z[0]==phi[0]==0 and abs(z[-1]-1)<1e-6 and abs(phi[-1]-pi)<1e-5)
 guard(np.all(np.diff(z)>0) and np.all(np.diff(phi)>0))
 guard(abs(degrees(asin(sun[2]))-get(table,4))<.001)
 # 在非均匀表格内做双线性重建，再按两轴高斯积分。每个象限的极限点不会重复计权。
 def gauss(q):
  x,wg=np.polynomial.legendre.leggauss(order)
  h=np.diff(q)
  z=(q[:-1,None]+h[:,None]*(x[None,:]+1)*.5).ravel()
  weights=(h[:,None]*wg[None,:]*.5).ravel()
  return z,weights,np.repeat(np.arange(len(h)),order),np.tile(.5*(x+1),len(h))
 a=np.arctan2(sun[1],sun[0])
 zz,wz,j,bz=gauss(z);pp,wp,i,bp=gauss(phi)
 Lz=(1-bz)[:,None,None]*L[j,:,:]+bz[:,None,None]*L[j+1,:,:]
 Bp=(1-bp)[None,:,None]*Lz[:,i,:]+bp[None,:,None]*Lz[:,i+1,:]
 Z,P=np.meshgrid(zz,np.r_[pp,-pp]+a,indexing='ij');r=np.sqrt(1-Z*Z)
 U=np.stack([r*np.cos(P),r*np.sin(P),Z],axis=2).reshape(-1,3)
 omega=np.outer(wz,np.tile(wp,2)).ravel()
 B=np.concatenate((Bp,Bp),axis=1).reshape(-1,3)
 guard(abs(sum(omega)-2*pi)<1e-5)
 return U,omega,B
def envelope(n,sky,h,control):
 U,omega,B=sky
 projected=omega*np.maximum(0,U@n)
 total=projected.sum()
 ideal=(1+n[2])/2
 guard(abs(total/pi-ideal)<.00005)
 U2,w2,b2=control
 check=(w2*np.maximum(0,U2@n))@b2
 estimated=projected@B
 delta=float(np.max(np.abs(check-estimated)));guard(delta<.00005)
 opens=h.get('clear',0);opaque=h.get('opaque',0);ground=h.get('ground',0)
 unknown=32-opens-opaque-ground
 guard(sum(h.values())==32 and unknown>=0)
 # 三十二条余弦射线只保留了分类计数。按已知可达比例，对各色和亮度分别重排给出条件上下界。
 nsky=32-ground
 lo=opens/nsky if nsky else 0.;hi=(opens+unknown)/nsky if nsky else 1.
 def stats(vals):
  perm=np.argsort(vals);wgt=projected[perm];v=vals[perm]
  q=np.r_[0,np.cumsum(wgt)]
  integral=np.r_[0,np.cumsum(v*wgt)]
  amin=np.interp(q[-1]*lo,q,integral);amax=integral[-1]-np.interp(q[-1]*(1-hi),q,integral)
  guard(-1e-9<=amin<=amax+1e-9 and amax<=integral[-1]+1e-9)
  return [amin,amax,integral[-1]]
 b=[stats(v) for v in B.T];lum=stats(B@Y)
 return dict(积分加密最大分量差=delta,球面投影比=ideal,投影积分误差=abs(total/pi-ideal),畅通=opens,遮挡=opaque,地面=ground,未决=unknown,
   条件天空可达比例=[lo,hi],分量下上界及开放参考=b,亮度下上界及开放参考=lum,亮度区间宽度=lum[1]-lum[0])
def disk(sun,r):
 a=norm(np.cross(sun,w([0.,0.,1.])));b=np.cross(sun,a)
 k=np.arange(37);az=k*2.399963229728653
 m=np.sqrt((k+.5)/37)*math.tan(r)
 return norm(sun[None,:]+m[:,None]*(np.cos(az)[:,None]*a+np.sin(az)[:,None]*b))
def response(n,v,l,alpha):
 # 各向同性微表面模型，只做平行的单位日盘对照，粗糙度是试验输入。
 nv=n@v;nl=l@n;h=norm(l+v);nh=h@n;vh=h@v
 a2=alpha**4;D=a2/(pi*((a2-1)*nh**2+1)**2)
 F=.04+.96*(1-vh)**5
 den=nl*np.sqrt(a2+(1-a2)*nv*nv)+nv*np.sqrt(a2+(1-a2)*nl*nl)
 return float(np.mean(.5*D*F*np.maximum(0,nl)/np.maximum(1e-12,den)))
def test_normal(n,v,sun,r,delta):
 t=norm(np.cross(n,w([1.,0.,0.]) if abs(n[0])<.8 else w([0.,1.,0.])))
 u=np.cross(n,t)
 a=np.arange(128)*pi/64
 N=cos(radians(delta))*n+sin(radians(delta))*(np.cos(a)[:,None]*t+np.sin(a)[:,None]*u)
 refl=2*(N@v)[:,None]*N-v;orig=2*(n@v)*n-v
 change=np.degrees(np.arccos(np.clip(refl@orig,-1,1)))
 guard(max(change)<=2*delta+1e-5)
 return dict(倾角=delta,相机翻面数=int(np.sum(N@v<=0)),日盘侧别变化数=int(np.sum((N@sun)*np.sign(n@sun)<=sin(r))),
  日盘重叠数=int(np.sum(refl@sun>=cos(r))),反射偏移上界=float(max(change)))
def analyze(o,z,table):
 sun=norm(w(get(o,14)));r=radians(get(o,15)/2)
 guard(abs(get(o,15)-get(table,5))<1.e-4 and len(get(o,8))==45)
 sky=skygrid(sun,table);check=skygrid(sun,table,3);sund=disk(sun,r)
 mats={get(m,2):m for m in get(o,10) if len(m)>2}
 # 相机视框自右上顶点起，原始横向插值从右向左。使用右手性和纵向朝向双重校验。
 rr=get(o,8);guard(all((get(q,0),get(q,1))==(i%9,i//9) for i,q in enumerate(rr)))
 ray=lambda k:w(get(rr,k,3))
 guard(np.cross(ray(8)-ray(0),ray(36)-ray(0))@ray(22)<0 and ray(36)[2]<ray(0)[2])
 summary=[];material_group={};cells=set()
 for q in get(o,8):
  x,y=get(q,0),get(q,1);cells.add((x,y))
  if len(q)<=10:continue
  guard(len(q)>=21 and get(q,7)=='opaque')
  face=get(q,10); n=norm(w(get(face,10)));v=-norm(w(get(q,3)))
  if n@v<0:n=-n
  guard(abs(n@sun-get(q,12))<2e-5)
  a=degrees_acos((2*(n@v)*n-v)@sun);guard(abs(a-get(q,17))<.04)
  ds=get(q,15);h=get(q,16);oc=get(q,18)
  guard(sum(ds.values())==37 and len(get(q,14))==3)
  vis=ds.get('clear',0);blk=ds.get('opaque',0);back=ds.get('below',0)
  un=37-vis-blk-back
  guard(0<=un<=37)
  d=degrees(asin(np.clip(n@sun,-1,1)))
  upper=max(0,sin(min(pi*.5,radians(d)+r)))*(vis+un)/37
  lower=max(0,sin(radians(d)-r))*vis/37
  guard(0<=lower<=upper+1e-8)
  # 三重约束仅用于试验候选。无论如何，不把遮挡不可见当成法线问题。
  margin=[max(0,abs(d)-degrees(r)),degrees(asin(np.clip(n@v,0,1))),max(0,(a-degrees(r))/2)]
  key=get(face,1);mat=mats[key];bump=get(mat,8)
  ss=[(get(t,0),get(t,1)) for t in bump]
  linked=bool(get(mat,5))
  # 节点驱动的强度和粗糙度均保留为未求值，禁止拿默认值代替。
  tag=material_group.setdefault(key,len(material_group)+1)
  skyrow=envelope(n,sky,h,check)
  local=[t[-1] for t in get(q,20)]
  kind='日盘畅通' if vis==37 else '遮挡' if blk==37 else '背向' if back==37 else '混合或未知'
  scan=[test_normal(n,v,sun,r,c) for c in (.25,.5,1.,2.,3.,5.)]
  spec=[dict(试验粗糙度=c,单位日盘反射响应=response(n,v,sund,c)) for c in (.1,.2,.35,.5,.7,.9)] if vis==37 else []
  summary.append(dict(格点=[x,y],同材质序位=tag,余弦=n@sun,光照类=kind,太阳直射投影范围=[lower,upper],
      法线已接=linked,凹凸输入=ss,强度由节点驱动=any(t[0] is None for t in ss),粗糙度未求值=any(t is None for t in get(mat,11)),
      天空=skyrow,镜面偏角=a,反射追踪={'opaque':'命中实体','clear':'畅通','unknown':'未知'}.get(oc,'待定'),
      不翻转保护角及反射保护角=margin,局部灯畅通数=local.count('clear'),局部灯遮挡数=local.count('opaque'),
      局部灯样本数=len(local),原图格点=[8-x,y],现有图局部读数=patch(z,8-x,y),受光试验=spec,法线圆锥试验=scan))
 guard(len(cells)==45 and len(summary)>0)
 groups=[]
 for tag in material_group.values():
  pts=[q for q in summary if q['同材质序位']==tag]
  cap=min(min(q['不翻转保护角及反射保护角']) for q in pts)
  cap2=max([0]+[t for t in (.25,.5,1.,2.,3.,5.) if t<cap])
  groups.append(dict(同材质序位=tag,格点数=len(pts),几何严格保护角=cap,通过的最大测试角=cap2,
   处理='保留原法线链' if pts[0]['法线已接'] else '维持原几何，缺少新增法线的实证'))
 return dict(帧=get(o,1),太阳方向=sun.tolist(),日盘直径度=get(o,15),可判定样点=len(summary),不可判定样点=45-len(summary),
  直射分类={k:sum(q['光照类']==k for q in summary) for k in ('日盘畅通','遮挡','背向','混合或未知')},
  现有法线接入=sum(q['法线已接'] for q in summary),天空投影最大误差=max(q['天空']['投影积分误差'] for q in summary),
  反射最小偏角=min(q['镜面偏角'] for q in summary),分组保护=groups,明细=summary)
def result(root):
 source(root);table=read(root/C['sky'])
 outputs=[analyze(read(root/C[key]),picture(root,fi),table) for key,fi in [('old',7),('rep',28)]]
 guard([q['帧'] for q in outputs]==[474,1498] and [q['可判定样点'] for q in outputs]==[3,14])
 guard(np.linalg.norm(w(outputs[0]['太阳方向'])-w(outputs[1]['太阳方向']))<.00001)
 guard(outputs[-1]['直射分类']==dict(日盘畅通=3,遮挡=1,背向=10,混合或未知=0))
 return dict(用途='独立量化，不改源场景，不生成图像，不表示视觉验收。',双帧=outputs,
  限制=['天空仅使用独立散射表。给定三十二条分类计数估计可达比例，重排范围是条件模型界限，不是场景实测辐亮度或置信区间。',
        '理想镜面和单位平行日盘用于几何敏感性，受光试验采用假设的各向同性粗糙度和介质反射率，未求值的材质输入保持未知。',
        '法线保护角依据太阳侧别、视点侧别及理想反射方向。可见性随方向变化仍需复测。角度不可直接换算成凹凸强度。',
        '像素为原检查图的显示域亮度，不能反推场景的绝对照度。镜头不同，不作同机位前后比较。'])
def serialize(v):
 return json.dumps(v,ensure_ascii=False,allow_nan=False,indent=2,default=lambda t:t.item() if isinstance(t,np.generic) else str(t))+'\n'
def main():
 o=result(D);dst=D/'第十二任双帧光学隔离量化.json';s=serialize(o)
 if dst.exists():guard(read(dst)==json.loads(s))
 else:
  with dst.open('x',encoding='utf-8') as f:f.write(s)

C={'stamp': '第十一任逆光分层受光退出.json', 'gate': '第十一任逆光诊断调度状态.json', 'old': '第十任分层受光报告.json', 'rep': '第十一任逆光分层受光报告.json', 'sky': '第十一任天空散射隔离表.json', 'ev7': '第十一任实物分区复验第8项.json', 'ev28': '第十一任实物分区复验第29项.json', 'checks': {'stamp': 'e68e71bc72bd6dab89fe562fb1901804591ba137ba5a1afc116df348d5e75084', 'old': '0696bbdf3921e970df1aec7abe16ba1d458057d9604b05acf005979322c4514c', 'rep': 'f223c3a4a65300ecf71c4d2fa4269a1b01e78f69bb4ec98d4038c71aa1a1ffb1', 'sky': '9a9fc42a6f0a724977b93436dd3dc9ae1dc9f2a231294c034a2fd254abc09e3d', 'ev7': '3019335208c89a55fad6eec7c971c6c8aa5ef1ed3ad91d2b7c8871aac3df372c', 'ev28': '262df9ca13099cbcfa7692e6eb5dc112343fc7fe72d47a1d27fb8fcc06d36c6b'}, 'index': '审片\\验收索引.json'}
if __name__=='__main__':main()
