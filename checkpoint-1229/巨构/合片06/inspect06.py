import bpy,math,json,collections,sys
from pathlib import Path
s=bpy.context.scene
p=Path(__file__).resolve().parent
D=bpy.data
sun=next(o for o in s.objects if o.type=='LIGHT' and o.data.type=='SUN' and not o.hide_render)
def store(x):
 try:return [round(v,5) for v in x]
 except:return x
with (p/'scene.txt').open('w',encoding='utf8') as file:
 def say(*a):print(*a,file=file,flush=True)
 say('scene',len(D.scenes),len(D.libraries),len(s.objects),len(D.materials),len(D.meshes),s.render.engine,s.render.fps,s.render.resolution_x,s.render.resolution_y,s.cycles.samples,s.render.use_motion_blur,s.render.motion_blur_shutter,s.cycles.max_bounces,s.cycles.transparent_max_bounces,s.cycles.use_denoising,s.render.use_compositing)
 say('lights',collections.Counter((x.hide_render,x.type, bool(x.animation_data),x.name[:9])for x in s.objects if x.type=='LIGHT').most_common(15))
 say('sun',sun.name,sun.data.name,sun.animation_data,sun.data.animation_data,sun.parent,sun.rotation_mode,sun.rotation_euler[:],sun.matrix_world.col[2].xyz[:],sun.data.angle, sun.constraints[:]);say('library',D.libraries[:]);say('missing',[(i.name,i.filepath) for i in [*D.images,*D.volumes] if i.filepath and not i.packed_file and not Path(bpy.path.abspath(i.filepath)).exists()][:30]);say('world',s.world.name,s.world.node_tree.animation_data)
 for t in [s.world.node_tree,s.compositing_node_group]:
  if not t:continue
  say('TREE',t.name,len(t.nodes));ns=list(t.nodes)
  for i,n in enumerate(ns):
   def fmt(x):return str(ns.index(x.links[0].from_node))+'.'+x.links[0].from_socket.name if x.is_linked else str(store(getattr(x,'default_value',None)))[:52]
   say(i,n.type,n.name,n.label,getattr(n,'operation',''),getattr(n,'blend_type',''),getattr(n,'sun_elevation',''),';'.join(str(j)+'='+fmt(x) for j,x in enumerate(n.inputs) if x.is_linked or x.enabled),[fmt(x) for x in n.outputs if n.type in ('VALUE','RGB','VECTOR')]);
 for f in [90,420,1249,1377,1393,1486,1498,1578,1800]:
  s.frame_set(f);bpy.context.view_layer.update();c=s.camera;say('cam',f,c.name,c.matrix_world.translation[:],c.matrix_world.col[2].xyz[:],c.data.angle_x,c.data.shift_x,c.data.shift_y,c.data.clip_end,c.data.dof.use_dof)
 say('tris',sum(len(x.polygons) for x in D.meshes));say('img',len(D.images),len(D.volumes));
 c=bpy.context.preferences.addons['cycles'].preferences;c.compute_device_type='OPTIX';c.refresh_devices();say('GPU',[(x.type,x.name)for x in c.devices])
