import bpy,sys,os,time,json,hashlib,runpy
from pathlib import Path
r=Path(__file__).parent
s=bpy.context.scene
args=sys.argv[sys.argv.index('--')+1:];device=args[0];width,samples=int(args[1]),int(args[2]);tag=args[3];frames=list(map(int,args[4].split(',')))
runpy.run_path(str(r/'detail.py'))['check']()
for n in ['S02  /  艾格峰 · 北壁','S02  /  北侧前坡']:
 ob=s.objects[n];print('REOPEN',n,len(ob.data.vertices),len(ob.data.polygons),ob.visible_get(),ob.hide_render,ob.active_material.name,flush=True);assert ob.visible_get() and not ob.hide_render
low=s.objects['09 / 西侧低脊 · 薄雪与裸岩']
assert runpy.run_path(str(r/'art.py'))['verify'](low.active_material)==2
assert len(low.data.vertices)==817848 and not bpy.data.libraries
for ff in [210,240,241,313,474,600,601,1632,1633,1723,2082,2083]:
 s.frame_set(ff);assert low.hide_render==low.hide_viewport==(not (241<=ff<=600 or 1633<=ff<=2082))
import numpy as np
at=s.objects['Traverse / wind cornice'].data.attributes['S02_snow'];ar=np.empty(len(at.data),'f');at.data.foreach_get('value',ar);assert np.array_equal(ar,np.load(r/'high09.npy').ravel())
assert abs(s.render.motion_blur_shutter-.21)<.0001
s.frame_set(210);print('VERIFIED09',len(low.data.vertices),flush=True)

c=s.cycles;cfg=s.render
if device!='CPU':
 p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type=device;p.refresh_devices()
 for d in p.devices:d.use=d.type in (device,'CPU')
 assert any(d.use and d.type==device for d in p.devices);print('devices',[(d.type,d.name) for d in p.devices if d.use],flush=True);c.device='GPU'
else:c.device='CPU'
cfg.threads_mode='FIXED';cfg.threads=os.cpu_count();cfg.engine='CYCLES';cfg.resolution_percentage=100;cfg.resolution_x=width;cfg.resolution_y=width*9//16;cfg.use_border=False;cfg.use_sequencer=False;cfg.use_persistent_data=False
c.samples=samples;c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_use_gpu=False;cfg.compositor_device='CPU';c.use_light_tree=False;c.max_bounces=4;c.diffuse_bounces=1;c.glossy_bounces=2;c.volume_bounces=0;c.use_auto_tile=True;c.tile_size=1024
cfg.image_settings.file_format='JPEG';cfg.image_settings.color_mode='RGB';cfg.image_settings.quality=94;cfg.use_file_extension=True
s.world.cycles.sampling_method='MANUAL';s.world.cycles.sample_map_resolution=128
c.volume_step_rate=1.8;c.volume_max_steps=320;c.use_adaptive_sampling=False
for f in frames:
 if (r/(tag+'_'+str(f)+'.json')).exists():continue
 cfg.resolution_x=width if f!=474 else min(width,1920);cfg.resolution_y=cfg.resolution_x*9//16
 cfg.image_settings.quality=94
 if f==474:cfg.motion_blur_shutter=.045
 else:cfg.motion_blur_shutter=.21
 s.frame_set(f); print('Render09',s.camera.name,s.frame_current,cfg.use_motion_blur,s.view_settings.exposure,flush=True);assert s.camera.name.startswith('S02')
 fpath=r/(tag+'_'+str(f)+'.jpg');cfg.filepath=str(fpath);t=time.time();assert 'FINISHED' in bpy.ops.render.render(write_still=True)
 for quality in [91,88,83,78]:
  if fpath.stat().st_size<995000:break
  cfg.image_settings.quality=quality;bpy.data.images['Render Result'].save_render(str(fpath),scene=s)
 info=dict(file=fpath.name,frame=f,seconds=round(time.time()-t,2),source=bpy.data.filepath,threads=cfg.threads,device=device,shutter=cfg.motion_blur_shutter,samples=c.samples,width=cfg.resolution_x,height=cfg.resolution_y,camera=s.camera.name,bytes=fpath.stat().st_size,sha256=hashlib.sha256(fpath.read_bytes()).hexdigest());print('SAVED',info,flush=True);(r/(tag+'_'+str(f)+'.json')).write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf8')



