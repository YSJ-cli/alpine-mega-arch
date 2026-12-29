from test import *
import cv2,numpy as np,json
from PIL import Image
def read(x,y):
 p=r/f'{x}-{y}.tif'
 if not p.exists(): print('missing',x,y);return np.zeros((500,500),'f')
 a=cv2.imdecode(np.frombuffer(p.read_bytes(),'uint8'),-1)
 if a is None:a=np.asarray(Image.open(p))
 assert a.shape==(500,500);return a
q=np.block([[read(x,y) for x in range(2640,2647)] for y in range(1161,1155,-1)])
np.save(r/'alps.npy',q)
print(q.shape,q.min(),q.max()); y,x=np.unravel_index(q.argmax(),q.shape);print(x*2,6000-y*2)
for y in range(0,3000,100):print(6000-y*2,' '.join('%04d'%k for k in q[y,::100]))
vy,vx=np.gradient(q/2);a=np.clip((.62+vx*.5+vy*.65)/(1+vx*vx+vy*vy)**.5,.0,1)*160+q/42
im=cv2.cvtColor(cv2.resize(a.astype(np.uint8),(1050,900)),cv2.COLOR_GRAY2BGR)
for i in range(0,1050,75):
 for j in range(0,900,75):
  cv2.circle(im,(i,j),2,(0,160,255),-1);cv2.putText(im,str(i*20//3)+','+str(6000-j*20//3),(i+2,j+14),0,.32,(20,170,255))
Image.fromarray(im[:,:,::-1]).save(r/'map.jpg',quality=90)
if (r/'rock.json').exists():
 obj=json.loads((r/'rock.json').read_text());print(obj.keys());print(str(obj.get('Diffuse'))[:450])
