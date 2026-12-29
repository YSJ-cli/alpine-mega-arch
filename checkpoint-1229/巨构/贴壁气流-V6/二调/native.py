import bpy as b, sys, math,numpy as np,time
from pathlib import Path
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).parent))
from model import *
d=b.data;s=b.context.scene
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=10;s.cycles.max_bounces=6;s.cycles.use_denoising=False
s.cycles.volume_bounces=1;s.cycles.volume_step_rate=0.75
s.cycles.volume_biased=True;s.cycles.volume_max_steps=384;s.render.resolution_x=256;s.render.resolution_y=144;s.render.resolution_percentage=100
s.render.film_transparent=True;s.render.image_settings.file_format='OPEN_EXR';s.render.image_settings.color_mode='RGBA'
s.render.image_settings.color_depth='32'
mat=d.materials['SL06 · 雪雾 | 三维消光']
print('mat',[(n.type,n.name,[(i.name,i.is_linked)for i in n.inputs])for n in mat.node_tree.nodes if n.type in ['OUTPUT_MATERIAL','VOLUME_COEFFICIENTS']])
print('settings',s.cycles.transparent_max_bounces,s.cycles.max_bounces,flush=True)
cam=d.objects.new('proof',d.cameras.new('proof'));s.collection.objects.link(cam);s.camera=cam
cam.data.clip_start=.05;cam.data.clip_end=60000
ctrl=d.node_groups['SL06 · 横风积分与总控']
o=d.collections[root]
a=d.images['SL06 · 路径与弧长 | 512']
sample=np.empty(len(a.pixels),'f');a.pixels.foreach_get(sample)
ref=np.load(P/'routes.npy')
print('packed',a.packed_file is not None,np.max(abs(sample.reshape(len(items),512,4)[:,:,:3]-ref)),flush=True)
for k,f in [('flank',752),('explorer',87),('water',760),('convoy',752),('valley',797),('flank',765),('crown',800),('wide',752),('cross',800),('waist',752)]:
 data=shot(k);s.frame_set(f)
 cam.matrix_world=Matrix(data['matrix']);cam.data.lens=data['lens'];cam.data.sensor_width=36
 b.context.view_layer.update()
 print('time',ctrl.nodes['Time'].outputs[0].default_value,'frame',f,flush=True)
 s.render.filepath=str(P/('final-'+k+'-%d.exr'%f))
 b.ops.render.render(write_still=True)
 print('ok',k,flush=True)

