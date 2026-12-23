from pathlib import Path
import numpy as np
w=Path(__file__).resolve().parent
a=np.load(w/'widejet.npy')
u=np.arange(a.shape[0],dtype='f')[:,None]*4.-1136
v=np.arange(a.shape[1],dtype='f')[None,:]*4.-1056
z=np.arange(a.shape[2],dtype='f')[None,None,:]*4.-264
x=u*.743145+v*.669131;y=-u*.669131+v*.743145
def mask(px,py,r,s):return np.exp(-((x-px)/r)**2-((y-py)/s)**2)[:,:,None]
a*=1-.92*mask(0.,-6.,243.,274.)*np.clip((z-155)/65.,0.,1.)
a*=1-.725*mask(-492,-49,438,128)*np.exp(-((z-117)/93)**2)
a*=1-.61*mask(-489,-44,341,193)*np.clip((z-175)/110,0,1)
a*=1-.38*mask(625,0,390,262)*np.clip((z-120)/121.,0.,1.)
np.save(w/'clearjet.npy',a)
