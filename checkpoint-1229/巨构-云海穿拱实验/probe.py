import bpy as b, math, os
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
p=Path(__file__).parent
s=b.context.scene
print('READ',s.name,s.render.engine,s.frame_current,len(s.objects),len(b.data.scenes),s.render.use_compositing,flush=True)
s.frame_set(1006);b.context.view_layer.update()
cam=s.camera
print('CAM',cam.name,cam.matrix_world,cam.data.lens,cam.data.sensor_width,cam.data.clip_end,cam.data.dof.use_dof,flush=True)
print('PARAMS',s.view_settings.view_transform,s.view_settings.look,s.view_settings.exposure,s.cycles.max_bounces,s.cycles.volume_bounces,s.cycles.volume_step_rate,s.render.use_motion_blur,s.render.fps,s.render.resolution_x,s.render.resolution_y, s.world.name,flush=True)
print('MARKERS',[(m.name,m.frame,m.camera and m.camera.name) for m in s.timeline_markers],flush=True)
print('IMAGES',[(i.name,len(i.packed_files)) for i in b.data.images if i.source=='FILE'],flush=True)
def fmt(v):return ','.join('%.2f'%q for q in v)
with (p/'objects.tsv').open('w',encoding='utf8') as f:
 for o in s.objects:
  if o.type not in ('MESH','VOLUME','LIGHT','CURVE','EMPTY'):continue
  verts=[o.matrix_world @ Vector(c) for c in o.bound_box]
  pts=[world_to_camera_view(s,cam,v) for v in verts]
  box=[min(a) for a in zip(*pts)]+[max(a) for a in zip(*pts)]
  print('H' if o.hide_render else 'V',o.type,o.name,fmt(o.matrix_world.translation),fmt(o.dimensions),fmt(o.rotation_euler),fmt(box),o.active_material and o.active_material.name,','.join(c.name for c in o.users_collection),len(getattr(o.data,'vertices',[])),','.join(m.name for m in o.modifiers),sep='\t',file=f)
def graph(tree,out):
 if not tree:return
 with (p/out).open('w',encoding='utf8') as f:
  for n in tree.nodes:
   print(n.name, n.label, n.type, [(k,getattr(n,k)) for k in ['operation','blend_type','distribution','attribute_name'] if hasattr(n,k)],file=f)
   for j,i in enumerate(n.inputs):
    if i.is_linked: print('  ',j,i.name,'<',i.links[0].from_node.name,i.links[0].from_socket.name,file=f)
    elif i.enabled and hasattr(i,'default_value'):
     v=i.default_value
     print('  ',j,i.name,fmt(v) if hasattr(v,'__len__') and not isinstance(v,str) else v,file=f)
graph(s.world.node_tree,'world.txt')
graph(s.objects['Stratocumulus · opaque multiple scatter core'].active_material.node_tree,'core.txt')
graph(getattr(s,'compositing_node_group',None),'comp.txt')
print('DONE',flush=True)

# Keep one copy resident for the next operation during look development.
import time, runpy, traceback, ctypes
class MEM(ctypes.Structure):
 _fields_=[('size',ctypes.c_uint32),('pct',ctypes.c_uint32)]+[(k,ctypes.c_uint64) for k in 'abcdefg']
def avail():
 x=MEM();x.size=ctypes.sizeof(x);ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(x))
 return x.b/2**30
if (p/'hold').exists():
 for _ in range(1100):
  if not (p/'hold').exists():break
  q=p/'go'
  if q.exists():
   name=q.read_text(encoding='utf8').strip();q.unlink()
   print('BEGIN',name,avail(),flush=True)
   try:runpy.run_path(str(p/name),run_name="__main__")
   except Exception:traceback.print_exc()
   print('END',name,avail(),flush=True)
  time.sleep(1)
