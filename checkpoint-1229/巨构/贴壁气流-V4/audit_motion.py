from pathlib import Path
import json, numpy as np,math
P=Path(__file__).resolve().parent;S=P/'samples'
E=json.loads((P/'seeds.json').read_text(encoding='utf8'))
R=json.loads((S/'regions.json').read_text(encoding='utf8'))
x=np.fromfile(S/'dist.bin','f')[::2]
def area(f):
 t=(f-1)/30;cycles=math.floor(t/6);a=cycles*4*.116*4/3
 for c in (.85,2.25,3.75,5.15):
  u=max(0,min(1,(t-cycles*6-c+.116)/.232));a+=.116*4/3*u*u*(3-2*u)
 return a
# Estimate animation speed independently from the moving density pattern.
# Split strips at resets. Pool standardized centre segments with equal arclength spacing.
n=len(x);count=195
f=np.zeros((count,n),'f')
for i in range(count):
 raw=np.memmap(S/('%04d.bin'%(691+i)),mode='r',dtype='f')
 f[i]=raw[n*6::2]
 del raw
vs=np.zeros(n,'f');zone=np.zeros(n,'i')
for j,(e,(name,a,b)) in enumerate(zip(E,R)):
 vs[a//2:b//2]=e['v3'];zone[a//2:b//2]=j
std=f.std(0)
ix=np.where((std>.018)&(x>15)&(np.r_[x[10:]-x[:-10],np.zeros(10)]>21))[0]
ix=ix[::max(1,len(ix)//22000)]
sig=(f-f.mean(0))/(std+.0001)
dx=x[ix+1]-x[ix]
assert np.min(dx)>1
report={}
for typ in ('steady','gust'):
 lag=3
 pairs=np.arange(0,count-lag)
 boosts=np.array([1+15/31*(area(691+i+lag)-area(691+i))*30/lag for i in pairs])
 sel=pairs[boosts==1][::4] if typ=='steady' else pairs[boosts>1.24]
 sel=sel[:36]
 left=sig[sel[:,None],ix]
 scores=[]
 offsets=np.arange(0.,10.25,.25)
 for mul in offsets:
  j=mul*lag/30*vs[ix]/dx
  k=ix+j.astype('i');w=(j%1).astype('f')
  right=(1-w)*sig[(sel+lag)[:,None],k]+w*sig[(sel+lag)[:,None],k+1]
  scores.append(float(np.mean(left*right)))
 peak=int(np.argmax(scores))
 report[typ]=dict(n=len(sel),expected=float(6*boosts[sel].mean()),observed=float(offsets[peak]),correlation=scores[peak],noMotion=scores[0])
 print(typ,report[typ])
report['parts']={}
for part in ('拱肋','塔腰','塔冠','承台'):
 group=[e for e in E if e['part']==part]
 d=np.mean([np.array(e['end'])-e['origin'] for e in group],0)
 report['parts'][part]=dict(count=len(group),degrees=math.degrees(math.atan2(d[1],d[0])),range=[min(e['arc'] for e in group),max(e['arc'] for e in group)])
print(report['parts'])
(P/'motion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
