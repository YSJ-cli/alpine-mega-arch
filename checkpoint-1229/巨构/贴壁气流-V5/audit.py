from model import *
import numpy as np
from PIL import Image
def metrics(a):
 return [float(a.mean()),float((a>.05).mean()),float((a>.30).mean()),float((a>.60).mean()),float(np.abs(np.diff(a,axis=0)).mean()+np.abs(np.diff(a,axis=1)).mean())]
a=[];b=[];d={}
for k,st,num,name in shots[:7]:
 d[k]={}
 for f in (713,752,800):
  prev=np.asarray(Image.open(V/f'mask-{k}-{f:04}.jpg').convert('L'),dtype='f')/255
  now=1-np.exp(-np.load(P/f'tau-{k}-{f:04}.npy').astype('f'))
  assert prev.shape==now.shape==(900,1600)
  a.append(metrics(prev));b.append(metrics(now))
  d[k][f]=dict(V4=a[-1],V5=b[-1])
A=np.mean(a,0);B=np.mean(b,0)
print(A,B,B/A)
d['overall']={'metrics':['opacity','coverage .05','coverage .30','coverage .60','gradient L1'],'V4':list(A),'V5':list(B),'ratio':list(B/A)}
d['wind']={}
for name in part:
 e=[v for v in items if v['part']==name]
 az=np.mean([np.subtract(i['end'],i['origin']) for i in e],0)
 deg=math.degrees(math.atan2(az[1],az[0]))
 assert abs(deg+75)<.0001
 d['wind'][name]=dict(sources=len(e),angle=deg)
for e in items[:48]:
 assert e['v3']==read(V/'seeds.json')[e['no']-1]['v3']
d['speed_check']=[min((clock(i+1)[1]-clock(i)[1])*30 for i in range(1,181)),max((clock(i+1)[1]-clock(i)[1])*30 for i in range(1,181))]
print(d['speed_check'])
(P/'check.json').write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding='utf8')
