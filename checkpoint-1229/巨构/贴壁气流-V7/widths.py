"""Keep the V6B streamlines and all timing. Assign six cross-sections with stable, location-specific variation."""
from model import *
from collections import Counter
import numpy as np
from copy import deepcopy
import sys
base=read(A/'domains.json')
paths=np.load(P/'routes.npy')
q=np.load(P/'weights.npz')
groups=[0,1,2,3,5,6,10,11,12,13]
names=['保留','细缕','窄带','中窄','中宽','宽带','宽雾']
widths=np.array([1.,.42,.60,.81,1.065,1.40,1.84])
heights=np.array([1.,.46,.63,.82,1.035,1.29,1.61])
weights=q['data']
rng=np.random.default_rng(607485)
n=len(base)
cols=np.array([e['group']for e in base])
jy=rng.uniform(.957,1.043,n)
jz=rng.uniform(.935,1.065,n)
jit=(jy*jz)**.925
coeff=(widths*heights)**.925
# Balance projected amounts without changing the absorption coefficient of a single volume.
def assign():
 w=weights.transpose(1,0,2,3)
 v=w.mean(axis=2)
 focus=v/v.sum(0).clip(1)
 focus[:,[0,4,7],1]*=.52
 others=w/w.sum(0).clip(1)
 target=np.array([1.,.982,1.015])
 other=others.reshape(n,-1)*.198
 mat=np.concatenate([focus.reshape(n,-1),other],axis=1)
 target_v=np.tile(target,8*4)
 mat=mat*(np.tile([1.28,1.45,1.],8*4))
 M=mat.sum(0)*target_v
 # The two sides and crown always get the full range. Wide plumes are less frequent elsewhere.
 sets={}
 for g in groups:
  idx=np.flatnonzero(cols==g)
  plan=np.array([1,2,3,4,5,6]+[3,4,2,5,3,1,4,2,5,3,6,4,2,4,5,1,3,6,3,4,2,5,3,4]*3)[:len(idx)]
  sets[g]=(idx,plan)
 def score(u):
  z=coeff[u]*jit[None,:]
  z[:,~np.isin(cols,groups)]=1
  diff=z@mat-M
  # Avoid both extreme occlusion and wholly inconspicuous changes in the hero views.
  d=(np.abs(z-1)@focus[:,:,0])
  return np.sum(diff**2,axis=1)+np.sum(np.maximum(0,.385-d)**2,axis=1)*1.3
 def pool(num):
  pop=np.zeros((num,n),np.int8)
  for g,(idx,plan) in sets.items():
   pop[:,idx]=plan[rng.uniform(size=(num,len(idx))).argsort(1)]
  return pop
 pop=pool(5000)
 for it in range(48):
  loss=score(pop);best=pop[loss.argsort()[:110]]
  pop=np.repeat(best,14,axis=0)
  for j in range(3 if it<15 else (2 if it<28 else 1)):
   for g,(idx,plan) in sets.items():
    take=np.where(rng.uniform(size=len(pop))<(.31 if it<18 else .135))[0]
    a,b=rng.choice(idx,(2,len(take)))
    pop[take,a],pop[take,b]=pop[take,b],pop[take,a]
  pop[:len(best)]=best
 print('loss',float(loss.min()))
 return best[0]
def build(tiers):
 result=deepcopy(base)
 for e,i in zip(result,tiers):
  idx=e['idx'];i=int(i)
  wy=round(widths[i]*jy[idx],5) if i else 1.
  wz=round(heights[i]*jz[idx],5) if i else 1.
  e.update(tier=i,label=names[i],width=wy,height=wz,texture=round((wy*wz)**.355,6))
  if i and max(wy,wz)>1.:
   pp=paths[idx,:,1:]
   pad=np.array([max(1,wy)*e['wy']*17.6,max(1,wz)*e['wz']*13.2])*2.36+.08
   e.update(lo=np.minimum(e['lo'],pp.min(0)-pad).tolist(),hi=np.maximum(e['hi'],pp.max(0)+pad).tolist())
  assert all(e[k]==base[idx][k] for k in base[idx] if k not in ('lo','hi'))
  assert factor(e)==factor(base[idx])
 return result
if __name__=='__main__':
 tiers=assign()
 edits=P/'adjust.json'
 if edits.exists():
  changes=read(edits)
  for e in base:
   if str(e['no']) in changes:tiers[e['idx']]=changes[str(e['no'])]
 result=build(tiers)
 print(Counter(int(i)for i in tiers))
 for g in groups:print(part[g],[(e['no'],e['tier'])for e in result if e['group']==g])
 (P/'domains.json').write_text(json.dumps(result,ensure_ascii=False,indent=1),encoding='utf8')

