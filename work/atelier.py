"""A single locked frame with two independent refinement passes."""
import sys,bpy,time,os
from pathlib import Path
work=Path(__file__).resolve().parent;root=work.parent;sys.path[:0]=[str(work),str(root)]
import pathlight
from assembly import *
tag=sys.argv[sys.argv.index('--')+1]
quick=tag.startswith('look')
one='form' in tag
start=time.time()
S.frame_set(440);assert S.frame_start==S.frame_end==440
if not any(g.name.startswith('33  /') for g in bpy.data.collections):
 import atelier_one;atelier_one.create()
if not any(col.name.startswith("38  /") for col in bpy.data.collections):
 import snow_sheds;snow_sheds.create()
if not one and not any(g.name.startswith('41  /') for g in bpy.data.collections):
 import atelier_two;atelier_two.create()
if not one and '42  /  Avalanche rock and snow lips' not in bpy.data.collections:
 import finishing;finishing.create()
cam=S.camera
assert cam.name.startswith('C06') and cam.data.lens==35.
pathlight.set_quality('draft' if quick else 'still')
c=S.cycles;r=S.render
w=1536 if quick else 2560
r.resolution_x=w;r.resolution_y=w*9//16
c.samples=24 if quick else 256;c.adaptive_min_samples=9 if quick else 40;c.adaptive_threshold=.053 if quick else .015
r.use_motion_blur=True;r.motion_blur_shutter=.316;r.motion_blur_position='CENTER'
r.image_settings.color_depth='8' if quick else '16'
S.view_settings.exposure=-.094 if one else -.064
r.use_persistent_data=False
bpy.context.preferences.filepaths.save_version=0
folder=work/'wind';folder.mkdir(exist_ok=True)
if '--save' in sys.argv:
 if not quick:
  S.name='雪线巨拱 · 暮色双隧'
  S['still_frame']=440;S['structure']='Lowered tied bow | 4-way stepped podium | east and west avalanche galleries'
  for screen in bpy.data.screens:
   for area in screen.areas:
    if area.type=='VIEW_3D':
     sp=area.spaces.active;sp.clip_start=.21;sp.clip_end=68000;sp.overlay.show_overlays=False
     sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_camera_zoom=3.14
     sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
  for ob in list(bpy.context.selected_objects):ob.select_set(False)
  for named in ('Aircraft ice crystals',):
   n=M[named].node_tree.nodes
   n['Math.008'].inputs[0].default_value=.464
   n['Math.003'].inputs[1].default_value=1.56
  S.render.image_settings.compression=24
  c.tile_size=3072
  c.use_auto_tile=True
 bpy.ops.file.pack_all()
 r.filepath='//Alpine_0440.png'
 bpy.ops.wm.save_as_mainfile(filepath=str(folder/(tag+'.blend')),compress=True)
r.filepath=str(folder/(tag+'.png'))
print('SHOT',S.camera.name,S.camera.location[:],S.frame_current,c.samples,(r.resolution_x,r.resolution_y),round(time.time()-start,2),flush=True)
bpy.ops.render.render(write_still=True)
print('OK',tag,'TIME',round(time.time()-start,2),flush=True)
