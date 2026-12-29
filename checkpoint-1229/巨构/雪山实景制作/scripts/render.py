import bpy,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from core import *
if (D/'暂停.txt').exists():raise SystemExit('本组已暂停。')
s=bpy.context.scene
args=sys.argv[sys.argv.index('--')+1:]
width=int(args[0]);samples=int(args[1]);todo=list(map(int,args[2].split(',')))
version='10A' if Path(bpy.data.filepath).resolve()==DST else '09B'
assert Path(bpy.data.filepath).resolve()==(DST if version=='10A' else SRC)
tag=args[3] if len(args)>3 else 'beauty'
r=s.render;c=s.cycles
assert abs(r.motion_blur_shutter-.21)<1e-5 and r.use_motion_blur
r.engine='CYCLES';r.threads_mode='FIXED';r.threads=9;r.resolution_percentage=100;r.resolution_x=width;r.resolution_y=width*9//16
r.use_border=False;r.use_sequencer=False;r.use_persistent_data=True
r.image_settings.file_format='PNG';r.image_settings.color_mode='RGB';r.image_settings.color_depth='8';r.image_settings.compression=20
c.device='CPU';c.samples=samples;c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_use_gpu=False;r.compositor_device='CPU';c.use_light_tree=False;c.max_bounces=3;c.diffuse_bounces=1;c.glossy_bounces=2;c.volume_bounces=0;c.use_auto_tile=False;c.use_adaptive_sampling=False
s.world.cycles.sampling_method='MANUAL';s.world.cycles.sample_map_resolution=128;c.volume_step_rate=2.5;c.volume_max_steps=224
if tag=='seq':
 c.max_bounces=2;c.volume_step_rate=4;c.volume_max_steps=128
for f in todo:
 root=V if tag=='seq' else I;dest=root/f'{version}_{f}_{tag}.png'
 if dest.with_suffix('.json').exists():
  old=json.loads(dest.with_suffix('.json').read_text(encoding='utf8'))
  if old['width']==width and old['samples']==samples and dest.exists():continue
 start=time.monotonic();s.frame_set(f);r.filepath=str(dest)
 log('START',time.strftime('%H:%M:%S'),f,s.camera.name,width,c.samples,s.view_settings.exposure,s.world.name)
 assert 'FINISHED' in bpy.ops.render.render(write_still=True)
 info=dict(source=bpy.data.filepath,version=version,frame=f,eye=list(s.camera.matrix_world.translation),matrix=[list(q) for q in s.camera.matrix_world],lens=s.camera.data.lens,world=s.world.name,exposure=s.view_settings.exposure,camera=s.camera.name,width=width,height=r.resolution_y,device='CPU',threads=r.threads,samples=c.samples,shutter=r.motion_blur_shutter,blur=r.use_motion_blur,seconds=round(time.monotonic()-start,2),sha256=sha(dest))
 save(dest.with_suffix('.json'),info);log('DONE',info['seconds'],dest)
 if tag=='beauty':progress(f'{version} 第 {f} 帧 Cycles 全场景已出图，原图/{dest.name}。')

