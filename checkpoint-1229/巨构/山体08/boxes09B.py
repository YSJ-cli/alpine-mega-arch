import numpy as np,cv2,hashlib,json
from pathlib import Path
r=Path(__file__).parent
for version in ['08B','09','09B']:
 path=r/f'联合{version}_313.jpg';data=path.read_bytes();g=cv2.imdecode(np.frombuffer(data,np.uint8),0);assert g.shape==(1440,2560)
 for title,x0,y0,x1,y1 in [('上框',.23,.391,.385,.652),('下框',.041,.711,.231,.936)]:
  a=g[int(y0*1440):int(y1*1440),int(x0*2560):int(x1*2560)].astype('f');f=cv2.GaussianBlur(a,(0,0),2);b=cv2.GaussianBlur(a,(0,0),10);print(version,title,'p10/50/90',np.percentile(a,[10,50,90]),'dark<40',round(float(np.mean(a<40)*100),1),'p90 contrast',round(float(np.percentile(abs(f-b),90)),2))

