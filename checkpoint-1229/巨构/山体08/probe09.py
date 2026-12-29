import bpy,numpy as np,math,json,sys
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from pathlib import Path
r=Path(__file__).parent
with bpy.data.libraries.load(str(r/'雪线巨拱_联合08B_雪山.blend'),link=False) as (src,trg):
 trg.objects=[n for n in src.objects if n in ['S02B | 舱内参考 · 停渲','S02B | world registration','Traverse / wind cornice','Snow range  /  42 km','Stratocumulus · opaque multiple scatter core','East cut','Foreground nunatak · cornice','Northern abutment','Overcut cornice']]
s=bpy.context.scene;obs=trg.objects
for o in obs:
 if o:s.collection.objects.link(o)
s.render.resolution_x=2560;s.render.resolution_y=1440;s.frame_set(313);dg=bpy.context.evaluated_depsgraph_get();trees=[]
for ob in obs:
 if ob.type=='MESH' and not ob.hide_render:trees.append((ob,BVHTree.FromObject(ob,dg)))
cam=s.objects['S02B | 舱内参考 · 停渲'];m=cam.matrix_world;p=m.translation;q=m.to_quaternion();a,b,k,d=cam.data.view_frame(scene=s)
print('eye',list(p),'grid',list(q@d),list(q@(a-d)),list(q@(k-d)))
np.save(r/'view313.npy',np.array([list(v) for v in (p,q@d,q@(a-d),q@(k-d))]));assert (p-V((-2132.873,-1177.704,499.697))).length<.02
for box,xx,yy in [('LOW',[.025,.08,.14,.21,.29,.34],[.66,.73,.83,.93,.99]),('HIGH',[.245,.31,.38],[.405,.475,.545,.625])]:
 for y in yy:
  for x in xx:
   vec=(q@(d+x*(a-d)+y*(k-d))).normalized();hits=[]
   for ob,t in trees:
    shift=ob.matrix_world.translation;co,no,i,l=t.ray_cast(p-shift,vec)
    if co is None:continue
    pos=co+shift;att=ob.data.attributes.get('S02_snow');v=ob.data.polygons[i].vertices[0];snow=round(att.data[v].value,2) if att else -1
    hits.append((round(l,1),'C' if ob.name.startswith('Stratocum') else ob.name[:2],tuple(round(j) for j in pos),snow))
   print(box,x,y,sorted(hits)[:2])
