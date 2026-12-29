from model import *
from scatter import write,offset,D,C
import numpy as np
orig=read('pool-domains.json' if False else P/'pool-domains.json')[230:]
paths=np.load(P/'pool-routes.npy')
d=np.load(P/'projection.npz')
dat=d['dat'];mx=d['maxp']
ii=[next(i for i,r in enumerate(orig) if e['mid']==r['mid']) for e in items[230:284]]
mid=np.array([v['mid']for v in orig])
xx,yy=np.meshgrid(np.arange(32)*50+25,np.arange(18)*50+25)
from regions import zones
core=np.zeros_like(dat[0])
for j,k in enumerate(['waist','flank','crown','wide','cross','valley']):
 x,y,X,Y=zones[k];core[j]=((xx>x)&(xx<X)&(yy>y)&(yy<Y))
for j,region in [(5,(1020,480,1530,875)),(1,(105,645,440,890)),(1,(230,225,455,532)),(3,(1170,357,1520,736)),(3,(90,85,430,424)),(5,(1120,553,1515,842))]:
 x,y,X,Y=region
 choices=(np.array([o.get('from_no',0)==0 for o in orig]))&(mx.max(1)<.52)&(dat.mean((2,3)).max(1)<.0038)
 for a in ii:choices&=np.linalg.norm(mid-mid[a],axis=1)>88
 now=d['pre']+np.sum(dat[ii],axis=0)
 value=(dat[:,j]*((xx>x)&(xx<X)&(yy>y)&(yy<Y))*np.exp(-now[j]*25)).mean((1,2))
 cost=(dat*core).mean((2,3)).sum(1)+.2*(dat*np.minimum(now*12,1)).mean((2,3)).sum(1)
 score=value-cost
 score[~choices]=-100.
 idx=np.argmax(score)
 if score[idx]>.00003:
  ii.append(idx);print(j,mid[idx].round(),score[idx],flush=True)
# Shift the single valley wake into a separate open patch instead of overlaying the upper bank.
key=ii[2]
temp=orig[key]
offset(temp,[-358.,-735.,21.],paths[temp['idx']]);temp['mid']=[-358.,-735.,21.]
base=items[:230];lines=list(paths[:230])
for j,num in enumerate(ii):
 e=orig[num];line=paths[e['idx']]
 e.update(idx=len(base),no=301+j);base.append(e);lines.append(line)
outer=[e for e in base if e['group']==13]
drift=sum(e['L']*np.array(e['axis']) for e in outer)
corr=np.arctan2(C@drift,D@drift)
for e in outer:
 e['yaw']-=np.rad2deg(corr)
 a=np.deg2rad(e['yaw']);e['axis']=(np.cos(a)*D+np.sin(a)*C).tolist()
 offset(e,e['mid'],lines[e['idx']])
print('count',len(base),'correction',np.rad2deg(corr))
write(base,lines)

