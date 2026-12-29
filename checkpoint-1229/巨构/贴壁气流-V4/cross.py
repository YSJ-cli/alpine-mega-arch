import bpy as b, math, sys,json,time
from pathlib import Path
from mathutils import Vector
P=Path(__file__).resolve().parent
s=b.context.scene;D=b.data
shots=[
 ('flank',(-495,-213,294),(23,-74,234),43),
 ('cross',(-404,-150,1314),(0,-42,290),36),
 ('arch',(-666,-356,508),(-345,-24,362),34),
 ('waist',(268,-487,291),(35,-30,238),39),
 ('crown',(-165,-378,621),(8,-22,399),36),
 ('wide',(-491,-741,1142),(4,-34,249),26),
 ('table',(426,-358,488),(17,-45,92),35),
]
# No changes are saved to the input file. Render clean static plates with depth.
s.timeline_markers.clear()
s.render.engine='CYCLES'; 
s.render.use_compositing=False;s.render.use_sequencer=False
cam=D.objects.new('V4 · review', D.cameras.new('V4 · review'))
s.collection.objects.link(cam);s.camera=cam;cam.data.clip_end=60000.;cam.data.clip_start=.3
for c in D.collections:
 if c.name.startswith(('SL_AIR_01','R18 / Atmosphere','R18 / Aircraft Turbulence','R20 / Blizzard','R20 / Pelting','R22 / Pelting','R21 / Storyboard Pelting','96 / Atmospheric particles','24  /  Orographic','26  /  Advected')):c.hide_render=True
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
prefs=b.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX'
prefs.refresh_devices()
for d in prefs.devices:
 d.use=d.type=='OPTIX'
 print('device',d.name,d.type,d.use,flush=True)
c.device='CPU';s.render.threads_mode='FIXED';s.render.threads=4;c.samples=5;s.cycles.use_denoising=True
print('World',[(n.name,n.type) for n in s.world.node_tree.nodes][:24],flush=True)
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


