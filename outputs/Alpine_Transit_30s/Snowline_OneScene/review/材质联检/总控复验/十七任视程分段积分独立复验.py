# 本地独立复验。仅在受限双核低优先环境下读取既有数值，不运行场景。
import os,ctypes,sys,json,math,re
from pathlib import Path
def bound_cpu():
 if os.name!='nt':raise RuntimeError()
 k=ctypes.windll.kernel32
 p=ctypes.c_void_p(-1); pm=ctypes.c_size_t();sm=ctypes.c_size_t()
 if not k.GetProcessAffinityMask(p,ctypes.byref(pm),ctypes.byref(sm)) or bin(pm.value).count('1')!=2:raise RuntimeError()
 if not k.SetPriorityClass(p,0x4000):raise RuntimeError()
 for s in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[s]='1'
bound_cpu()
import numpy as np
def arr(s):return np.asarray(s,dtype=np.float64)
def val(v,i):return list(v.values())[i]
def js(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def write_new(path,result):
 def verify(v):
  if type(v)==dict:
   for k,x in v.items():
    assert re.fullmatch('[一-鿿]+',k);verify(x)
  elif type(v) in (tuple,list):
   for x in v:verify(x)
  elif type(v)==str:assert re.fullmatch('[一-鿿，。]+',v)
  else:assert type(v) in (float,int,bool)
 verify(result)
 b=json.dumps(result,ensure_ascii=False,allow_nan=False,indent=1).encode('utf8')
 if path.exists():
  assert js(path)==json.loads(b);return
 with path.open('xb') as fp:fp.write(b)
 assert js(path)==json.loads(b)

# 绑定只读输入
home=Path(__file__).resolve().parent
root=home.parents[2]
sky_table=root/'review/材质联检/总控复验/第十一任天空散射隔离表.json'
sky_env=root/'review/材质联检/总控复验/第九任受光核算.json'
sensitivity=root/'review/材质联检/总控复验/第十六任极低仰角敏感度.json'
from pathlib import Path
import numpy as np
from scipy.special import roots_legendre,erf
import math
from functools import lru_cache

@lru_cache(maxsize=16)
def quad(n):
 x,w=roots_legendre(n);return (x+1)*.5,w*.5

def sky(mu,phi,outer,inner,ray=True):
 mu=np.array(mu,dtype=float).reshape(-1);phi=np.array(phi,dtype=float).reshape(-1)
 R=6371.;H=100.;g=.7
 wavelengths=np.array([.65,.55,.45])
 kr=air*.008735*wavelengths**-4.08
 km=dust*.06*(.55/wavelengths)**1.3
 ka=ozone*np.array([.015,.03,.002]); extinction=np.stack((kr,km,ka))
 def density(h):
  norm=7*math.sqrt(math.pi/2)*(erf(75/(7*math.sqrt(2)))+erf(25/(7*math.sqrt(2))))
  return np.stack((np.exp(-h/8)/(8*(1-math.exp(-H/8))),np.exp(-h/1.2)/(1.2*(1-math.exp(-H/1.2))),np.exp(-.5*((h-25)/7)**2)/norm),axis=-1)
 def dist(z,c,end):
  q=(end-z)*(2*R+z+end)
  p=(R+z)*c
  return q/(np.sqrt(p*p+q)+p)
 def high(z,c,t):
  p=R+z; t2=t*(2*p*c+t)
  return z+t2/(np.sqrt(p*p+t2)+p)
 yi,wi=quad(inner)
 def col(z,c,d):
  d=np.asarray(d)
  h=high(np.asarray(z)[...,None],np.asarray(c)[...,None],d[...,None]*yi)
  return np.einsum('...jk,j->...k',density(h),wi)*d[...,None]
 if isinstance(outer,tuple):
  xi,wi2=quad(outer[1])
  bounds=[0.,1e-5,1e-4,1e-3,.01,.1,1.]
  y=np.concatenate([a+xi*(b-a) for a,b in zip(bounds,bounds[1:])])
  w=np.concatenate([wi2*(b-a) for a,b in zip(bounds,bounds[1:])])
 else:y,w=quad(outer)
 phase_cos=sun*mu+np.sqrt((1-sun*sun)*(1-mu**2))*np.cos(phi)
 pr=3*(1+phase_cos**2)/(16*np.pi);pm=2*(1-g*g)/((2+g*g)*(1+g*g-2*g*phase_cos)**1.5)
 out=[]
 for cc,cp,ray_p,aer_p in zip(mu,phase_cos,pr,pm):
  if ray:
   stop=dist(0,cc,H);t=y*stop;h=high(0,cc,t);dw=w*stop
  else:
   h=H*y*y;t=dist(0,cc,h);dw=w*2*H*y*(R+h)/(R*cc+t)
  cs=(R*sun+t*cp)/(R+h)
  ok=(cs>=0)|((R+h)*np.sqrt(np.maximum(0,1-cs**2))>R)
  cs=np.where(ok,cs,1.)
  depth=col(0,cc,t)+col(h,cs,dist(h,cs,H))
  D=density(h);source=D[:,0,None]*kr+.92*aer_p*D[:,1,None]*km
  out.append(ray_p*np.sum((ok*dw)[:,None]*np.exp(-depth@extinction)*source,axis=0))
 return np.stack(out)

def grid(x,y):return tuple(a.ravel() for a in np.meshgrid(x,y,indexing='ij'))
def skygrid(x,y,n,k,ray=True):
 return sky(*grid(x,y),n,k,ray).reshape(len(x),len(y),3)
def weights(x,v,n):
 ix=np.searchsorted(x,v,side='right')-1;ix=np.clip(ix,0,len(x)-2)
 il=np.clip(ix+1-n//2,0,len(x)-n)[:,None]+np.arange(n)
 z=x[il]; w=np.ones_like(z)
 for j in range(n):
  for k in range(n):
   if j!=k:w[:,j]*=(v-z[:,k])/(z[:,j]-z[:,k])
 return ix,il,w
def interp(xx,yy,L,u,v,n=6,clip=True):
 i,p,a=weights(xx,u,n);j,q,b=weights(yy,v,n)
 y=np.einsum('ij,ik,ijkc->ic',a,b,L[p[:,:,None],q[:,None,:]])
 if clip:
  corner=L[i[:,None]+[0,1,0,1],j[:,None]+[0,0,1,1]]
  y=np.clip(y,corner.min(1),corner.max(1))
 return y
def quality(a,r):
 return np.linalg.norm(a-r,axis=-1)/np.maximum(1e-12,np.linalg.norm(r,axis=-1))
def setup(data,env):
 global air,dust,ozone,sun,X,Y,B
 X,Y,B=[np.asarray(val(data,i)) for i in (1,2,3)]
 solar=arr(val(env,2));sun=solar[2]/np.linalg.norm(solar)
 rows=[q[0] for d in env.values() if type(d)==dict for k,q in d.items() if '可追溯' in k]
 assert len(rows)==1
 air,dust,ozone=[float(val(rows[0],i)) for i in (6,8,9)]
 assert B.shape==(97,65,3) and np.all(np.diff(X)>0) and np.all(np.diff(Y)>0)
 assert abs(np.rad2deg(np.arcsin(sun))-10)<1e-4 and np.allclose([air,dust,ozone],[1.32,1.68,1.44])
def extreme():return grid(np.geomspace(1e-7,.00062,25),(np.arange(13)+.319)*np.pi/13)

def height_refine(mu,phi,order=72,inner=64):
 # Branch for independently split height integral. Four panels on the transformed height axis.
 return sky(mu,phi,('panels',order),inner,False)
def stats(v):
 return [float(x) for x in np.quantile(v,[.5,.95,1])]
def dense_table(n=96,k=48,ray=True):
 x=np.r_[0.,X[1]*np.geomspace(.002,1.,17)[:-1],np.linspace(X[1],X[4],12,endpoint=False)]
 return np.r_[x,X[4:]],np.concatenate((skygrid(x,Y,n,k,ray),B[4:]))
def patched(x,y,tab,mu,phi,order=6):
 a=interp(x,y,tab,mu,phi,order)
 mask=mu>.82
 if mask.any():
  def warp(t):return 1-np.sqrt(np.maximum(0,1-t))
  b=interp(warp(x),y,tab,warp(mu[mask]),phi[mask],order)
  frac=np.clip((mu[mask]-.82)/.1,0,1)[:,None]
  a[mask]+=frac**2*(3-2*frac)*(b-a[mask])
 return a

def trial_table():
 # Retain the table size and azimuthal axis. Reintegrate physically, no change to disk assets.
 s=np.linspace(0.,1.,len(X))
 return skygrid(s*s/(s*s+(1-s)**2),Y,96,48,True)
def trial(T,u,v,order=8):
 # Mirror the periodic even azimuthal function at both axes. Interpolate in a regular coordinate near zenith.
 ext=order//2
 y=np.r_[-Y[1:ext+1][::-1],Y,2*np.pi-Y[-ext-1:-1][::-1]]
 tab=np.concatenate((T[:,1:ext+1][:,::-1],T,T[:,-ext-1:-1][:,::-1]),axis=1)
 def gather(xx,t):
  i,p,a=weights(xx,t,order);j,q,b=weights(y,v,order)
  patch=tab[p[:,:,None],q[:,None,:]]
  s=np.einsum('ij,ik,ijkc->ic',a,b,patch)
  # Leave an explicit bounded allowance at extrema and enforce nonnegative radiance.
  lo=patch.min((1,2));hi=patch.max((1,2))
  margin=np.maximum(np.abs(np.diff(patch,axis=1,n=2)).max((1,2)),np.abs(np.diff(patch,axis=2,n=2)).max((1,2)))*.25
  return np.clip(s,np.maximum(0.,lo-margin),hi+margin)
 r=np.linspace(0.,1.,len(X));xx=r*r/(r*r+(1-r)**2)
 s=gather(xx,u);warp=lambda z:1-np.sqrt(np.maximum(0,1-z))
 e=gather(warp(xx),warp(u))
 t=np.clip((u-.72)/.13,0.,1.)[:,None]
 return s+(e-s)*(t*t*(3-2*t))
def comparison_sets():
 yield '极低仰角',extreme()
 for title,(n,k,x,y) in zip(['半格独立检查','偏置一','偏置二','偏置三','留出一','留出二','留出三','留出四'],[(11,14,.5,.5),(17,19,.37,.61),(17,21,.05,.08),(19,23,.73,.47),(23,27,.092,.53),(16,31,.957,.36),(18,22,.647,.273),(29,26,.013,.724)]):
  yield title,grid(((np.arange(n)+x)/n)**2,(np.arange(k)+y)*np.pi/k)
 yield '低角边界',grid(np.geomspace(1e-9,.0005,32),np.linspace(.13,3.13,17))
 yield '天顶边界',grid(1-np.geomspace(1e-9,.09,21),np.linspace(.017,3.137,25))

def audit():
 setup(js(sky_table),js(sky_env))
 T=trial_table()
 assert np.isfinite(T).all() and (T>=0).all()
 s=np.linspace(0.,1.,len(X)); xx=s*s/(s*s+(1-s)**2)
 exact=float(np.abs(trial(T,*grid(xx,Y),10)-T.reshape(-1,3)).max())
 assert exact<1e-12
 groups=[]
 for title,(u,v) in comparison_sets():
  ref=sky(u,v,144,80)
  base=quality(interp(X,Y,B,u,v,2),ref);old=quality(interp(X,Y,B,u,v,4),ref)
  q=quality(trial(T,u,v,10),ref)
  assert np.isfinite(q).all()
  groups.append(dict(类别=title,方向数=len(u),双线性误差=stats(base),四点误差=stats(old),候选误差=stats(q),四点未优于双线性=int(sum(old>=base)),候选未优于双线性=int(sum(q>=base)),候选未优于四点=int(sum(q>=old))))
 u,v=extreme()
 ref=sky(u,v,144,80)
 cross=height_refine(u,v,48,64)
 levels=[sky(u,v,96,48),sky(u,v,192,100),cross]
 diff=[float(quality(z,ref).max()) for z in levels]
 assert max(diff)<1e-9
 models=[interp(X,Y,B,u,v,2),interp(X,Y,B,u,v,4)]
 for n,k in [(112,72),(224,160)]:
  xi,tab=dense_table(n,k,False);models.append(patched(xi,Y,tab,u,v))
 models.append(trial(T,u,v,10))
 prior=val(js(sensitivity),4)
 allres=[]
 def measure(r):
  e=[quality(q,r) for q in models]
  return dict(四点未优于双线性=int(sum(e[1]>=e[0])),原阶未优于双线性=int(sum(e[2]>=e[0])),加密未优于双线性=int(sum(e[3]>=e[0])),加密未优于四点=int(sum(e[3]>=e[1])),加密未优于原阶=int(sum(e[3]>=e[2])),候选未优于双线性=int(sum(e[4]>=e[0])),候选未优于四点=int(sum(e[4]>=e[1])),候选未优于原阶=int(sum(e[4]>=e[2])),候选未优于加密=int(sum(e[4]>=e[3])),相对误差=[stats(y) for y in e])
 for i,(n,k) in enumerate([(112,72),(160,128),(224,160),(384,256)]):
  zz=sky(u,v,n,k,False)
  row=measure(zz)
  assert list(row.values())[1:5]==list(prior[i].values())[4:8]
  assert np.allclose(arr(row['相对误差'][:4]),arr([list(val(prior[i],j).values()) for j in range(4)]),rtol=1e-6,atol=1e-10)
  allres.append(row)
 final=measure(ref)
 assert list(final.values())[:9]==list(measure(cross).values())[:9]
 rng=np.random.default_rng(170314)
 rr=np.concatenate((rng.uniform(0.,1.,1024),10**rng.uniform(-9.,-2.,512),1.-10**rng.uniform(-9.,-2.,512)))
 pp=rng.uniform(0.,np.pi,len(rr))
 rc=sky(rr,pp,144,80);test=quality(trial(T,rr,pp,10),rc)
 eb=quality(interp(X,Y,B,rr,pp,2),rc);ef=quality(interp(X,Y,B,rr,pp,4),rc)
 groups.append(dict(类别='另设随机留出',方向数=len(rr),双线性误差=stats(eb),四点误差=stats(ef),候选误差=stats(test),四点未优于双线性=int(sum(ef>=eb)),候选未优于双线性=int(sum(test>=eb)),候选未优于四点=int(sum(test>=ef))))
 mask=[quality(q,ref) for q in models]
 rows=[]
 for i in range(len(u)):
  if any(e[i]>=mask[0][i] for e in mask[1:]):
   rows.append(dict(仰角正弦=float(u[i]),方位弧度=float(v[i]),各法相对误差=[float(q[i]) for q in mask]))
 result=dict(用途='独立数值分析，未接入场景。',原抽样坐标已核实=False,验收通过=False,准许推送=False,候选='表格等大，双端加密，方位镜像，十点张量，视程积分，邻域曲率限幅。',积分校验='按视程直接求积并用六段高度求积交叉核对，另用三档视程核对，均为有限精度复算。',误差='三通道差向量长度除以参考向量长度，依次为中位数，九十五分位和最大值。',顺序='双线性，四点，原阶，加密，候选。',节点最大绝对误差=exact,极低仰角参考最大差=diff,原四档复现=allres,独立参考=final,分组=groups,极低仰角需追踪=rows)
 write_new(Path(__file__).with_suffix('.json'),result)
if __name__=='__main__':audit()

