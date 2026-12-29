from PIL import Image,ImageOps
import numpy as np,sys
for name in sys.argv[1:]:
 path,*params=name.split('@');p=Image.open(path if len(path)>1 else f'参考/{path}.jpg').convert('RGB')
 print(name,p.size)
 if params:
  x,y,u,v=map(float,params[0].split(','));p=p.crop((x*p.width,y*p.height,u*p.width,v*p.height))
 w=int(params[1]) if len(params)>1 else 94;h=int(min(54,w*p.height/p.width*.49))
 a=np.array(p.resize((w,h)),float)
 gray=a@np.array([.25,.62,.13]);lo,hi=np.percentile(gray,[2,99]);ids=np.clip((gray-lo)/(hi-lo+.001)*10,0,10).astype(int)
 for i,row in enumerate(ids):
  print('%02d'%int(i/h*100),''.join("  .:-=+*#%@"[k] for k in row))
 print('P2',lo,'P99',hi)
 print('RGB 5x5')
 for row in np.array(p.resize((5,5))):print(' '.join('%02x%02x%02x'%tuple(c) for c in row))
