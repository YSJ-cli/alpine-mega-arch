from PIL import Image,ImageOps
import numpy as np,cv2,sys
for path in sys.argv[1:]:
 a=Image.open(path).convert('RGB')
 print(path,a.size)
 r,g,b=np.float32(a).transpose(2,0,1)
 red=((r>g*1.4+15)&(r>b*1.4+10)&(r>130)).astype('uint8')
 for c in cv2.findContours(red,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]:
  if max(cv2.boundingRect(c)[2:])>22: print('red',cv2.approxPolyDP(c,6,False).reshape(-1,2).tolist()[:16])
 w=90;h=int(w*.44*a.height/a.width)
 a=ImageOps.autocontrast(a.convert('L').resize((w,h)),cutoff=0.7)
 v=cv2.resize(red,(w,h),interpolation=cv2.INTER_AREA)
 red=cv2.resize(cv2.dilate(red,np.ones((7,7),'uint8')),(w,h),interpolation=cv2.INTER_AREA)
 for y in range(h):print(''.join('R' if red[y,x] else ' .-:~=/+x#%&@'[min(12,a.getpixel((x,y))//20)] for x in range(w)))
