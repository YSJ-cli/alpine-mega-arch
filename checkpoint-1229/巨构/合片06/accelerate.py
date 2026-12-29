import bpy,sys,time,json,os,hashlib,math
from pathlib import Path
r=Path(__file__).resolve().parent
s=bpy.context.scene; c=s.cycles; cfg=s.render
args=sys.argv[sys.argv.index('--')+1:]; mode,width,ns,device,frames=args[:5];width=int(width);ns=int(ns)
out=r/mode;out.mkdir(exist_ok=True)
assert '06 · 专项' in s and len(bpy.data.scenes)==1 and not bpy.data.libraries
p=bpy.context.preferences.addons['cycles'].preferences
if device!='CPU':
 p.compute_device_type=device;p.refresh_devices()
 for d in p.devices:d.use=d.type in (device,'CPU')
 assert any(d.type==device and d.use for d in p.devices);print('DEVICES',[(x.type,x.name) for x in p.devices if x.use],os.cpu_count(),flush=True)
 c.device='GPU'
else:c.device='CPU'
kit=r/'贴壁气流_75度_可追加.blend'
name='SL_AIR_01 | 贴壁流雾'
if name not in bpy.data.collections:
 with bpy.data.libraries.load(str(kit),link=False) as (src,target):target.collections=[name]
 coll=target.collections[0];s.collection.children.link(coll);assert len(coll.all_objects)==21
 bpy.context.view_layer.update();print('APPEND',list(bpy.data.scenes.keys()),[(lib.name,lib.users,len(lib.users_id)) for lib in bpy.data.libraries],flush=True)
 for other in list(bpy.data.scenes):
  if other!=s:
   other.user_remap(s);bpy.data.scenes.remove(other)
 for lib in list(bpy.data.libraries):
  if len(lib.users_id)==0:bpy.data.libraries.remove(lib)
 assert len(bpy.data.scenes)==1 and not any(lib.users_id for lib in bpy.data.libraries)
 s['风向06']='桥轴夹角 75°，世界风雪、15处横风体积、2处接触雾、21段贴壁流雾'
 bpy.context.preferences.filepaths.save_version=0
 assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(r/'雪线巨拱_联合06_全风场.blend'),compress=True,copy=True,relative_remap=True)
print('AIR21',len(bpy.data.collections[name].all_objects),flush=True)
cfg.threads_mode='FIXED';cfg.threads=os.cpu_count();cfg.engine='CYCLES';cfg.resolution_percentage=100;cfg.resolution_x=width;cfg.resolution_y=width*9//16;cfg.use_border=False;cfg.use_sequencer=False;cfg.use_persistent_data=True
c.samples=ns;c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_use_gpu=False;cfg.compositor_device='CPU'
cfg.image_settings.file_format='JPEG';cfg.image_settings.color_mode='RGB';cfg.image_settings.quality=93;cfg.use_file_extension=True
if 'review' in args:
 wc=s.world.cycles;print('WORLD',[(k,str(getattr(wc,k))) for k in wc.bl_rna.properties.keys() if 'sampl' in k],flush=True)
 if hasattr(wc,'sampling_method'):wc.sampling_method='MANUAL'
 if hasattr(wc,'sample_map_resolution'):wc.sample_map_resolution=256
 if hasattr(wc,'sampling_map_resolution'):wc.sampling_map_resolution=256
 c.volume_step_rate=2.0;c.volume_max_steps=256;c.max_bounces=3;c.diffuse_bounces=1;c.glossy_bounces=2;c.use_light_tree=True
 c.use_adaptive_sampling=False
if 'fast' in args:
 cfg.use_motion_blur=False; c.max_bounces=2;c.diffuse_bounces=1;c.glossy_bounces=1;c.volume_bounces=0;c.use_light_tree=False
if 'light' in args:
 c.use_light_tree=False
if 'cpuopt' in args:
 cfg.use_simplify=True;cfg.simplify_subdivision_render=1;c.texture_limit_render='1024'
for f in map(int,frames.split(',')):
 width=2560 if f==1723 else 1280;cfg.resolution_x=width;cfg.resolution_y=width*9//16;c.samples=ns if width==1280 else max(1,ns-1);cfg.image_settings.quality=95 if width==1280 else 90
 file=out/('%04d.jpg'%f)
 if (out/('skip'+str(f))).exists():continue
 if file.exists() and file.stat().st_size>1000:continue
 start=time.monotonic();s.frame_set(f);bpy.context.view_layer.update();cfg.filepath=str(file)
 print('SHOT06',f,s.camera.name,width,c.samples,device,cfg.use_motion_blur,flush=True)
 assert bpy.ops.render.render(write_still=True)=={'FINISHED'}
 for q in (87,84,81,78,74,70,65,57):
  if file.stat().st_size<1000000:break
  cfg.image_settings.quality=q;bpy.data.images['Render Result'].save_render(str(file),scene=s)
 assert 0<file.stat().st_size<1000000,file.stat().st_size
 entry=dict(frame=f,file=file.name,width=width,height=cfg.resolution_y,samples=c.samples,device=device,seconds=round(time.monotonic()-start,2),blur=cfg.use_motion_blur,camera=s.camera.name,sha256=hashlib.sha256(file.read_bytes()).hexdigest()); print('SAVED06',entry,flush=True)
 with (out/'record.jsonl').open('a',encoding='utf8') as h:h.write(json.dumps(entry,ensure_ascii=False)+'\n')
print('DONE06',flush=True)
