C={'plan': '静帧清单.json', 'index': '审片\\验收索引.json', 'tower': '审片\\塔身临时核对.json', 'plancheck': 'dd7f67e0b9bf266be727d4b4bb1d211623648fabd902bd691d7809ee085b9470', 'towercheck': '0e415519c976270c4941c5704d7fcb71a3db3574399db854c0501301b30c5802', 'towerimage': 'bb49a5110f10fbfd0727aa0b5dcf3ee394b91b3e451a4847f92d710f43f284d7'}
"""锁定三十八个原计划位置。只核对既有图、旧回执、原队列状态和复验表。"""
from pathlib import Path
import json,hashlib,sys
from collections import Counter
def read(f):return json.loads(f.read_text('utf-8-sig'))
def get(a,*idx):
 for k in idx:a=list(a.values())[k] if isinstance(a,dict) else a[k]
 return a
def check(a):
 if not a:raise ValueError('证据不符')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def inspect(d):
 mc=d.parent;plan=mc/C['plan'];index=mc/C['index'];tower=mc/C['tower']
 check(sha(plan)==C['plancheck'] and sha(tower)==C['towercheck'])
 rows=get(read(plan),4);registry=get(read(index),0);common={};conflicts=[]
 check(len(rows)==38 and len(set((get(r,0),get(r,2)) for r in rows))==38)
 images={};scopes={};counts=Counter();unseen=[]
 for f in mc.rglob('*'):
  if f.suffix.lower() not in ('.jpg','.jpeg','.webp','.png','.exr','.tif','.tiff','.bmp'):continue
  if not 0<f.stat().st_size<1_000_000:
   unseen.append(f);continue
  h=sha(f);images.setdefault(h,[]).append(f);counts[h]+=1
 def claim(h,i):
  check(h in images)
  if h in scopes and scopes[h]!=i:conflicts.append(i)
  scopes[h]=i
 for t in registry:
  r=get(t,0);q=index.parent/get(t,2)
  check(r not in common and q.resolve().parent==index.parent.resolve() and 0<q.stat().st_size<1_000_000)
  check(get(t,4)==get(rows[r],2) and get(t,5)==get(rows[r],3))
  h=sha(q);claim(h,r);common[r]=h
 towerstate=read(tower);check(not any(get(towerstate,k) for k in (7,8,9)))
 claim(C['towerimage'],4)
 jobs={};receipts={};proofs={}
 for f in mc.glob('*.json'):
  if '任务' not in f.name:continue
  o=read(f)
  if not isinstance(o,dict):continue
  for v in o.values():
   if isinstance(v,dict) and v in rows:jobs.setdefault(rows.index(v),[]).append(o)
 for f in mc.glob('*/*/*.json'):
  try:o=read(f)
  except ValueError:continue
  if not isinstance(o,dict) or len(o) not in (13,15,6):continue
  k={13:0,15:5,6:2}[len(o)]
  if get(o,k) not in rows:continue
  r=rows.index(get(o,k))
  def descend(t):
   if isinstance(t,(dict,list)):
    for q in (t.values() if isinstance(t,dict) else t):yield from descend(q)
   elif isinstance(t,str):yield t
  checks=[v for v in descend(o) if v in images]
  for h in checks:claim(h,r)
  receipts.setdefault(r,[]).append(o)
 for f in d.glob('第十一任*复验*.json'):
  if not any(q in f.name for q in ('实物','独立')):continue
  o=read(f)
  if '实物' in f.name:
   i=get(o,0)-1;check(get(o,1)==get(rows[i],3) and i in common and get(o,4)==common[i])
   check(any(len(a)==13 and get(a,7)==get(o,4) for a in receipts.get(i,[])))
   claim(get(o,4),i)
  else:
   i=next(k for k in (35,36,37) if get(rows[k],2)==get(o,0))
   check(get(o,1)==get(rows[i],3))
   check(any(len(a)==15 and get(a,0) is True and all(get(o,j) in a.values() for j in (2,3)) for a in receipts.get(i,[])))
   for j in (2,3):claim(get(o,j),i)
  check(i not in proofs);proofs[i]=o
 # 有图但不全、有任务或单次标记的计划位全部拦截。空位只允许继续核实。
 grid=[]
 for i,r in enumerate(rows):
  old=jobs.get(i,[]);ex=[get(t,len(t)-1) for t in old if type(get(t,len(t)-1)) is int]
  tracks=[k for k,v in scopes.items() if v==i]
  fs=sum(counts[k] for k in tracks)
  once=i in (35,37) and any(d.glob('第十一任*独立*'+str(get(r,2))+'*单次*'))
  if i==4:label='原图在场，回执缺口，禁止重渲'
  elif i in proofs:
   check(0 in ex);label='实物复验完成，禁止重渲'
  elif fs:label='实物在场，待核凭据，禁止重渲'
  elif old or once:label='提交已登记，禁止重提'
  else:label='抽样缺口，尚无准入'
  grid.append(dict(计划位=i+1,局部帧=get(r,2),源时间=get(r,3),登记数=len(old),有原索引=i in common,实物副本数=fs,状态=label))
 check(not conflicts and 4 not in proofs and 36 in proofs and all(i in proofs for i in [7,28,33]))
 return dict(计划位数=len(grid),原索引数=len(common),已复验数=len(proofs),未归属实物数=len(set(images)-set(scopes)),未读超限或空图数=len(unseen),
  状态统计=dict(Counter(t['状态'] for t in grid)),分段数=len(set(get(r,0) for r in rows)),原图文件数=sum(counts.values()),
  去重实物数=len(images),准入='本表不授权渲染。存在未归属实物时先复核其来源。塔身和任何已有图禁止重渲。',明细=grid)
if __name__=='__main__':
 d=Path(__file__).resolve().parent;o=inspect(d)
 dest=d/('第十二任抽样归属复核'+str(o['已复验数'])+'项'+str(o['原图文件数'])+'图'+str(sum(t['登记数'] for t in o['明细']))+'登记.json')
 if dest.exists():check(read(dest)==o)
 else:
  with dest.open('x',encoding='utf-8') as f:json.dump(o,f,ensure_ascii=False,indent=2,allow_nan=False)
