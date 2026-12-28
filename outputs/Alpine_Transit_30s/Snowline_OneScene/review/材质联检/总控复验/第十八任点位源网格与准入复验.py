# 只读核对。只读取已固定的离线程序与本地资料，不修改原登记，不调用渲染器。
import ast,collections,copy,ctypes,hashlib,json,math,os,re,sys,types
from pathlib import Path
def require(ok):
 if not ok:raise RuntimeError()
def read(p):return p.read_text(encoding='utf-8-sig',errors='strict')
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  while c:=f.read(1048576):h.update(c)
 return h.hexdigest()
def code(p):return ast.parse(read(p))
def fdefs(f):return [n for n in code(f).body if isinstance(n,ast.FunctionDef)]
def at(d,j):return list(d.values())[j] if isinstance(d,dict) else d[j]
def setup():
 api=ctypes.WinDLL('kernel32')
 handle=ctypes.c_void_p(-1)
 require(api.SetPriorityClass(handle,0x40))
 mask=ctypes.c_size_t()
 full=ctypes.c_size_t()
 require(api.GetProcessAffinityMask(handle,ctypes.byref(mask),ctypes.byref(full)))
 a=mask.value;one=a&-a;two=(a^one)&-(a^one)
 require(one and two and api.SetProcessAffinityMask(handle,ctypes.c_size_t(one|two)))
 for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[name]='2'
def linked_inputs():
 here=Path(__file__).resolve().parent
 base=here.parents[2]
 paths=[]
 for rel,expected in [('review/材质联检/总控复验/十七任点位三角面及准入独立复验.py', '07f441b705ea137d324b931641e49119a84dcf992b327aafa711e7d498799afc'), ('review/夜间优化/九/extract.py', '6363c5e770065c028a4ddbbd443d9cc459d2e4f41fa362c65e4be107b715a347'), ('review/材质联检/总控复验/第十一任逆光分层受光只读.py', '1a8aa3b36d93eb40e6234c7a5aa8304de28c694275ce987f4eceeb14f31cf509'), ('review/材质联检/总控复验/第十一任逆光分层受光报告.json', 'f223c3a4a65300ecf71c4d2fa4269a1b01e78f69bb4ec98d4038c71aa1a1ffb1'), ('review/材质联检/总控复验/第十任分层受光报告.json', '0696bbdf3921e970df1aec7abe16ba1d458057d9604b05acf005979322c4514c'), ('review/材质联检/总控复验/第十三任法线与遮挡隔离对照.json', 'cacd939be1221d98fe16c99e20d7fb2db099605f826f36deb21f9bfc01b83fa4'), ('review/夜间优化/九/basis.npz', 'f1bde414469704fce62e1a959ac0cf16bdb7285912163b47bada6843e1cdc13d'), ('review/夜间优化/九/formal.npz', '81628fb4ea2a020a2cf59ec9e3873ab31c9a1e826865ad6f5288c0154d63c596'), ('review/夜间优化/五/离线标定.npz', 'f86f4d92ee8e468c0527c9ccb89f2243bc5180920234dd4f652b31eb6e25eace'), ('review/材质联检/静帧清单.json', 'dd7f67e0b9bf266be727d4b4bb1d211623648fabd902bd691d7809ee085b9470'), ('review/材质联检/审片/验收索引.json', 'b1d3479e938ca6755800a70a51ad65b84696b6c860f8bb4f12bb33aa409211ed'), ('Snowline_OneScene.blend', 'e44205730fa9912455079e11c8b80bec7ccad01dbb963b0da334ab8f17d965f3')]:
  p=(base/rel).resolve()
  require(p.is_relative_to(base) and digest(p)==expected)
  paths.append(p)
 return paths
def useparser():
 ns=native(pr,lambda i,n:i<31 and not (isinstance(n,ast.Expr) and i>0))
 return ns,ns[fdefs(pr)[2].name]()
def native(f,select):
 tree=code(f);ns={'__name__':'_audit_', '__file__':str(f)}
 allowed=[]
 for i,n in enumerate(tree.body):
  if select(i,n):
   allowed.append(n)
 exec(compile(ast.Module(body=allowed,type_ignores=[]),str(f),'exec'),ns)
 return ns
def getprev():
 return native(gp,lambda i,n:isinstance(n,(ast.Import,ast.ImportFrom,ast.FunctionDef)) or 9<=i<=22)
def expr(n,ns):return eval(compile(ast.Expression(n),'<audit>','eval'),ns)
def localvars(fn,scope,which):
 n=ast.FunctionDef(name='evaluate',args=fn.args,body=[fn.body[k] for k in which]+[ast.Return(value=ast.parse('locals()',mode='eval').body)],decorator_list=[])
 m=ast.fix_missing_locations(ast.Module(body=[n],type_ignores=[]))
 exec(compile(m,'<audit>','exec'),scope)
 return scope['evaluate']()
def getpoints():
 s=getprev()
 import copy
 steps=copy.deepcopy(af.body[:11])
 steps.insert(10,ast.parse('saved=[]').body[0])
 steps[-1].body.append(ast.parse('saved.append(locals().copy())').body[0])
 temp=copy.deepcopy(af);temp.body=steps
 return localvars(temp,s,range(12))['saved']
def broaden():
 import copy
 n=copy.deepcopy(fdefs(pr)[8])
 namevar=n.body[13].targets[0].id
 keep=n.body[19].targets[0].id
 x=ast.parse(f'{keep}.update((a if isinstance(v,str) else v) for a,v in {namevar}.items() if isinstance(v,str) and validated(v) or isinstance(a,str) and validated(a))').body[0]
 n.body.insert(20,x)
 pn['validated']=lambda a:hashlib.sha256(a.encode()).hexdigest()[:len(next(iter(obs0)))] in obs0
 exec(compile(ast.fix_missing_locations(ast.Module(body=[n],type_ignores=[])),'<select>','exec'),pn)
 return pn[n.name]()
def parentchain(o):
 seen=set()
 while o in obs:
  if o in seen:raise ValueError()
  seen.add(o)
  yield o
  o=at(obs[o],0)
def trs(v):
 m=np.eye(4);m[:3,:3]=fs[10](v)@np.diag(at(v,2));m[:3,3]=at(v,1)
 return m
def chainmatrix(o):
 chain=list(parentchain(o))
 m=np.eye(4)
 for a in reversed(chain):
  v=obs[a];ipm=np.asarray(at(v,6),dtype=float).reshape(4,4).T
  m=m@(ipm if at(v,0) else np.eye(4))@trs(v)
 return m
def unpack(t):
 x=t[2];a=hm[at(x,0)];o=obs[a];g=mesh[at(o,7)]
 return np.array(at(g,3)).reshape(-1,3),np.asarray(at(g,4),dtype=int),np.asarray(at(g,5),dtype=int),np.asarray(at(x,9)),np.asarray(at(x,10)),at(x,5),chainmatrix(a)
def diffbox(V,x):
 return np.max(np.maximum(V.min(axis=0)-x,x-V.max(axis=0)))
def find_expr(m):
 from collections import Counter
 allowed=(ast.Add,ast.Sub,ast.Div,ast.Mult,ast.Pow)
 out=[]
 for n in ast.walk(m):
  if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Div):
   for den in (9,5):
    if isinstance(n.right,ast.Constant) and n.right.value==den:
     out.append('半格中心' if any(isinstance(z,ast.Constant) and z.value==0.5 for z in ast.walk(n.left)) else '其他采样')
 return out
def matchrow(r):
 return [i for i,s in enumerate(planRows) if all(at(s,k)==at(r,k) for k in (0,1,2,3))]
def matchpair(r):
 return [i for i,s in enumerate(planRows) if at(s,2)==at(r,4) and at(s,3)==at(r,5)]
def surface_distance(tri,p):
 # 内部投影和三条边分别取最近点，退化面只计边。
 a,b,c=tri.transpose(1,0,2)
 ab=b-a;ac=c-a;n=np.cross(ab,ac)
 def dot(u,v):return np.sum(u*v,axis=1)
 norm=dot(n,n)
 h=dot(p-a,n)
 valid=norm>1.e-28
 denom=np.where(valid,norm,1.)
 inside=valid.copy()
 best=np.full(len(tri),np.inf)
 for u,v in ((a,b),(b,c),(c,a)):
  d=v-u
  inside&=dot(np.cross(d,p-u),n)>=-1.e-10*denom
  r=np.clip(dot(p-u,d)/np.maximum(dot(d,d),1.e-30),0.,1.)
  e=p-u-r[:,None]*d
  best=np.minimum(best,dot(e,e))
 return float(np.sqrt(np.min(np.where(inside,h*h/denom,best))))
def world_test(t):
 v,co,off,x,no,fid,m=unpack(t)
 require(off[0]==0 and off[-1]==len(co) and co.min()>=0 and co.max()<len(v) and np.isfinite(v).all())
 require(np.isfinite(m).all() and np.all(np.diff(off)>=3))
 p=v@m[:3,:3].T+m[:3,3]
 ok=0<=fid<len(off)-1
 err=None
 if ok:
  q=p[co[off[fid]:off[fid+1]]]
  tri=np.array([[q[0],q[i],q[i+1]] for i in range(1,len(q)-1)])
  err=surface_distance(tri,x)
 return ok,diffbox(p,x)<=.001,ok and err<=.001
def qualify():
 gate=getprev()
 gv=localvars(gf,gate,range(16))
 global planRows
 planRows,slot,idx,phys,matched,other,records,allphys=list(gv.values())[:8]
 require(len(planRows)==38 and slot==planRows[1] and len(idx)==len(phys)==4 and len(allphys)==5)
 require(all(p.is_file() and p.stat().st_size for p in allphys))
 require(len({digest(p) for p in allphys})==5)
 extra=set(allphys)-set(phys)
 require(len(extra)==1 and any(at(x,9) and Path(at(x,9)).name==next(iter(extra)).name for x in idx))
 pairs=[matchpair(x) for x in idx]
 require(all(len(k)==1 and 1 not in k for k in pairs))
 hits=[matchrow(at(r,0)) for r in records]
 require(len(hits)==3 and not any(1 in k for k in hits))
 live=gate[gf.name]()
 require(at(live,8)==False and not matched and not other)
 return len(phys),len(extra),len(hits)
def samples():
 loop=fdefs(orig)[22].body[12].body[0]
 require(find_expr(loop)==['半格中心','半格中心'])
 found=set()
 for d in (ja,jb):
  rows=at(d,8)
  require(len(rows)==45 and all((at(q,0),at(q,1))==(j%9,j//9) for j,q in enumerate(rows)))
  for i,(key,ray,h,m) in enumerate(pts):
   if at(key,0)!=at(d,1):continue
   a,b=at(key,1);u=rows[b*9+a]
   require(i not in found and len(at(u,4))==1 and at(u,4)[0]==at(ray,10)==h)
   require(at(h,1)==at(m,2) and len(at(m,11))==1 and len(at(h,9))==len(at(h,10))==3)
   require(abs(np.linalg.norm(at(h,10))-1)<1e-4)
   found.add(i)
 require(len(found)==17)
 # 读取原节点取值器，区分默认输入与着色求值。
 fn=fdefs(orig)[15]
 require('is_linked' in ast.unparse(fn) and 'default_value' in ast.unparse(fn))
 require(fn.name in ast.unparse(fdefs(orig)[17].body[6]))
 return len(found),sum(bool(at(t[3],5)) for t in pts),sum(at(t[3],11)[0] is not None for t in pts)
def run():
 global gp,pr,orig,af,gf,pn,fs,obs0,obs,hm,mesh,pts,ja,jb,np
 setup()
 import numpy as np
 gp,pr,orig,pja,pjb,*rest=linked_inputs()
 af,gf=fdefs(gp)[-1],fdefs(gp)[-2]
 ja,jb=json.loads(read(pja)),json.loads(read(pjb))
 box=qualify()
 pts=[list(r.values())[35:39] for r in getpoints()]
 pt=samples()
 obs0={at(t[2],0) for t in pts}
 mat={at(t[2],1) for t in pts}
 require(len(obs0)==15 and len(mat)==13)
 pn,b=useparser()
 require(b.resolve()==rest[-1].resolve())
 fs=[pn[n.name] for n in fdefs(pr)]
 _,obs=broaden()
 hm={hashlib.sha256(a.encode()).hexdigest()[:len(next(iter(obs0)))]:a for a in obs}
 require(obs0<=set(hm))
 chosen={hm[k]:obs[hm[k]] for k in obs0}
 require(len(chosen)==len({at(o,7) for o in chosen.values()})==15)
 mesh=fs[9](chosen)
 require(len(mesh)==15)
 values=[world_test(t) for t in pts]
 return box,pt,tuple(sum(bool(r[i]) for r in values) for i in range(3))
EXPECTED=((4,1,3),(17,14,3),(11,1,1))
if __name__=='__main__':
 import contextlib
 try:
  with open(os.devnull,'w',encoding='utf8') as sink,contextlib.redirect_stdout(sink),contextlib.redirect_stderr(sink):
   result=run()
   require(result==EXPECTED)
  print('离线复验一致，原准入和逐点着色实测仍未通过。')
 except BaseException:
  print('复验输入或条件变动，须重新核对。')
  sys.exit(1)
