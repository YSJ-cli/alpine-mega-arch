import bpy,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from core import *
if (D/'暂停.txt').exists():raise SystemExit('本组已暂停。')
s=bpy.context.scene
full='all' in sys.argv
layer=['near','low']+(['far',*sides] if full else [])
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene
with bpy.data.libraries.load(str(SRC),link=False) as (source,target):
 target.objects=[names[k] for k in layer]+[cam,'S02B | world registration',cloud]
for o in target.objects:s.collection.objects.link(o)
r=s.render;r.engine='CYCLES';r.resolution_x=1280;r.resolution_y=720;r.resolution_percentage=100
r.threads_mode='FIXED';r.threads=5;r.use_motion_blur=False;r.image_settings.file_format='PNG';r.image_settings.color_mode='RGB'
s.cycles.device='CPU';s.cycles.samples=2;s.cycles.use_denoising=False;s.cycles.max_bounces=0;s.cycles.use_persistent_data if False else None
s.camera=s.objects[cam];s.view_settings.view_transform='Standard';s.view_settings.look='None';s.world=bpy.data.worlds.new('blank');s.world.color=(.10,.14,.19)
s.frame_set(313);s.objects[cloud].data.materials.clear()
blank=bpy.data.materials.new('exclusion');blank.use_nodes=True
t=blank.node_tree;n=t.nodes.new('ShaderNodeEmission');n.inputs[0].default_value=(.10,.14,.19,1)
t.links.new(n.outputs[0],next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL').inputs[0]);s.objects[cloud].data.materials.append(blank)
for k in layer:
 o=s.objects[names[k]];m=o.data;mt=o.active_material.copy();m.materials[0]=mt;t=mt.node_tree
 a=m.attributes.new('SL10_cover','FLOAT','POINT');a.data.foreach_set('value',np.load(G/(k+'_cover.npy')).ravel())
 if full:
  arr=np.load(G/(k+'_pack.npz'))['delta'].ravel()
  if arr.any():
   v=np.empty((len(arr),3),'f');m.vertices.foreach_get('co',v.ravel());v[:,2]+=arr;np.save(G/(k+'_testv.npy'),v)
 n=next(n for n in t.nodes if n.label=='雪线');f=n.inputs[0].links[0].from_socket
 attr=t.nodes.new('ShaderNodeAttribute');attr.attribute_name='SL10_cover';sel=t.nodes.new('ShaderNodeMixRGB')
 t.links.new(f,sel.inputs[1]);t.links.new(attr.outputs['Fac'],sel.inputs[2]);sel.label='compare'
 edge=t.nodes.new('ShaderNodeMath');edge.operation='GREATER_THAN';edge.inputs[1].default_value=.5;t.links.new(sel.outputs[0],edge.inputs[0])
 emit=t.nodes.new('ShaderNodeEmission');mix=t.nodes.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(.013,.02,.029,1);mix.inputs[2].default_value=(.88,.925,.96,1)
 t.links.new(edge.outputs[0],mix.inputs[0]);t.links.new(mix.outputs[0],emit.inputs[0]);t.links.new(emit.outputs[0],next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
 mt.cycles.emission_sampling='NONE';m.update()
for version in ('09B','10A'):
 for k in layer:
  o=s.objects[names[k]];next(n for n in o.active_material.node_tree.nodes if n.label=='compare').inputs[0].default_value=float(version=='10A')
  if full and version=='10A' and (G/(k+'_testv.npy')).exists():o.data.vertices.foreach_set('co',np.load(G/(k+'_testv.npy')).ravel());o.data.update()
 for f in [313,420]:
  s.frame_set(f);assert np.linalg.norm(np.array(s.camera.matrix_world.translation)-np.load(A/'flight.npy')[f-241])<.02
  name=f"{version}_{f}_"+('all' if full else 'mask')
  r.filepath=str(I/(name+'.png'));log('start',name);assert 'FINISHED' in bpy.ops.render.render(write_still=True)
  save(I/(name+'.json'),dict(source=str(SRC),version=version,layers=layer,frame=f,eye=list(s.camera.matrix_world.translation),camera=cam,width=r.resolution_x,height=r.resolution_y,device='CPU',samples=2,shutter=0,seconds=time.time()))
progress('同机位两色遮罩已渲染，见原图/09B_313_'+('all' if full else 'mask')+'.png 等。云核作遮挡，底色排除区不参与统计。')
