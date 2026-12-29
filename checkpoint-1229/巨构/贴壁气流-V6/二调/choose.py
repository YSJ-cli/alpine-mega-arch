from model import *
import numpy as np
from regions import zones
from scatter import src,move,write,D,C,offset
import shutil
if len(items)>1000:
 for q in ['domains.json','routes.npy']:shutil.copyfile(P/q,P/('pool-'+q))
all_=read(P/'pool-domains.json')
paths=np.load(P/'pool-routes.npy')
ids=['waist','flank','crown','wide','cross','valley','arch','table']
cand=all_[len(src):]
n=len(cand);K=len(ids)
d=np.load('projection.npz')
dat,maxp,pre=d['dat'],d['maxp'],d['pre']
R=np.random.default_rng(5142)
goal=np.array([.020,.021,.017,.015,.016,.015,.009,.011],'f')
mid=np.array([q['mid'] for q in cand])
core=np.zeros_like(pre)
xx,yy=np.meshgrid(np.arange(32)*50+25,np.arange(18)*50+25)
for j,k in enumerate(ids):
 if k in zones:
  x,y,X,Y=zones[k]
  core[j]=((xx>x)&(xx<X)&(yy>y)&(yy<Y))
  if k in ['waist','flank','crown']:
   core[j]*=.68+.32*(np.abs(xx-(X+x)/2)<220)
 else:core[j]=0.
risk=(dat*core).mean((2,3))
mass=dat.mean((2,3))
# Exclude any big looming patch. Prefer broken, legible wakes dispersed across the basin.
valid=(mass.max(1)<.0048)&(risk.max(1)<.0019)&(maxp.max(1)<.57)
valid&=(np.max(dat,axis=(1,2,3))>.07)
kinds=np.array([v.get('from_no',0) for v in cand])
print('available',valid.sum(),[(m,int(((kinds==m)&valid).sum()))for m in move])
chosen=[];now=pre.copy()
for i in range(76):
 num=move[i] if i<len(move) else 0
 candix=np.where(valid&(kinds==num))[0]
 if not len(candix):print('out of choices',num);break
 addition=now.mean((1,2))-pre.mean((1,2))
 progress=addition/goal
 if i>=26 and progress[:6].mean()>1.02:break
 keep=np.exp(-np.minimum(1.,now/.067)*2.4)*(1.-core*.98)
 usefulness=np.clip(dat[candix],0,.104)
 # Reward independent locations away from silhouettes and existing fog.
 weighted=(usefulness*keep).mean((2,3))
 score=(weighted*(np.clip(1.-progress,.03,1.)**1.55)[None]).sum(1)
 score-=(risk[candix]*np.array([1.6,1.6,1.4,1.8,1.8,1.3,0,0])).sum(1)
 score-=np.maximum(0.,mass[candix]-.003).sum(1)*.42
 score-=np.maximum(0.,np.maximum(0.,addition+mass[candix]-goal*1.07)-np.maximum(0.,addition-goal*1.07)).sum(1)*1.1
 score*=R.uniform(.84,1.16,len(candix))
 select=candix[np.argmax(score)]
 if num==0 and score.max()<=0:break
 chosen.append(select)
 valid&=np.linalg.norm(mid-mid[select],axis=1)>96
 now+=dat[select]
 if i<8:print(num,np.round(mid[select],0),np.round(1000*mass[select],1))
print(len(chosen),'avg % before,after',pre.mean((1,2))*100,now.mean((1,2))*100)
print('coverage >3%',(pre>.03).mean((1,2)),(now>.03).mean((1,2)))
print('added in core',(risk[chosen]*1e3).sum(0))
base=all_[:len(src)];lines=list(paths[:len(src)])
for i,num in enumerate(chosen):
 e=cand[num];p=paths[e['idx']]
 e.update(idx=len(base),no=301+i)
 base.append(e);lines.append(p)
# Restore the V5 bridge-wide main axis after sampling random local headings.
outer=[e for e in base if e['group']==13]
drift=sum(e['L']*np.array(e['axis']) for e in outer)
corr=np.arctan2(C@drift,D@drift)
print('wind correction',np.rad2deg(corr))
for e in outer:
 e['yaw']-=np.rad2deg(corr)
 a=np.deg2rad(e['yaw']);e['axis']=(np.cos(a)*D+np.sin(a)*C).tolist()
 offset(e,e['mid'],lines[e['idx']])
assert [e.get('from_no')for e in base[len(src):len(src)+8]]==move
write(base,lines)

