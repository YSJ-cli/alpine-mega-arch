from model import *
import numpy as np, OpenEXR,sys
from PIL import Image
for k in sys.argv[1:]:
 a=OpenEXR.File(str(P/(k+'.exr')))
 z=a.parts[1].channels['ViewLayer.Depth.Z'].pixels
 rgb=a.parts[0].channels['ViewLayer.Combined'].pixels
 print(k,np.percentile(z,[0,10,30,50,75,90,100]),np.percentile(rgb[:,:,1],[0,25,50,80,99]))
 d=np.asarray(Image.fromarray(z).resize((84,20),resample=Image.Resampling.NEAREST))
 keys=np.percentile(z,[.03,5,12,23,33,46,55,62,76,91])
 for r in d:print(''.join('@%#*+=:-.  '[np.searchsorted(keys,v)] for v in r))
