"""Baked local shear field for the 360 still, in metres along / across the prevailing gust."""
from pathlib import Path
import math,time,numpy as np
from scipy.ndimage import map_coordinates
t0=time.time();root=Path(__file__).resolve().parent
rng=np.random.default_rng(8662)
F=[rng.random((79,79,79),dtype=np.float32)*2-1 for _ in range(7)]
def n(i,x,y,z,k):
 a=np.empty((3,*np.broadcast_shapes(x.shape,y.shape,z.shape)),dtype='f')
 a[0]=x/k+19;a[1]=y/k+23;a[2]=z/k+54
 return map_coordinates(F[i],a,order=1,mode='grid-wrap',prefilter=False)
pitch=.5
dims=(642,596,264)
x0,y0,z0=-151.,-142.,-58.
wind=math.radians(-42)
vx,vy=math.cos(wind),math.sin(wind)
def deposit(bed,cx,cy,cz,length,span,thick,lift,fall,amount,phase,eddy,side):
 # Generate only the strip of cells intersecting each source plume.
 a0=cx*vx+cy*vy;b0=-cx*vy+cy*vx
 a1=max(0,int((a0-3.-x0)/pitch));a2=min(dims[0],int((a0+length+2.-x0)/pitch))
 db=span*2.7+7+abs(side)
 b1=max(0,int((b0-db-y0)/pitch));b2=min(dims[1],int((b0+db-y0)/pitch))
 dz=thick*3.3+abs(lift)+abs(fall)+abs(eddy)+4.
 c1=max(0,int((cz-dz-z0)/pitch));c2=min(dims[2],int((cz+dz-z0)/pitch))
 if c2<c1 or b2<b1 or a2<a1:return
 for aa in range(a1,a2,38):
  end=min(a2,aa+38)
  u=np.arange(aa,end,dtype='f')[:,None,None]*pitch+x0-a0
  v=np.arange(b1,b2,dtype='f')[None,:,None]*pitch+y0-b0
  h=np.arange(c1,c2,dtype='f')[None,None,:]*pitch+z0-cz
  t=np.clip(u/length,0.,1.);s=np.sqrt(t)
  roll=np.sin(phase+u*.166+v*.173)+.6*np.sin(.061*u-phase-.133*v)
  w=span*(.38+.77*s)
  offset=lift*(1.-np.exp(-5.*t))+fall*t**1.68+eddy*(.12+.88*s)*roll
  lean=side*t+1.65*s*np.sin(.14*u+phase)
  width=thick*(.17+1.21*s)
  xc=(u+phase*10)*.345;yc=v+phase*8-lean;zc=h-offset
  twist=n(0,xc,yc,zc,6.5);wrap=n(1,xc,yc,zc,2.45)
  distort=(twist*.76+wrap*.27)*width*1.07
  radial=((zc+distort)/width)**2+((v-lean+twist*w*.48)/w)**2
  env=np.exp(-radial*1.39)
  billows=n(2,xc+distort,yc*.67,(zc+.43*distort)*1.41,5.23)
  ribbons=n(3,xc*.8,yc,zc*1.45+.53*distort,1.84)
  turbulent=n(4,xc+wrap,yc,zc*1.6,.86)
  extent=np.clip((u+2.6)/5.,0,1)*np.clip(1-t,0,1)**1.43
  mass=np.clip(.46+.66*billows+.42*ribbons+.34*turbulent+.17*wrap,0.,1.22)
  value=env*mass*amount*extent
  bed[aa:end,b1:b2,c1:c2]+=value
def bake(name,sources):
 bed=np.zeros(dims,dtype='f')
 for j,src in enumerate(sources):
  deposit(bed,*src)
  if j%6==0:print(name,j,round(time.time()-t0,2),flush=True)
 for axis,size in enumerate(dims):
  w=np.arange(size,dtype='f');f=np.clip(np.minimum(w,size-1-w)/9,0.,1.)
  shp=[1,1,1];shp[axis]=size;bed*=f.reshape(shp)
 bed[bed<.001]=0
 np.save(root/(name+'.npy'),bed);print(name,round(time.time()-t0,2),np.count_nonzero(bed),bed.max(),flush=True)
def deck(x):return 362-362*((x-380)/950.)**2-304.08+17.5
snow=[
 (-118,31,deck(-118),73,8,2.76,4.6,-3.4,.93,.16,1.25,-4),
 (-86,27,deck(-86),128,12.7,4.42,6.3,-11.,.83,2.,2.,-2),
 (-61,-29,deck(-61),96,9,3.18,5.5,-13.7,1.04,3.8,1.24,-7),
 (-48,-32,deck(-48),77,6.5,1.19,2.3,-6.1,.9,.77,.86,1),
 (-37,17,deck(-37),49,11,1.47,4.2,-4,.65,1.,.76,1.6),
 (-7,32,deck(-7)+3,78,7,3.,8,-6,1.12,.34,1.1,3),
 (3,15,deck(3)+2.15,71,6.2,2.4,5.2,-5.1,.87,2.2,1.18,2.1),
 (4,-23,deck(4)+2.65,116,10.6,4.82,7.35,-15,1.07,1.5,2.1,-3),
 (3,-33,deck(3)+2.25,83,5.6,1.7,1.9,-8,.66,5.1,1.5,-1.82),
 (29,-31,deck(29),117,12.2,4.14,7.3,-15.,1.12,1.3,2.5,-6),
 (56,23,deck(56),82,11.6,3.23,7.17,-9.,1.15,1.55,1.14,-5),
 (82,-32,deck(82),121,9,3.7,5.1,-17.,1.16,5.31,1.69,7),
 (-101,31,deck(-101)-32,101,11,5.4,6.12,-7,.52,.6,3,-6.7),
 (-86,-31,deck(-86)-32,104,10,5,4.2,-2.3,.9,5.17,2.47,-3.81),
 (-11,-32,deck(-11)-33,124,9.72,4.54,3.84,-20,.79,1.13,3.58,-4.55),
 (66,-31,deck(66)-33,127,12,5,5,-13,.57,.7,3,-9),
 (-155,4,14,188,17,7,9,-8,.51,1.23,4.91,2.3),
 (-141,60,25,174,13.,4.88,9.17,-7.36,.56,1.21,3.26,3),
 (25,48,-39,139,14,6,5,12,.52,3.13,3,-10.)
]
dust=[(-75,-31,deck(-75)-18,69,6.1,2.,1.66,-4.7,.85,.46,1.85,-1.8),
 (-46,-32,deck(-46)-7.,58,5.22,2.73,1.62,-5.2,.61,1.8,1.81,-6.8),
 (2,-37,5,92,6.7,3.6,1.7,-8.1,.94,5.3,2.33,-2),
 (9,-32,deck(9)-28,77,5.4,1.96,-2.6,-8.2,.74,1.61,.94,-2.7),
 (62,-31,deck(62)-7,99,7,2.36,-2,-9,.95,.82,1.68,-3)]
bake('plumes',snow)
bake('ashdust',dust)
