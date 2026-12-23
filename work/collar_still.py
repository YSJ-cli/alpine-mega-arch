"""Single-camera, single-frame weather study. Open the packed daylight blend as input."""
from pathlib import Path
import sys,time,os,bpy
work=Path(__file__).resolve().parent;root=work.parent;sys.path[:0]=[str(work),str(root)]
from pathlight import set_quality,S
from assembly import build_parts,M,V
from frost_finish import aged_steel,crust,chips
import gust
tag=sys.argv[sys.argv.index('--')+1]
preview=tag.startswith('draft')
start=time.time()
S.frame_set(360)
if 'Suspended ice' not in bpy.data.materials:
 aged_steel();crust();chips();gust.plumes();gust.ice();build_parts()
 bpy.ops.file.pack_all()
 for vol in bpy.data.volumes:
  if vol.users:print('FIELD',vol.name,bool(vol.packed_file),flush=True)
set_quality('test' if preview else 'still')
S.frame_set(360);S.frame_start=360;S.frame_end=360;S.frame_set(360)
r=S.render;c=S.cycles;assert S.camera.data.lens==100
for ob in S.objects:
 if ob.type in ('MESH','CURVE','VOLUME') and not any(col.name.startswith('23  /') for col in ob.users_collection):ob.cycles.use_motion_blur=False
r.use_motion_blur=True;r.motion_blur_shutter=.335;r.motion_blur_position='CENTER'
r.resolution_x=1120 if preview else 1920;r.resolution_y=630 if preview else 1080
r.image_settings.color_depth='8' if preview else '16'
if preview:
 c.samples=14;c.adaptive_min_samples=7;c.adaptive_threshold=.066
else:
 c.samples=256;c.adaptive_min_samples=36;c.adaptive_threshold=.016
r.use_persistent_data=False
S.view_settings.exposure=-.115
folder=work/'wind';folder.mkdir(parents=True,exist_ok=True)
r.filepath=str(folder/(tag+'.png'))
bpy.context.preferences.filepaths.save_version=0
if '--pack' in sys.argv:bpy.ops.wm.save_as_mainfile(filepath=str(folder/(tag+'.blend')),compress=True)
print('CAMERA',S.camera.name,S.frame_current,'SETUP',round(time.time()-start,2),'SAMPLES',c.samples,flush=True)
bpy.ops.render.render(write_still=True)
print('OK',tag,'TIME',round(time.time()-start,2),flush=True)
