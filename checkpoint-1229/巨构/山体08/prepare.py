from pathlib import Path
import json,time,numpy as np,cv2,os
r=Path(__file__).parent;a=r.parent/'山体07'
def bounds(g):return np.array([np.min(g,axis=(0,1)),np.max(g,axis=(0,1))])
def attr(g):
 def grad(G):return np.gradient(G,axis=1),np.gradient(G,axis=0)
 x,y,z=g.transpose(2,0,1);ax,bx=grad(x);ay,by=grad(y);D=ax*by-bx*ay
 print('cross',np.percentile(D,[0,1,50,100]),flush=True);assert D.min()>0
 def up(Z):
  az,bz=grad(Z);vx=(az*by-bz*ay)/D;vy=(bz*ax-az*bx)/D;return vx,vy,1./np.sqrt(1+vx*vx+vy*vy)
 ux,uy,uz=up(z);step=np.clip(D**.5,.18,10);local=cv2.GaussianBlur(z,(0,0),2.1);wider=cv2.GaussianBlur(z,(0,0),8.75)
 dx,dy,dz=up(local);pocket=np.clip((local-z)*.095/step,-.13,.15)+np.clip((wider-z)*.016/step,-.10,.12)
 lee=np.clip((.259*dx-.966*dy)*dz,-.8,.8)*.055
 cover=np.clip(.69*uz+.31*dz+pocket+np.clip((z-330)*.00023,-.07,.08)-lee,0,1)
 occl=np.clip(1+np.clip((z-local)*.105/step,-.21,.115)+np.clip((z-wider)*.021/step,-.20,.1),.55,1.19)
 assert np.isfinite(cover).all() and np.isfinite(occl).all()
 return cover.astype('f'),occl.astype('f')
def build(k):
 g=np.ascontiguousarray(np.load(r/k/(k+'.npz'))['xyz'],dtype='f');print(k,g.shape,bounds(g),flush=True)
 if k=='near':assert g[:,:,2].max()>400 and g[:,:,2].max()<610
 s,o=attr(g);print('cover',np.percentile(s,[1,25,50,75,99]),flush=True);np.savez(r/(k+'_data.npz'),xyz=g,ao=o,snow=s)
if __name__=='__main__':
 for key in ['far','near']:build(key)
