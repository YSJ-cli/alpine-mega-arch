import os
os.environ['OPENCV_LOG_LEVEL']='ERROR'
from pathlib import Path
import cv2,json,numpy as np, math
from PIL import Image
r=Path(__file__).parent
dem=np.load(r/'alps.npy');cams={c['f']:c for c in json.loads((r/'cam.json').read_text('utf8'))}; orig=np.load(r/'xyz.npy');ax=orig[0,:,0]
def lookup(arr,x,y):return cv2.remap(arr,x.astype('f'),y.astype('f'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
def original(x,y):return lookup(orig[:,:,2],np.interp(x,ax,np.arange(len(ax))),np.interp(y,ax,np.arange(len(ax))))
def smooth(v):
 u=np.clip(v,0,1);return u*u*(3-2*u)
def alp(x,y,angle=36,cx=-620,cy=2300,top=648,scale=.52,hs=.48):
 a=math.radians(angle);C=math.cos(a);S=math.sin(a)
 E=3437+(-C*(x-cx)+S*(y-cy))/scale;N=2626+(-S*(x-cx)-C*(y-cy))/scale
 elev=lookup(dem,(E-1)/2,(5999-N)/2)
 edge=smooth(np.minimum(np.minimum(7000-E,E),np.minimum(6000-N,N))/430)*smooth((y-1020)/350)*smooth((3530-y)/510)*smooth((1900-abs(x))/510)
 g=original(x,y);target=(elev-3967)*hs+top
 return g+edge*(target-g)
def grid(step=2,**kwargs):
 x,y=np.meshgrid(np.arange(-2100,2101,step,dtype='f'),np.arange(950,3601,step,dtype='f')); return x,y,alp(x,y,**kwargs)
def relief(x,y,z):
 vy,vx=np.gradient(z,float(y[1,0]-y[0,0]),float(x[0,1]-x[0,0]));fac=1./np.sqrt(vx*vx+vy*vy+1);h=z-cv2.GaussianBlur(z,(0,0),5);hh=z-cv2.GaussianBlur(z,(0,0),12)
 snow=smooth((fac-.5 + np.clip(-.021*h,-.18,.18)+np.clip(.0003*(z-440),-.09,.08))/.29)
 light=np.clip((.5-.82*vx-.10*vy)*fac,0,1)
 return np.clip((32+144*snow)*(.58+.34*light+.08*fac)*np.clip(1+.012*hh,.66,1.3)+10+73* np.clip((y-1100)/2800,0,1),0,255)
def prev(args,f=210,W=960):
 x,y,z=grid(**args);col=relief(x,y,z);dx=float(x[0,1]-x[0,0]);dy=float(y[1,0]-y[0,0]);c=cams[f];p=np.array(c['p']);v=np.array(c['frame']);H=9*W//16;M=np.zeros((H,W),dtype='f')+56;d=np.linspace(0,1,W)[None,:,None];a=(1-d)*v[3]+d*v[0];b=(1-d)*v[2]+d*v[1];start=np.arange(float(y.min()),float(y.max()),.84,dtype='f')[:,None];xx=p[0]+(start-p[1])*(a[0,:,0]+b[0,:,0])/(a[0,:,1]+b[0,:,1]);u=(xx-x[0,0])/dx;t=np.broadcast_to((start-y[0,0])/dy,u.shape);zz=lookup(z,u,t);cc=lookup(col,u,t);pv=(zz-p[2])/(start-p[1]);row=((a[0,:,2]-pv*a[0,:,1])/(a[0,:,2]-b[0,:,2]-pv*(a[0,:,1]-b[0,:,1]))*H).astype('i');y0=np.zeros(W,'i')+H
 for rr,g in zip(row,cc):
  for _ in range(8):
   mask=(rr<y0)&(y0>0)
   if not mask.any():break
   y0[mask]-=1;M[y0[mask],mask]=g[mask]
 M[:,int(W*.505):int(W*.884)]=26
 return M.astype('uint8')
if __name__=='__main__':
 q=[]
 for a in (19,35,52,70,85,100):
  im=prev({'angle':a},W=752);cv2.putText(im,str(a),(22,38),0,.8,230,1,16);q.append(im)
 Image.fromarray(np.block([q[:2],q[2:4],q[4:]])).save(r/'angles.jpg',quality=93)
