import bpy as b,sys,math,time,json
import numpy as np
from pathlib import Path
P=Path(__file__).resolve().parent
s=b.context.scene;D=b.data;dg=b.context.evaluated_depsgraph_get()
c=D.collections['SL_AIR_04 | 横风 · 沿壁飞雪'];items=sorted(c.all_objects,key=lambda v:v['编号'])
dest=P/'samples';dest.mkdir(exist_ok=True);start=time.time()
args=sys.argv[sys.argv.index('--')+1:];f0=int(args[0]);f1=int(args[1])
n=sum(len(o.data.vertices) for o in items)
xyz=np.empty((n,3),'f');spray=np.empty(n,'f');edge=np.empty(n,'f');indices=[];ranges=[];off=0
for ob in items:
 m=ob.data;l=len(m.vertices)
 m.attributes['edge'].data.foreach_get('value',edge[off:off+l])
 tri=np.empty(len(m.loop_triangles)*3,'i');m.loop_triangles.foreach_get('vertices',tri)
 indices.append(tri+off)
 ranges.append((ob.name,off,off+l));off+=l
assert min(edge)==-1 and max(edge)==1 and np.all(edge[::2]<0)
np.concatenate(indices).tofile(dest/'elements.bin');edge.tofile(dest/'edge.bin')
(dest/'regions.json').write_text(json.dumps(ranges,ensure_ascii=False),encoding='utf8')
print('Size',n,len(items),flush=True)
for frame in range(f0,f1+1):
 s.frame_set(frame);dg.update()
 off=0
 for ob in items:
  e=ob.evaluated_get(dg);m=e.data;l=len(m.vertices)
  m.vertices.foreach_get('co',xyz[off:off+l].ravel()); xyz[off:off+l]+=np.array(ob.location,dtype='f')
  m.attributes['spray'].data.foreach_get('value',spray[off:off+l]);off+=l
 assert off==n and np.isfinite(xyz).all() and np.isfinite(spray).all()
 with (dest/('%04d.bin'%frame)).open('wb') as w:
  xyz.tofile(w);spray.tofile(w)
 if (frame-f0)%15==0:print('cache',frame, np.round(np.percentile(spray,[0,50,90,99,100]),4),'seconds',round(time.time()-start,2),flush=True)

