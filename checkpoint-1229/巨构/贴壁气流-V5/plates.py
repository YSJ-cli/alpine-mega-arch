import bpy as b, math, sys,json,time
from pathlib import Path
from mathutils import Vector
P=Path(__file__).resolve().parent
s=b.context.scene;D=b.data
shots=[
 ('explorer',(-1236.56,-655.15,407.16),(-1233.10,-652.80,407.19),39),
 ('camp',(-1232.8,-666.9,409.85),(-1240.6,-653.55,407.34),25),
 ('convoy',(-400.3,-19.65,105.19),(-385.,-15.30,104.25),39),
 ('basin',(-761.,-444.,137.),(-275.,-370.,-39.),39),
]
if '--' in sys.argv:shots=[s for s in shots if s[0] in sys.argv[sys.argv.index('--')+1:]]
# No changes are saved to the input file. Render clean static plates with depth.
s.timeline_markers.clear()
s.render.engine='CYCLES'; 
s.render.use_compositing=False;s.render.use_sequencer=False
cam=D.objects.new('V5 · review', D.cameras.new('V5 · review'))
s.collection.objects.link(cam);s.camera=cam;cam.data.clip_end=60000.;cam.data.clip_start=.3
for c in D.collections:
 if c.name.startswith(('SL_AIR_0','R18 / Atmosphere','R18 / Aircraft Turbulence','R20 / Blizzard','R20 / Pelting','R22 / Pelting','R21 / Storyboard Pelting','96 / Atmospheric particles','24  /  Orographic','26  /  Advected')):c.hide_render=True
for o in s.objects:
 if o.type=='VOLUME' or o.name.startswith(('实装雪场','Snow streak','Snow flurries','R8 /','R22.3 / S01 Body','R22 / Pelting','R21 / Pelting','R20 / Pelting')): o.hide_render=True
 if o.type=='MESH' and not o.hide_render and o.active_material and o.active_material.node_tree:
  N=o.active_material.node_tree.nodes
  if any(n.type=='OUTPUT_MATERIAL' and n.inputs['Volume'].is_linked and not n.inputs['Surface'].is_linked for n in N):o.hide_render=True
c=s.cycles; c.samples=12;c.use_denoising=True;c.use_adaptive_sampling=True;c.adaptive_threshold=.09
c.max_bounces=3;c.diffuse_bounces=1;c.glossy_bounces=1;c.transparent_max_bounces=6;c.volume_bounces=0
s.render.resolution_x=1600;s.render.resolution_y=900;s.render.resolution_percentage=100
s.render.use_motion_blur=False;s.render.film_transparent=False;s.render.use_persistent_data=True;s.render.use_border=False
s.render.use_simplify=True;s.render.simplify_subdivision_render=1
s.render.image_settings.media_type='MULTI_LAYER_IMAGE';s.render.image_settings.color_depth='32';s.render.image_settings.exr_codec='ZIP'
for l in s.view_layers:l.use_pass_z=True;l.use=(l==b.context.view_layer)
c.device='CPU';s.render.threads_mode='FIXED';s.render.threads=5;c.samples=5;s.cycles.use_denoising=True
s.render.use_persistent_data=True
import numpy as np
from mathutils.bvhtree import BVHTree
if not (P/'cloud.npy').exists():
 for nam,filename in [('Stratocumulus · opaque multiple scatter core','cloud'),('Snow range  /  42 km','ridge'),('R21 / OTS Sastrugi Ridge','lip'),('Traverse / wind cornice','campbase'),('East cut','east'),('Northern abutment','north'),('Foreground nunatak · cornice','crag')]:
  o=D.objects[nam];me=o.data
  a=np.empty((len(me.vertices),3),'f');me.vertices.foreach_get('co',a.ravel())
  m=np.asarray(o.matrix_world);a=(a@m[:3,:3].T+m[:3,3]).astype('f')
  np.save(P/filename,a)
  print(nam,me.materials.keys()[:3],a.shape,'limits',a.min(0),a.max(0),flush=True)
 def getSurface(k,xx,yy):
  ob=D.objects[k];g=b.context.evaluated_depsgraph_get()
  tree=BVHTree.FromObject(ob,g)
  v=ob.matrix_world.inverted()
  hit=lambda x,y:tree.ray_cast(v@Vector((x,y,2000.)),Vector((0,0,-1)),5000)[0]
  return np.array([[float((ob.matrix_world@r).z)if (r:=hit(x,y)) is not None else -3000 for x in xx]for y in yy],dtype='f')
 for k,n in [('Stratocumulus · opaque multiple scatter core','sea'),('Snow range  /  42 km','rock')]:
  grid=np.arange(-1740,1741,10)
  np.save(P/n,getSurface(k,grid,grid))
  print('sampled',k,flush=True)
 grid=[np.arange(-1258,-1223,.125),np.arange(-672,-638,.125)]
 tops=np.maximum(*[getSurface(k,*grid) for k in ['Traverse / wind cornice','R21 / OTS Sastrugi Ridge']])
 np.save(P/'campground',tops)
 print('camp heights',tops.min(),tops.max(),flush=True)
for label,eye,target,lens in shots:
 if (P/(label+'.exr')).exists():continue
 cam.location=eye;cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
 cam.data.lens=lens;cam.data.sensor_width=36
 b.context.view_layer.update()
 s.render.filepath=str(P/(label+'.exr'))
 print('START',label,s.camera.name,flush=True)
 (P/(label+'.json')).write_text(json.dumps(dict(matrix=[list(x) for x in cam.matrix_world],lens=lens,sensor=36,eye=eye,aim=target)))
 b.ops.render.render(write_still=True)
 s.render.image_settings.media_type='IMAGE';s.render.image_settings.file_format='PNG';s.render.image_settings.color_depth='8'
 D.images['Render Result'].save_render(str(P/(label+'.png')),scene=s)
 s.render.image_settings.media_type='MULTI_LAYER_IMAGE';s.render.image_settings.color_depth='32'
 print('OK',label,flush=True)


