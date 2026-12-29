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
 for d in p.devices:d.use=d.type==device
 assert any(d.use for d in p.devices)
 c.device='GPU'
else:c.device='CPU'
cfg.threads_mode='FIXED';cfg.threads=10;cfg.engine='CYCLES';cfg.resolution_percentage=100;cfg.resolution_x=width;cfg.resolution_y=width*9//16;cfg.use_border=False;cfg.use_sequencer=False;cfg.use_persistent_data=True
c.samples=ns;c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_use_gpu=False;cfg.compositor_device='CPU'
cfg.image_settings.file_format='JPEG';cfg.image_settings.color_mode='RGB';cfg.image_settings.quality=96;cfg.use_file_extension=True
if 'fast' in args:
 cfg.use_motion_blur=False; c.max_bounces=2;c.diffuse_bounces=1;c.glossy_bounces=1;c.volume_bounces=0;c.use_light_tree=False
if 'light' in args:
 c.use_light_tree=False
if 'cpuopt' in args:
 cfg.use_simplify=True;cfg.simplify_subdivision_render=1;c.texture_limit_render='1024'
for f in map(int,frames.split(',')):
 file=out/('%04d.jpg'%f)
 if file.exists() and file.stat().st_size>1000:continue
 start=time.monotonic();s.frame_set(f);bpy.context.view_layer.update();cfg.filepath=str(file)
 print('SHOT06',f,s.camera.name,width,c.samples,device,cfg.use_motion_blur,flush=True)
 assert bpy.ops.render.render(write_still=True)=={'FINISHED'}
 assert 0<file.stat().st_size<1000000,file.stat().st_size
 entry=dict(frame=f,file=file.name,width=width,height=cfg.resolution_y,samples=c.samples,device=device,seconds=round(time.monotonic()-start,2),blur=cfg.use_motion_blur,camera=s.camera.name,sha256=hashlib.sha256(file.read_bytes()).hexdigest()); print('SAVED06',entry,flush=True)
 with (out/'record.jsonl').open('a',encoding='utf8') as h:h.write(json.dumps(entry,ensure_ascii=False)+'\n')
print('DONE06',flush=True)
