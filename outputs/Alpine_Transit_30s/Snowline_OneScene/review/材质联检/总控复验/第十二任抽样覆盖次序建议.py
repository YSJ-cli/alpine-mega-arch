"""按现有镜头坐标度量抽样覆盖度，只生成复核顺序建议。保留每个原计划位置。"""
from pathlib import Path
import math,runpy,json,itertools
def read(f):return json.loads(f.read_text('utf-8-sig'))
def at(o,i):return list(o.values())[i] if isinstance(o,dict) else o[i]
def check(c):
 if not c:raise ValueError('核查前提改变')
def run(d):
 verify=runpy.run_path(str(d/'第十二任六项独立核对表.py'))['run']
 proof=verify(d)
 check(read(d/'第十二任六项独立核对表.json')==proof)
 registry=runpy.run_path(str(d/'第十二任抽样归属复核.py'))['C']
 rows=at(read(d.parent/registry['plan']),4)
 rr=proof['明细'];active={r['计划位'] for r in proof['核验六项']}
 reserved={a['计划位'] for a in rr if a['实际副本数']>0}
 check(active=={8,29,34,36,37,38} and reserved==active|{5})
 stages=[];groups=[]
 # 段间的世界坐标尺度并不等价。只在段内计算归一化的最坏覆盖距离。
 for s in range(1,15):
  ids=[a['计划位'] for a in rr if a['段序']==s]
  free=sorted(set(ids)-reserved);seen=sorted(set(ids)&active)
  points={i:at(rows[i-1],5) for i in ids}
  T={i:at(rows[i-1],2) for i in ids}
  check(len({tuple(at(rows[i-1],6)) for i in ids})==1)
  extent=max(math.dist(x,y) for x in points.values() for y in points.values())
  span=max(T.values())-min(T.values())
  check(extent>0 and span>0)
  def distance(i,j):
   return max(math.dist(points[i],points[j])/extent,abs(T[i]-T[j])/span)
  def gap(seq):
   if not seq:return 1.
   return max(min(distance(i,j) for j in seq) for i in ids)
  def cost(seq):
   radii=tuple(gap(seen+list(seq[:i])) for i in range(1,len(seq)+1))
   # 最小化各阶段最坏盲区。同成本时优先段内时间较靠中的点。
   return radii,tuple(abs(T[i]-(min(T.values())+max(T.values()))/2) for i in seq),seq
  options=list(itertools.permutations(free));best=min(options,key=cost)
  curve=cost(best)[0]
  check(all(x+1e-12>=y for x,y in zip((gap(seen),)+curve,curve)))
  check(all(cost(best)<=cost(other) for other in options))
  for rank,i in enumerate(best):
   stages.append(dict(段序=s,原计划位=i,本段已有复验数=len(seen),建议顺次=rank+1,是否首次覆盖=not seen and rank==0,
      假设通过后的段内最大盲区=curve[rank],需子帧=rr[i-1]['子帧']!=0,原时间=rr[i-1]['源时间'],同号风险=rr[i-1]['同局部号计划数']>1))
  groups.append(dict(段序=s,已复验=seen,保留图缺回执=sorted(set(ids)&(reserved-active)),待复核顺序=list(best),
    最坏距离变化=[gap(seen),*curve],对比排列数=len(options),坐标直径=extent))
 check(len(stages)==31 and {q['原计划位'] for q in stages}==set(range(1,39))-reserved)
 stages.sort(key=lambda q:(not q['是否首次覆盖'],q['建议顺次']+q['本段已有复验数'],q['需子帧'],q['段序']))
 first=[q['原计划位'] for q in stages if q['是否首次覆盖']]
 check(len(first)==10 and len(set(first))==10)
 return dict(依据='每段分别比较全部可用抽样次序。按归一化坐标距离和局部时间差两者较大值，依次缩小最大未覆盖距离。段内测试目标不变，同分按时间居中优先。',限制='仅供复核排序，不启动渲染，不推断材质通过，不代替原准入。覆盖段数与十项组合验收含义不同。塔身缺回执不作通过锚点，已有图一律排除。',
     未有复验点的段数=len(first),优先复核计划位=first,后续待核数=len(stages)-len(first),段内方案=groups,三十一项清单=stages)
if __name__=='__main__':
 d=Path(__file__).resolve().parent;o=run(d);f=d/'第十二任抽样覆盖次序建议.json'
 if not f.exists():
  with f.open('x',encoding='utf-8') as fh:json.dump(o,fh,ensure_ascii=False,indent=2,allow_nan=False)
 else:check(read(f)==o)
