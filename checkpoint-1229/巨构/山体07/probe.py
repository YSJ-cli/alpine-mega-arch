import bpy,mathutils as mu, math, json, numpy as np, time, traceback, os
from pathlib import Path
from mathutils import Vector as V
r=Path(__file__).parent
s=bpy.context.scene
def vec(p):return [round(t,5) for t in p]
def getcam(f):
 s.frame_set(f);cam=s.camera; m=cam.matrix_world;d=m.to_quaternion(); fr=cam.data.view_frame(scene=s)
 return dict(f=f,n=cam.name,p=vec(m.translation),d=vec(d@V((0,0,-1))),lens=cam.data.lens,frame=[vec((d@p).normalized()) for p in fr],focus=cam.data.dof.focus_distance,dof=cam.data.dof.use_dof,far=cam.data.clip_end)
cams=[getcam(f) for f in [1,37,90,144,180,181,193,228,240,210]]
(r/'cam.json').write_text(json.dumps(cams,ensure_ascii=False),encoding='utf8'); print(cams[2],cams[-1],flush=True)
objs=[o for o in s.objects if o.type=='MESH' and o.active_material and o.active_material.name.startswith('SL06 / 雪槽')]
with (r/'geo.txt').open('w',encoding='utf8') as f:
 for o in s.objects:
  if o.type in ('CAMERA','EMPTY') or any(t in o.name.lower() for t in ['hood','兜帽','parka','tower','survey','sastrugi','person','observer','head','头部','visor','deck','bridge','拱肋']):print(o.type,o.name,vec(o.matrix_world.translation),vec(o.dimensions),file=f)
for o in objs:print(o.name,vec(o.matrix_world.translation),vec(o.dimensions),flush=True)
o=s.objects['Snow range  /  42 km'];me=o.data;co=np.empty((len(me.vertices),3),np.float32);me.vertices.foreach_get('co',co.ravel());co+=vec(o.matrix_world.translation);co=co.reshape(1007,1007,3);np.save(r/'xyz.npy',co);print(co[0,0],co[0,1],co[1,0],co[-1,-1],flush=True)
with (r/'mat.txt').open('w',encoding='utf8') as f:
 for n in o.active_material.node_tree.nodes:
  print(n.name,n.label,getattr(n,'operation',''),getattr(n,'blend_type',''),[(a.name,a.links[0].from_node.name+'/'+a.links[0].from_socket.name if a.is_linked else (str(a.default_value) if not hasattr(getattr(a,'default_value',0),'__len__') else vec(a.default_value)) if hasattr(a,'default_value') else '-') for a in n.inputs if a.enabled],file=f)
print('mat ready',flush=True)
from mathutils.bvhtree import BVHTree
dg=bpy.context.evaluated_depsgraph_get();trees=[(ob,BVHTree.FromObject(ob,dg)) for ob in objs]
def ray(c,u,v):
 p=V(c['p']);a,b,k,d=map(V,c['frame']);direction=(d+u*(a-d)+v*(k-d)).normalized();ret=[]
 for ob,t in trees:
  shift=ob.matrix_world.translation;pt,no,i,dist=t.ray_cast(p-shift,direction)
  if pt is not None:ret.append((dist,ob.name,vec(pt+shift),vec(no),i))
 return min(ret) if ret else None
hits={}
for c in cams:
 hits[c['f']]=[[round((x+.5)/64,4),round((y+.5)/36,4),ray(c,(x+.5)/64,(y+.5)/36)] for y in range(36) for x in range(64)]
(r/'hits.json').write_text(json.dumps(hits,ensure_ascii=False),encoding='utf8');print('hits ready',flush=True)
for _ in range(1800):
 t=r/'cmd.py'
 if t.exists():
  time.sleep(.12); task=t.read_text(encoding='utf-8-sig');t.unlink()
  if task.strip()=='quit':break
  try:exec(compile(task,'cmd.py','exec'),globals())
  except:traceback.print_exc()
  print('DONE task',flush=True)
 time.sleep(.5)
