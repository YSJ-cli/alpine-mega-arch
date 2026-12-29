from model import *
from regions import zones
import numpy as np
from PIL import Image
angles={}
for label,grps in [('塔腰及其外移',[1]),('塔冠及其外移',[2])]:
 g=grps[0]
 ns=[e['no'] for e in read(B/'domains.json') if e['group']==g]
 art=[e for e in items if e['group']==g or e.get('from_no') in ns]
 assert len(art)==len(ns)
 a=np.array([np.subtract(e['end'],e['origin']) for e in art]).mean(0)
 angles[label]=float(np.rad2deg(np.arctan2(a[1],a[0])))
for g in [0,3,4,5,6,7,8,9,10,11,13]:
 a=np.array([np.subtract(e['end'],e['origin']) for e in items if e['group']==g]).mean(0)
 angles[part[g]]=float(np.rad2deg(np.arctan2(a[1],a[0])))
assert max(abs(x+75)for x in angles.values())<.0001,angles
print(angles)
base=read(A/'domains.json');p=np.load(P/'routes.npy');pold=np.load(A/'routes.npy')
assert np.array_equal(p[:230],pold)
moved={}
for src in base:
 q=next(e for e in items if e['no']==src['no'])
 if q['group']!=14:assert q==src
 else:
  e=next(e for e in items if e.get('from_no')==src['no'])
  assert np.array_equal(p[e['idx']],pold[src['idx']])
  for key in ['axis','L','wy','wz','scale','unit','strength','v3','head','tail','lag','shift','seed']:assert e[key]==src[key]
  assert factor(e)==factor(src)
  moved[e['from_no']]=[src['origin'],e['origin']]
assert len(moved)==8
data={}
for k,(x,y,X,Y) in zones.items():
 frames=[713,752,800] if k!='valley' else [748,797,839]
 m=[]
 for f in frames:
  q=np.stack([1-np.exp(-np.load(folder/f'tau-{k}-{f:04}.npy').astype('f')) for folder in (B,A,P)])
  side=np.concatenate([q[:,:,:470],q[:,:,1130:]],axis=2)
  def means(a):return a.mean((1,2),dtype='f8')
  block=q.reshape(3,9,100,16,100).mean((2,4))
  m.append([means(q[:,y:Y,x:X]),means(side>.05),means(side>.1),means(q<.005),means(block>.03),means(q)])
 m=np.array(m);avg=m.mean(0)
 data[k]=dict(frames=frames,roi=[x,y,X,Y],mean=avg.tolist(),new_to_first=avg[0,2]/avg[0,1],measurements=m.tolist())
 print(k,'avg %',np.round(avg*100,2).tolist(),'core vs 1st',round(avg[0,2]/avg[0,1],3))
(P/'distribution.json').write_text(json.dumps(dict(angles=angles,moved=moved,columns=['V5','V6','V6B'],metrics=['ROI','outer gt 5%','outer gt 10%','clear lt 0.5%','100px grids gt 3%','full opacity'],data=data),ensure_ascii=False,indent=1),encoding='utf8')

