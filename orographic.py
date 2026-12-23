"""Precompute an alpine moisture field in metres. Seeds are independent of the renderer."""
from pathlib import Path
import numpy as np,time,sys
from scipy.ndimage import map_coordinates
work=Path(__file__).resolve().parent/'work'
def bake(voxel=5):
 t=time.time()
 extent=1530; bottom=-460;top=295
 values=np.arange(-extent,extent,voxel,dtype=np.float32)
 zs=np.arange(bottom,top,voxel,dtype=np.float32)
 output=np.lib.format.open_memmap(work/'moisture.npy',mode='w+',dtype='f',shape=(len(zs),len(values),len(values)))
 rng=np.random.default_rng(3008)
 grids=rng.standard_normal((11,67,67,67),dtype=np.float32)
 def sample(i,x,y,z,k=1):
  shape=np.broadcast_shapes(x.shape,y.shape,z.shape)
  a=np.empty((3,*shape),dtype='f')
  a[0]=z/k+3.8173;a[1]=y/k+7.415;a[2]=x/k+9.734
  return map_coordinates(grids[i],a,order=1,mode='grid-wrap',prefilter=False)
 x=values[None,None,:];y=values[None,:,None]
 def hill(a,b,r,s):
  return np.exp(-((x-a)/r)**2-((y-b)/s)**2)
 edge=np.clip((extent-np.maximum(abs(x),abs(y)))/300.,0,1)
 # Moisture convergence on the leeward slopes. The near berth and the camera lie in dry air.
 d=np.hypot(x,y)
 level=-166+97*np.clip((d-310)/600,0,1)+69*sample(1,x,y,x*0,379)+43*sample(5,x,y,y*0,180)
 level+=119*hill(468,496,513,373)+142*hill(-583,520,481,402)+133*hill(873,-452,308,412)+90*hill(-799,-195,274,190)
 level+=101*hill(142,-660,242,256)-143*hill(-226,-118,524,392)-113*hill(-701,-582,437,390)-93*hill(464,-198,385,243)+177*hill(-54,-136,144,181)+163*hill(-342,-319,181,118)
 fraction=np.clip(.65+.21*sample(2,x,y,x*0,486)-.41*hill(-158,-285,584,591),.09,1.)
 for j in range(0,len(zs),8):
  z=zs[j:j+8,None,None]
  # Fractal coordinate advection at the cap and in sloping tendrils.
  dx=sample(2,x,y,z,96);dy=sample(3,x,y,z,86);dz=sample(4,x,y,z,61)
  a=x+44*dx+14*dy+.46*z;b=y+42*dy+16*dz;c=z*1.22+30*dz
  n=sample(5,a,b,c,162);n2=sample(6,a,b,c,73)
  n3=sample(7,x+16*dy,y+22*dx,z*1.23,32)
  n4=sample(8,x+9*n3,y+10*n,z*1.26,16)
  n5=sample(9,x,y,z*1.34,8)
  ridge=56*n+61*n2+37*n3+21*n4+10*n5
  density=(level-z+ridge)/73.
  density=np.clip(density,0,1)**1.27*np.clip(fraction+.27*n+.22*n2+.19*n3+.15*n4+.124*n5,.0,1.23)
  # Detached bands of rotor cloud with a feathered envelope, avoiding the cameras.
  sheet=(
   1.97*hill(18,51,162,115)*np.exp(-((z-111+.11*x)/44.)**2)
   +1.68*hill(-524,91,255,104)*np.exp(-((z-60)/59.)**2)
   +1.42*hill(449,-484,286,115)*np.exp(-((z-65)/62.)**2)
   +2.28*hill(-31,18,175,170)*np.exp(-((z+58)/126.)**2)
   +1.64*hill(-803,-207,294,104)*np.exp(-((z-99)/53.)**2)
   +1.31*hill(-145,-648,181,114)*np.exp(-((z-73)/82.)**2))
  v=sample(10,x+24*dy,y,z*2.23,63)
  wisp=np.clip(sheet*(.46+.26*v+.22*n3+.112*n5)-.29,0,1)
  density+=.215*wisp**1.44
  density*=edge*np.clip((top-z)/90,0,1)*np.clip((z-bottom)/76,0,1)
  density*=1-np.clip(1.44*hill(-256,-358,147,142),0,1)*np.clip((z+40)/100,0,1)
  density*=1-np.clip(1.2*hill(-383,-288,253,142),0,1)*np.clip((z-18)/107,0,1)
  output[j:j+len(z)]=density
  if j%32==0:print('Cloud slabs',j,len(zs),round(time.time()-t,2),flush=True)
 output.flush()
 print('DONE',output.shape,voxel,round(time.time()-t,2))
if __name__=='__main__':bake(int(sys.argv[1]) if len(sys.argv)>1 else 5)
