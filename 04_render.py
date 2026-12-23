"""Cycles configuration and frame driver."""
from assembly import *
from pathlib import Path
import time,sys,os,json
HOME=Path(__file__).resolve().parent
keys=[40,120,200,280,360,440]
def devices():
 p=bpy.context.preferences.addons['cycles'].preferences
 for t in ('OPTIX','CUDA','CPU'):
  try:
   if t!='CPU':p.compute_device_type=t
   p.refresh_devices()
   ds=[d for d in p.devices if d.type==t]
   if not ds:continue
   for d in p.devices:d.use=(d.type==t)
   S.cycles.device='CPU' if t=='CPU' else 'GPU'
   print('DEVICE',t,ds[0].name,flush=True);return t
  except Exception as e:print(str(e))
 S.cycles.device='CPU';return 'CPU'
def config(mode):
 r=S.render;r.engine='CYCLES';d=devices();c=S.cycles
 S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast'
 r.image_settings.file_format='PNG';r.image_settings.color_mode='RGB';r.image_settings.color_depth='8';r.image_settings.compression=16
 r.resolution_percentage=100;r.fps=24;r.fps_base=1
 w,c.samples={'white':(960,5),'proof':(800,6),'check':(1920,64),'motion':(1280,32),'final':(1920,128)}[mode]
 r.resolution_x=w;r.resolution_y=w*9//16
 c.use_denoising=True;c.denoiser='OPTIX' if d=='OPTIX' else 'OPENIMAGEDENOISE'
 c.use_adaptive_sampling=True;c.adaptive_threshold=.078;c.adaptive_min_samples=4
 c.max_bounces=5;c.diffuse_bounces=1;c.glossy_bounces=1;c.transmission_bounces=2;c.transparent_max_bounces=6;c.volume_bounces=4
 c.volume_step_rate=2.4;c.volume_max_steps=32;c.sample_clamp_indirect=4;c.volume_biased=True
 c.use_auto_tile=True;c.tile_size=int(os.getenv('ALPINE_TILE','2048'))
 r.use_motion_blur=mode in ('motion','final');r.motion_blur_shutter=.36;r.use_persistent_data=True
 if mode=='white':
  c.max_bounces=1;c.volume_bounces=0;S.world.node_tree.nodes['Background'].inputs[0].default_value=(.48,.56,.66,1)
def frames(mode,folder,seq):
 out=HOME/folder;out.mkdir(exist_ok=True,parents=True)
 config(mode)
 for f in seq:
  name='shot%02d_f%04d.png'%((f-1)//80+1,f) if mode!='final' else 'frame_%04d.png'%f
  path=out/name
  if path.exists() and path.stat().st_size>0:continue
  start=time.time();S.frame_set(f);S.render.filepath=str(out/('pending_'+name))
  print('FRAME',f,S.camera.name,S.render.filepath,flush=True)
  bpy.ops.render.render(write_still=True)
  os.replace(S.render.filepath,path)
  with open(HOME/'work'/'times.jsonl','a',encoding='utf8') as log:
   log.write(json.dumps(dict(frame=f,mode=mode,folder=str(folder),secs=round(time.time()-start,3),end=time.time(),samples=S.cycles.samples))+'\n')
  print('SAVED',path,round(time.time()-start,2),flush=True)
