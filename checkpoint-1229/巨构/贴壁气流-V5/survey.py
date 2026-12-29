from model import *
import OpenEXR,numpy as np
cloud=[]
for k,_,_,_ in shots:
 data=shot(k)
 mat=np.array(data['matrix']);eye=mat[:3,3]
 sx=data['lens']*2/36.
 W,H=1600,900
 basis=mat[:3,:3]@np.diag([1/sx,H/W/sx,-1])
 f=OpenEXR.File(str(V/(k+'.exr')))
 z=f.parts[1].channels['ViewLayer.Depth.Z'].pixels
 y,x=np.mgrid[0:H,0:W]
 d=np.stack([(x+.5)/W*2-1,1-(y+.5)/H*2,np.ones_like(x)],axis=2)@basis.T
 p=eye+d*z[:,:,None]
 cloud.append(p[(p[:,:,2]>45)&(p[:,:,2]<165)].astype('f'))
p=np.vstack(cloud)
for e in items:
 if e['group']!=3:continue
 a=np.array(e['origin'])
 print(e['no'],a)
 for i in (0,.15,.35,.55,.8):
  xy=a*(1-i)+np.array(e['end'])*i
  nearby=p[np.sum((p[:,:2]-xy[:2])**2,axis=1)<36]
  if nearby.size:print(np.round(xy).astype(int), np.round(np.percentile(nearby[:,2],[5,50,95],axis=0),1))
print('x 0-300')
for y in [-350,-260,-180,-140,-120,-105,-90,-70,-50,-35,-20,0,25,50,65]:
 sample=p[np.abs(p[:,1]-y)<3]
 print(y,' '.join(str(int(np.percentile(z,95)))if len(z:=sample[np.abs(sample[:,0]-x)<4,2])else '-' for x in range(0,300,10)))
