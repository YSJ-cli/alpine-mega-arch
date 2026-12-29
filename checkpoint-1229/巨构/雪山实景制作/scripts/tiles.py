from core import *
from PIL import Image
p=D/'拼接';p.mkdir(exist_ok=True)
tiles={}
for src in sorted((D.parent/'雪山验收'/'来图原件').glob('*basecolor.webp')):
 im=Image.open(src);assert im.size==(1024,1024) and im.mode=='RGB'
 a=np.array(im,dtype='f');l=a@np.array([.299,.587,.114]);r=[]
 for x in [l,l.T]:
  border=np.abs(x[:,-1]-x[:,0]).mean();mid=np.abs(np.diff(x,axis=1)).mean(0)
  r.append(round(float(border/np.median(mid)),3))
 b=np.tile(a,(3,3,1)).astype(np.uint8);t=Image.fromarray(b);t.save(p/(src.stem+'_3x3.png'))
 t.resize((900,900),Image.Resampling.LANCZOS).save(p/(src.stem+'.jpg'),quality=93)
 ar=np.array(t.resize((256,256)),float).mean(2)
 print(src.name,'seam',r,'sRGB',a.mean((0,1)),'std',l.std(),'levels',np.percentile(l,[5,50,95]),'repeat',np.corrcoef(ar[:,:-85].ravel(),ar[:,85:].ravel())[0,1])
 tiles[src.name]=dict(sha256=sha(src),size=src.stat().st_size,edge=r,mean=a.mean((0,1)).tolist(),std=float(l.std()))
save(G/'tiles.json',tiles)
progress('313 和 420 调整后的同机位两色图已就绪，见 对照/313_遮罩.jpg 和 对照/420_遮罩.jpg。近坡与低脊抬升数据已生成，见 data/guard.json。三张新来图的 3×3 在 拼接/，原件未动。')
