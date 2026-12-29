import bpy,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from core import *
if (G/'probe.json').exists() and 'rerun' not in sys.argv:
 log('checked previously');bpy.ops.wm.quit_blender();sys.exit(0)
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
with bpy.data.libraries.load(str(SRC),link=False) as (source,target):
 save(G/'inventory.json',{k:list(getattr(source,k)) for k in ['objects','collections','materials','cameras']})
 target.objects=[names[k] for k in [*sides,'camp','low','near']]+[cam,'S02B | world registration',cloud]
for o in target.objects:s.collection.objects.link(o)
s.render.resolution_x=1024;s.render.resolution_y=576;s.frame_set(313);dg=bpy.context.evaluated_depsgraph_get()
for k in [*sides,'camp','low','near']:
 o=s.objects[names[k]];m=o.data;v=world(o);idx=np.empty(len(m.loops),'i');m.loops.foreach_get('vertex_index',idx);attr=field(m,'S02_snow') if 'S02_snow' in m.attributes else np.ones(len(v),'f')
 log(k,o.name,o.active_material.name,len(v),len(m.polygons),idx[:12],v.min(0),v.max(0),list(o.location),o.hide_render)
 if k in sides+['camp']:
  np.savez(G/(k+'_base.npz'),xyz=v,attr=attr,idx=idx[:16])
 else:
  q,r=grids(k);log('grid delta',k,np.max(abs(v-q.reshape(-1,3))),np.max(abs(r.ravel()-attr)))
c=s.objects[cam];trees={}
for k in ['near','low','cloud','camp']:
 o=s.objects[names[k] if k in names else cloud];trees[k]=(o,BVHTree.FromObject(o,dg))
report={}
for f in [313,420,474,418,422,472,476]:
 s.frame_set(f);p=c.matrix_world.translation;q=c.matrix_world.to_quaternion();a,b,h,d=c.data.view_frame(scene=s)
 log(f,list(p),c.data.lens)
 assert np.linalg.norm(np.array(p)-np.load(A/'flight.npy')[f-241])<.02
 mat=np.array([list(v) for v in (p,q@d,q@(a-d),q@(h-d))]);np.save(G/f'view{f}.npy',mat)
 rec=[];table=[];mask=[]
 for iy in range(45):
  line=''
  for ix in range(80):
   x=(ix+.5)/80;y=(iy+.5)/45;direction=(q@(d+x*(a-d)+y*(h-d))).normalized();hits=[]
   for key,(o,t) in trees.items():
    shift=o.matrix_world.translation;co,no,i,dist=t.ray_cast(p-shift,direction)
    if co is not None:hits.append((round(dist,3),key,*[round(a,3) for a in co+shift],round(no.z,3)))
   hits.sort();line+=hits[0][1][0] if hits else '.'
   if hits:
    rec.append([x,y,*hits[0]])
    if .04<=x<=.233 and .71<=y<.94:mask.append(hits[0][1])
  table.append(line)
 report[f]=dict(grid=table,lower={k:mask.count(k) for k in trees},rays=rec)
 log('lower',report[f]['lower'])
save(G/'probe.json',report)
progress('09B 网格与云海投射检查完成。313 左下抽样首命中 '+str(report[313]['lower'])+'。逐点坐标见 data/probe.json。')
