from model import *
import OpenEXR,numpy as np
W,H=1600,900
Z={}
for k,_,_,_ in shots:
 data=shot(k)
 mat=np.array(data['matrix']);eye=mat[:3,3]
 sx=data['lens']*2/36.
 basis=mat[:3,:3]@np.diag([1/sx,H/W/sx,-1])
 f=OpenEXR.File(str(V/(k+'.exr')))
 z=f.parts[1].channels['ViewLayer.Depth.Z'].pixels.copy()
 Z[k]=(eye,basis,z)
for k,l in [('table','wide'),('wide','cross'),('waist','flank'),('arch','wide'),('crown','cross'),('wide','table')]:
 eye,basis,z=Z[k];e,b,r=Z[l]
 y,x=np.mgrid[0:H:4,0:W:4]
 d=np.stack([(x+.5)/W*2-1,1-(y+.5)/H*2,np.ones_like(x)],axis=2)@basis.T
 for norm in [True,False]:
  p=eye+d*z[::4,::4,None]/(np.linalg.norm(d,axis=2,keepdims=True) if norm else 1)
  v=(p-e)@np.linalg.inv(b).T
  u,w=np.floor((v[:,:,:2]/v[:,:,2:]+1)*np.array([W,H])/2).astype(int).reshape(-1,2).T
  ok=(u>=0)&(u<W)&(w>=0)&(w<H)&(v[:,:,2].ravel()>0)&(z[::4,::4].ravel()<5000)
  expect=(np.linalg.norm(p-e,axis=2) if norm else v[:,:,2]).ravel()[ok]
  resid=r[H-1-w[ok],u[ok]]-expect
  print(k,l,'ray' if norm else 'plane',len(resid),np.round(np.percentile(abs(resid),[2,10,25,50,80]),2),'match<2m',np.mean(abs(resid)<2).round(3))
  if k=='table':
   for i in [62,67,64]:
    a=[j for j in items if j['no']==i][0]['origin']
    loc=p[np.sum((p[:,:,:2]-a[:2])**2,axis=2)<36]
    print(i, np.round(np.percentile(loc[:,2],[10,50,90]),2)if loc.size else '-')

