from review import *
import review as v
from regions import zones
data={}
for k in zones:
 camera(k)
 batch=np.frombuffer(buf.read(),dtype='f').reshape(-1,28)[:v.count].copy()
 ix=np.round(batch[:,16]*len(items)-.5).astype(int)
 a=[]
 for i in range(18,39):
  sel=ix==i
  if sel.sum()==0:a.append(0.);continue
  v.count=1;buf.write(batch[sel].tobytes())
  n=[]
  for f in (713,736,752,765,789,800,819,833):
   draw(f);n.append((1-np.exp(-alpha())).sum())
  a.append(np.mean(n))
 data[k]=np.array(a)/sum(a)*100
for i,e in enumerate(items[18:39]):
 print(e['no'],e['kind'],np.round(e['origin']).astype(int),np.round([v[i] for v in data.values()],1),flush=True)
np.save('importance',np.array(list(data.values())))

