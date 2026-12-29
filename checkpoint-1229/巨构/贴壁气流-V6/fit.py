import review as v
from review import *
from regions import zones
full=True
for k in zones:
 camera(k)
 allbuf=np.frombuffer(buf.read(),dtype='f').reshape(-1,28)[:v.count].copy()
 nums=np.round(allbuf[:,16]*len(items)-.5).astype(int)
 no=np.array([items[i]['no'] for i in nums])
 g=np.array([items[i]['group']for i in nums])
 x,y,X,Y=np.array(zones[k])//scale
 frames=([748,797,839] if k=='valley' else [713,752,800])
 def evalset(sel,old=False):
  v.count=sel.sum().item()
  if v.count==0: return np.zeros((len(frames),Y-y,X-x),'f')
  z=allbuf[sel].copy()
  if old:
   for j,m in enumerate(nums[sel]):
    z[j,20]=items[m]['seed'][0];z[j,24:]=[1,1,0,0]
  buf.write(z.tobytes())
  out=[]
  for f in frames:draw(f);out.append(alpha()[y:Y,x:X].copy())
  return np.array(out)
 old=evalset(g<11,True)
 a=evalset(np.ones_like(g,bool))
 groups=[g==1,g==2,np.isin(no,[12,14,15,16]),np.isin(no,[60,62,63,64]),g==11]
 def mass(t):return (1-np.exp(-t)).sum()
 T=mass(old)
 print(k, 'new',round(float(mass(a)/T),4),'orig',round(float(old.mean()),4),'fraction V5',np.round([mass(evalset(m,True))/T for m in groups[:-1]],3),'V6',np.round([mass(evalset(m))/T for m in groups],3),'other',round(float(mass(evalset(~np.any(groups,axis=0)))/T),3),flush=True)

