"""跟踪三十八项材料抽样实物，按计划键和源时间隔离同名局部帧。只复核，不替换原索引。"""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,json,math,runpy
def get(o,*ix):
 for i in ix:o=list(o.values())[i] if type(o)==dict else o[i]
 return o
def read(f):return json.loads(f.read_text('utf-8-sig'))
def check(k):
 if not k:raise ValueError('交叉检查未通过')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def run(d):
 inventory=runpy.run_path(str(d/'第十二任抽样归属复核.py'))
 c=inventory['C'];scan=inventory['inspect'](d)
 check(not scan['未归属实物数'] and not scan['未读超限或空图数'])
 plan=read(d.parent/c['plan']);rows=get(plan,4)
 check(len(rows)==38 and len(get(plan,2))==12 and len(get(plan,3))==13)
 check(len(get(plan,1))==64 and all(get(t,8)==24 for t in rows))
 groups=list(dict.fromkeys(get(t,0) for t in rows))
 check(len(groups)==14)
 occurrences=Counter(get(t,2) for t in rows)
 reg=get(read(d.parent/c['index']),0)
 check(len(reg)==4 and {get(r,0) for r in reg}=={7,28,33,36})
 refs={}
 for f in d.glob('第十一任*复验*.json'):
  if '独立' not in f.name and '实物' not in f.name:continue
  data=read(f)
  if '独立' in f.name:
   pos=next(i for i in [35,36,37] if get(rows[i],2)==get(data,0))
   digests=[get(data,2),get(data,3)]
  else:pos=get(data,0)-1;digests=[get(data,4)]
  check(pos not in refs and get(data,1)==get(rows[pos],3) and all(len(k)==64 for k in digests))
  refs[pos]=dict(复验证据指纹=sha(f),检查图指纹=digests)
 check(set(refs)=={7,28,33,35,36,37})
 occupied={i for i,t in enumerate(scan['明细']) if t['实物副本数'] or t['登记数']}
 check(occupied==set(refs)|{4})
 angles=read(d/'第十二任独立三帧实物分区核对.json')
 check([t['局部帧'] for t in angles['样本']]==[21,70,119])
 records=[];bands=[];seen=set()
 for i,r in enumerate(rows):
  seq=groups.index(get(r,0))+1;l=get(r,2);src=get(r,3)
  check(type(l)==int and l>0 and math.isfinite(src))
  check((seq,l) not in seen);seen.add((seq,l))
  check(len(get(r,5))==3 and 3<=len(get(r,6))<=5 and all(all(q is not None and (math.isfinite(q) if type(q) in (float,int) else bool(q)) for q in get(r,z)) for z in (5,6)))
  if i>=35:check(src==240+l)
  task=scan['明细'][i];check(get(task,0)==i+1 and task['局部帧']==l and task['源时间']==src)
  if i in refs:check(task['状态'].startswith('实物复验完成'))
  if i==4:check(task['状态'].startswith('原图在场'))
  level='已有实物禁止重渲' if i in occupied else '小数源时间须保留子帧' if src%1 else '整帧缺口，须另核原准入'
  key=hashlib.sha256(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
  records.append(dict(计划位=i+1,段序=seq,局部帧=l,源时间=src,整数帧=math.floor(src),子帧=src%1,
      同局部号计划数=occurrences[l],状态=task['状态'],保护级别=level,原索引在列=task['有原索引'],实际副本数=task['实物副本数'],
      条目指纹=key,实物证据=refs.get(i,dict(保留图指纹=c['towerimage']) if i==4 else None)))
 check(len({r['条目指纹'] for r in records})==38)
 for g in range(1,15):
  segment=[r for r in records if r['段序']==g]
  check(2<=len(segment)<=3 and all(a['局部帧']<b['局部帧'] for a,b in zip(segment,segment[1:])))
  bands.append(dict(段序=g,计划数=len(segment),已复验=sum(r['计划位']-1 in refs for r in segment),已有图回执不齐=sum(r['计划位']==5 for r in segment),
        仍缺样本的计划位=[r['计划位'] for r in segment if r['计划位']-1 not in occupied]))
 return dict(用途='现有图与回执的独立核验快照，不写入原索引。位置与局部帧不可单独作准入依据。属于同一镜头的两个实物是同次结果对照。',原计划指纹=sha(d.parent/c['plan']),
    计划数=len(rows),原索引数=len(reg),核验六项=[r for r in records if r['计划位']-1 in refs],
    未占用整帧缺口数=sum(r['保护级别'].startswith('整帧') for r in records),未占用子帧缺口数=sum(r['保护级别'].startswith('小数') for r in records),
    同号局部帧涉及数=sum(v for v in occurrences.values() if v>1),按段盘点=bands,明细=records,
    待决='塔身原图有效但退出和完整回执有缺口。六项仅为当前检查帧实物复核。尚不能据此完成材质和组合验收。')
if __name__=='__main__':
 d=Path(__file__).resolve().parent;o=run(d);f=d/'第十二任六项独立核对表.json'
 if not f.exists():
  with f.open('x',encoding='utf-8') as fh:json.dump(o,fh,ensure_ascii=False,indent=2,allow_nan=False)
 else:check(read(f)==o)
