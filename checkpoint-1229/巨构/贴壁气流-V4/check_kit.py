import bpy as b,json,numpy as np,sys
from pathlib import Path
from mathutils import Matrix
P=Path(__file__).resolve().parent
s=b.context.scene;D=b.data
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=4;s.cycles.max_bounces=1;s.cycles.use_denoising=False
s.render.threads_mode='FIXED';s.render.threads=3;s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100;s.render.film_transparent=True
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
root=D.collections['SL_AIR_04 | 横风 · 沿壁飞雪']
assert len(root.all_objects)==69
cam=D.objects.new('test',D.cameras.new('review'));s.collection.objects.link(cam);s.camera=cam
cam.data.clip_end=1e4
s.frame_set(752)
dg=b.context.evaluated_depsgraph_get();dg.update();info=[]
for o in sorted(root.all_objects,key=lambda o:o['编号']):
 m=o.evaluated_get(dg).data
 n=len(m.vertices)
 met=np.empty((n,3),'f')
 m.attributes['air_motion'].data.foreach_get('vector',met.ravel())
 assert np.ptp(met[:,1])==0 and met[0,1]==o['基速 m/s']
 info.append(met[:,0])
np.concatenate(info).tofile(P/'samples'/'dist.bin')
for name in ('flank','arch','waist'):
 data=json.loads((P/(name+'.json')).read_text())
 cam.matrix_world=Matrix(data['matrix']);cam.data.lens=data['lens'];cam.data.sensor_width=36
 b.context.view_layer.update()
 s.render.filepath=str(P/('cycles-'+name+'.png'))
 b.ops.render.render(write_still=True)
 print(name,'rendered',flush=True)

