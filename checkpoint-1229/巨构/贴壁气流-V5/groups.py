from review import *
import review as rev
ref=[];out=[]
for k,st,num,name in shots:
 if not (platepath(k)/(k+'.exr')).exists():continue
 camera(k);co=np.frombuffer(buf.read(size=96*rev.count),'f').reshape(-1,24)
 groups=np.array([items[int(x*len(items))]['group']for x in co[:,16]])
 ws=[]
 for f in ((713,752,800)if platepath(k)==V else (st+13,st+42,st+76,st+114)):
  arr=np.zeros((len(part),h,w),'f')
  for g in np.unique(groups):
   sub=co[groups==g];rev.count=len(sub);buf.write(sub.tobytes());draw(f);arr[g]=alpha()
  ws.append(arr.mean(axis=(1,2)))
  if platepath(k)==V:
   r=np.asarray(Image.open(V/('mask-%s-%04d.jpg'%(k,f))).convert("L"))/255.
   ref.append(r.mean());out.append(arr)
 print(k,*(round(x*10000) for x in np.mean(ws,axis=0)))
np.save(P/'groupOpt',np.stack(out).astype('f'))
np.save(P/'refmean',np.array(ref))

