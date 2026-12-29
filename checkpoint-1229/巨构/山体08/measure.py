import numpy as np,cv2,csv,json,sys
from pathlib import Path
r=Path(__file__).parent
for tag in sys.argv[1:]:
 p=r/(tag+'_313.jpg');g=cv2.imdecode(np.fromfile(str(p),np.uint8),0).astype('f');blur=[cv2.GaussianBlur(g,(0,0),k) for k in [1,4,12]]
 for row in csv.DictReader((r/'review/roi.csv').open(encoding='utf-8-sig')):
  if int(row['frame'])!=313:continue
  x,y,x1,y1=map(int,list(row.values())[2:6]);idx=np.s_[y:y1,x:x1];print(tag,row['region'],'p10,50,90',np.percentile(g[idx],[10,50,90]),'fine / medium',[round(float(np.percentile(abs(a[idx]-b[idx]),90)),2) for a,b in zip(blur,blur[1:])])
for key in ['near','far']:
 z=np.load(r/(key+'_data.npz'));snow=z['snow'];print(key,np.percentile(snow,[1,10,25,50,75,90,99]))
