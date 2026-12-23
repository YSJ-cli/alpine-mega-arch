"""Last light. A second turbulent scale for the lower cloud deck, plus natural sunlight shafts."""
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
import time
work=Path(__file__).resolve().parent
t0=time.time()
q=np.load(work/'moisture.npy',mmap_mode='r')
out=np.lib.format.open_memmap(work/'anvil.npy',mode='w+',dtype='f',shape=q.shape)
# Keep the bed continuous, carve a patchy dry slot behind the pier and form lit towers to either side.
xn=np.arange(q.shape[2],dtype='f')
yn=np.arange(q.shape[1],dtype='f')
x=xn[None,None,:]*4-1506.1711;y=yn[None,:,None]*4-1524.5
r=np.random.default_rng(260323)
G=r.standard_normal((10,59,59,59),dtype='f')
def n(i,x,y,z,k):
 a=np.empty((3,*np.broadcast_shapes(x.shape,y.shape,z.shape)),dtype='f');a[0]=x/k+11.41;a[1]=y/k+13.679;a[2]=z/k+19.776
 return map_coordinates(G[i],a,order=1,mode='grid-wrap',prefilter=False)
def body(x0,y0,rx,ry):
 return np.exp(-((x-x0)/rx)**2-((y-y0)/ry)**2)
def cap(x0,y0,rx,ry):return np.maximum(0,1.-((x-x0)/rx)**2-((y-y0)/ry)**2)**.532
def splitbands(a,b,k):
 f=n(k,a,b,a*0.,235);return f
dry=body(-122,81,468,318)
# Screen out areas directly behind the passing ships.
slot=body(199,-238,416,259)+body(-367,227,231,258)*.51
patch=splitbands(x,y,6)
zlevel=-309.+patch*32+splitbands(x,y,8)*33-47*dry
for ax,ay,rx,ry,height in [(-551,-212,155,112,209),(-496,-230,83,142,233),(-629,-127,129,162,296),(-384,-493,185,153,221),(-462,-403,164,195,246),(-211,-316,132,129,222),(-363,-296,154,166,201),(-219,-83,133,111,195),(49,-104,154,130,183),(-27,-51,110,97,214),(87,-9,156,101,182),(-74,-182,121,90,211),(-146,-489,142,197,249),(-242,-513,161,98,252),(429,-345,218,277,258),(62,-618,264,193,327),(282,-520,165,175,323),(338,-570,145,187,364),(33,-488,127,174,214),(71,-410,212,113,207),(91,-587,114,127,238),(-931,28,210,186,347),(-686,221,148,178,282),(-327,649,218,131,336),(-517,311,197,117,263),(22,661,218,233,304),(-191,806,131,152,354),(120,339,161,226,259),(433,216,227,185,293),(780,52,134,143,327),(839,-69,187,191,396),(565,-292,191,138,269),(676,-404,245,161,358),(932,-415,205,212,432)]:
 zlevel=np.maximum(zlevel,-307.+height*cap(ax,ay,rx,ry)+24*patch-38*slot)
for j in range(0,len(q),6):
 z=(j+np.arange(min(6,len(q)-j),dtype='f'))[:,None,None]*4.-460
 f=n(0,x,y,z,64)
 g=n(1,x+13*f,y,z*1.25,34.)
 h=n(2,x+9*g,y+6*f,z*1.14,16.)
 grain=n(3,x+2*g,y,z,8.12)
 trunk=n(4,x+17*f,y+13*g,z*1.24,106)
 fine=f*16+g*12+h*6.67+grain*4.08
 A=np.empty((3,*f.shape),dtype='f')
 A[0]=(z+460.+fine+12.*trunk)*.25
 A[1]=yn[None,:,None]+f*3.74+g*2.51
 A[2]=xn[None,None,:]+g*2.97+trunk*2.5
 original=map_coordinates(q,A,order=1,mode='constant',prefilter=False)
 level=original*(.737+np.clip(g*.41+f*.16+h*.37+grain*.33,-.607,.49))
 # Evaporate the uniform sheet so the gaps reveal the glacial chasm.
 level*=np.clip(1.-.775*slot-.25*dry,.18,1.1)
 cover=np.clip((zlevel-z+fine+16*trunk)/63,0.,1.)**1.51
 cover*=np.clip(.846+.23*f+.21*g+.3*h+.165*grain,.06,1.32)
 cover*=np.clip((-z+89.)/75.,0,1)*np.clip((z+428)/63,0,1)
 bound=np.clip((1450.-np.maximum(np.abs(x),np.abs(y)))/210.,0,1)
 total=level+.885*cover*bound
 # Keep an open, gently billowing half-light at the windows.
 total*=np.clip((z+460)/28.,0,1)*np.clip((288-z)/68.,0,1)
 total*=1-.64*body(890,-50,193,147)*np.clip((z-23)/77,0,1)
 total*=1-.52*body(-799,7,132,130)*np.clip((z-21)/83,0,1)
 out[j:j+len(z)]=np.clip(total,0,1.33)
 if j%30==0:print('Cloud iteration',j,round(time.time()-t0,1),flush=True)
out.flush();print('OK',out.shape,time.time()-t0)
