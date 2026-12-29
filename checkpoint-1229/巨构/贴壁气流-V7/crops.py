from model import *
import numpy as np
from regions import zones
chosen={}
for k,(xx,yy,XX,YY) in zones.items():
 fs=[713,752,800] if k!='valley' else [748,797,839]
 images=[]
 for f in fs:
  a,b=[1-np.exp(-np.load(parent/f'tau-{k}-{f:04d}.npy').astype('f')) for parent in [A,P]]
  images.append(np.minimum(.24,abs(a-b))**1.3*(.75+np.minimum(.4,b)))
 h=np.mean(images,axis=0).reshape(45,20,80,20).mean((1,3))
 x,y=np.meshgrid(np.arange(80),np.arange(45))
 center_x=np.clip((xx+XX)/40,19,61);center_y=np.clip((yy+YY)/40,8,37)
 scores=[]
 for X in range(0,41):
  for Y in range(0,30):
   d=((X+20-center_x)/17)**2+((Y+8-center_y)/16)**2
   score=h[Y:Y+16,X:X+40].sum()/(1.+.4*d)
   scores.append((float(score),X*20,Y*20))
 score,xx,yy=max(scores);chosen[k]=[xx,yy]
 print(k,xx,yy,[round(float(z[yy:yy+314,xx:xx+792].mean())*100,3)for z in images])
 if k in ('flank','crown','wide'):
  print('\n'.join(''.join(' .:-=+*#%@'[i] for i in row) for row in np.minimum(9,(h.reshape(15,3,80).mean(1)*250).astype(int))))
(P/'crops.json').write_text(json.dumps(chosen))

