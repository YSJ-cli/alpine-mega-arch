import review as v
from review import *
from regions import zones
for k in ['waist','flank','crown','cross','wide','valley','arch','table']:
 camera(k)
 allbuf=np.frombuffer(buf.read(),dtype='f').reshape(-1,28)[:v.count].copy()
 nums=np.round(allbuf[:,16]*len(items)-.5).astype(int)
 x,y,X,Y=np.array(zones.get(k,(533,0,1067,900)))//scale
 values=[]
 for sel in [nums<183, (nums>=18)&(nums<39)]+[nums==i for i in nums if i>=183]:
  v.count=sel.sum().item()
  buf.write(allbuf[sel].tobytes())
  vv=[]
  for f in (752,800,713):
   draw(f);a=1.-np.exp(-alpha())
   vv.append([a.mean(),a[y:Y,x:X].mean(),(a>.005).mean(),a.max()])
  m=np.mean(vv,axis=0)
  no=items[nums[sel][0]]['no'] if v.count==1 else 'base' if len(values)==0 else 'tower'
  if m[0]>.00009:values.append((no,*(m*1000).round(2).tolist()))
 print(k,sorted(values,key=lambda p:-p[1])[:15],flush=True)

