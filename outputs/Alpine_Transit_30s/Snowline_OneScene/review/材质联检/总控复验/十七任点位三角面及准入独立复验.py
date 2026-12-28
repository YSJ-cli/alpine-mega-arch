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
points=root/'review/材质联检/总控复验/第十三任法线与遮挡隔离对照.json'
layone=root/'review/材质联检/总控复验/第十一任逆光分层受光报告.json'
laytwo=root/'review/材质联检/总控复验/第十任分层受光报告.json'
base=root/'review/夜间优化/九/basis.npz'
second=root/'review/夜间优化/九/formal.npz'
camera=root/'review/夜间优化/五/离线标定.npz'
planf=root/'review/材质联检/静帧清单.json'
indexf=root/'review/材质联检/审片/验收索引.json'
revdir=root/'review'
layers=[layone,laytwo]
receipt='回执.json'
pattern='(\\D+)(\\d+)(\\D*)'

import numpy as np
def arr(s):return np.asarray(s,dtype=np.float64)
def val(row,n):return list(row.values())[n]
def selected():
 by={val(js(f),1):js(f) for f in layers}
 for item in val(js(points),7):
  fr,uv=list(item.values())[:2]
  d=by[fr]
  rays=[r for r in val(d,8) if list(r.values())[:2]==list(uv)]
  assert len(rays)==1
  r=rays[0];hs=val(r,4)
  assert len(hs)==1
  h=hs[0];ms=[m for m in val(d,10) if len(m)>2 and val(m,2)==val(h,1)]
  assert len(ms)==1
  yield (item,r,h,ms[0])

from scipy.spatial.transform import Rotation
def nearest(p,t):
 a,b,c=t.transpose(1,0,2)
 u,v=b-a,c-a
 n=np.cross(u,v);n/=np.linalg.norm(n,axis=1)[:,None]
 h=np.sum((p-a)*n,axis=1)
 q=p-h[:,None]*n
 def side(x,y):return np.sum(np.cross(y-x,q-x)*n,axis=1)
 inside=(side(a,b)>=-1e-13)&(side(b,c)>=-1e-13)&(side(c,a)>=-1e-13)
 def edge(x,y):
  d=y-x;k=np.clip(((p-x)*d).sum(1)/(d*d).sum(1),0.,1.)
  return np.linalg.norm(p-(x+k[:,None]*d),axis=1)
 return float(np.minimum.reduce((np.where(inside,abs(h),np.inf),edge(a,b),edge(b,c),edge(c,a))).min())
def gate():
 plan=val(js(planf),4);assert len(plan)==38
 target=plan[1];key=val(target,0)
 index=val(js(indexf),0)
 assert len(index)==4 and len({val(t,2) for t in index})==4
 physical=[indexf.parent/val(t,2) for t in index]
 assert all(p.is_file() and p.stat().st_size>0 for p in physical)
 byframe=[e for e in index if val(e,4)==val(target,2) and val(e,5)==val(target,3)]
 bytoken=[p for p in physical if key in p.stem]
 receipts=[js(p) for p in revdir.rglob(receipt)]
 others=[p for p in indexf.parent.rglob('*'+physical[0].suffix) if p.is_file() and re.fullmatch(pattern,p.stem)]
 def hit(p):
  m=re.fullmatch(pattern,p.stem)
  return m is not None and m.group(2)==key[1:]
 reg=[p for p in physical if hit(p)]
 original=[f for f in others if hit(f)]
 matches=[v for v in receipts if type(val(v,0))==dict and val(val(v,0),0)==key]
 return dict(索引有效原件=len(physical),同源同局部匹配=len(byframe),计划位完整键命中=len(bytoken),计划位分组命中=len(reg),同类规则实物数=len(others),同类同号待核=len(original),回执数=len(receipts),同键待核=len(matches),原准入可确认=False)
def audit_geo():
 samples=list(selected());assert len(samples)==17
 src={val(js(f),1):js(f) for f in layers}
 with np.load(camera,allow_pickle=False) as z:
  cams=z[z.files[0]];mat=z[z.files[6]]
 assert cams.shape==(2082,11) and mat.shape==(450,4,4)
 orient=Rotation.from_quat(np.roll(cams[:,3:7],-1,axis=1))
 globalposes={};checks=[]
 for ix,path in enumerate((base,second)):
  with np.load(path,allow_pickle=False) as z:
   if ix==0:
    tri=z[z.files[1]];ns=z[z.files[2]];areas=z[z.files[3]]
    assert tri.shape==(1447,3,3)
    cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    size=np.linalg.norm(cross,axis=1)
    normal=cross/size[:,None];normal[normal[:,2]<0]*=-1
    assert np.allclose(size/2,areas,atol=1e-12,rtol=1e-9) and np.allclose(ns,normal,rtol=1e-9,atol=1e-12)
   xyz,q,eye,view,_=[z[k] for k in z.files[-5:]]
  rot=Rotation.from_quat(np.roll(q,-1,axis=1));loc=rot.apply(eye)+xyz
  camera_rot=rot*Rotation.from_quat(np.roll(view,-1,axis=1))
  if ix==0:
   assert np.max(abs(mat[:,:3,-1]-loc))<1e-6 and np.max(abs(mat[:,:3,:3]-camera_rot.as_matrix()))<1e-6
  exact=0;ambiguous=0;framehits=0
  for i,l in enumerate(loc):
   d=np.linalg.norm(cams[:,:3]-l,axis=1)
   candidates=np.where(d<1e-6)[0]
   aligned=[j for j in candidates if (orient[j].inv()*camera_rot[i]).magnitude()<1e-6]
   exact+=bool(aligned);ambiguous+=int(len(aligned)>1)
   for k in src:
    if k-1 in aligned:
     framehits+=1;globalposes.setdefault(k,[]).append((rot[i],xyz[i]))
  checks.append(dict(轨迹数=len(loc),全姿态命中=int(exact),多解=int(ambiguous),抽样帧命中=framehits))
 detail=[]
 for it,r,h,m in samples:
  fr=val(it,0);p=arr(val(h,9));geo=arr(val(h,10));orig=arr(val(r,2));direction=arr(val(r,3))
  assert np.linalg.norm(arr(val(src[fr],3))-cams[fr-1,:3])<1e-5
  assert abs(np.linalg.norm(geo)-1)<1e-5
  assert len(val(m,11))==1 and val(m,11)[0]==val(it,6)
  assert len(val(m,6))==0 and len(val(m,7))==0
  rough=val(m,11)[0]
  info=dict(相机世界坐标复核=True,射线残差=float(np.linalg.norm(orig+val(h,8)*direction-p)),几何法线存在=True,凹凸节点数量=int(val(m,5)),粗糙度常量可读=rough is not None,着色法线逐点实测=False,粗糙度逐点实测=False,局部姿态匹配=fr in globalposes)
  if fr in globalposes:
   pts=arr([r0.inv().apply(p-x0) for r0,x0 in globalposes[fr]])
   assert np.linalg.norm(pts-pts[0],axis=1).max()<1e-5
   info['局部最近三角面距离']=nearest(pts[0],tri)
  detail.append(info)
 res=dict(计划位二=gate(),坐标依据='相机轨迹及世界射线相互核对。局部旋转平移复合相机位姿。仅接受同帧位置和姿态一致。三角面包为局部筛选子集。',坐标包=checks,三角面数量=len(tri),面法线面积复核=True,物体种类=len({val(h,0) for _,_,h,_ in samples}),材质种类=len({val(h,1) for _,_,h,_ in samples}),同帧局部点=sum(x['局部姿态匹配'] for x in detail),没有同帧局部姿态=sum(not x['局部姿态匹配'] for x in detail),粗糙度常量点=sum(x['粗糙度常量可读'] for x in detail),逐点核查=detail,实际材质通过=False,允许推送=False,允许启动=False)
 write_new(Path(__file__).with_suffix('.json'),res)
if __name__=='__main__':audit_geo()

