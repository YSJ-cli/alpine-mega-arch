from review import *
import review as rev
results=[]
old=factor
for k,st,num,name in shots:
 camera(k)
 im0=buf.read(size=96*rev.count)
 co=np.frombuffer(im0,'f').reshape(-1,24)
 ids=[int(x*len(items))for x in co[:,16]]
 for f in (713,752,800):
  tau=np.zeros((len(items),h,w),'f')
  rev.count=1
  for inst,idx in zip(co,ids):
   buf.write(inst.tobytes())
   draw(f)
   tau[idx]=alpha()
  ref=np.asarray(Image.open(V/('mask-%s-%04d.jpg'%(k,f))).convert("L"))/255.
  results.append((k,f,ref.mean(),tau))
np.save(P/'separate',np.stack([x[-1] for x in results]).astype('f2'))
np.save(P/'refmean',np.array([x[2] for x in results]))
print('no.  arch waist flank crown table cross wide')
S=np.array([np.mean(1.-np.exp(-a),axis=(1,2))for k,f,r,a in results]).reshape(7,3,-1).mean(1)
for i,e in enumerate(items):
 print(e['no'],*(int(round(x*1e4))for x in S[:,i]))
