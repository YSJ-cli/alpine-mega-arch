"""Entry point for stock Python (supervisor) and Blender background workers."""
import sys,os,time,subprocess,importlib,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT));os.chdir(ROOT)
def worker(mode,folder,seq='',save=''):
 import bpy
 if mode not in ('motion','final','lock','recheck'):
  bpy.ops.wm.read_factory_settings(use_empty=True)
  bpy.context.scene.world=bpy.data.worlds.new('Oxygen')
 from assembly import S
 render=importlib.import_module('04_render')
 if mode not in ('motion','final','lock','recheck'):
  S.unit_settings.system='METRIC';S.unit_settings.scale_length=1
  m=importlib.import_module('02_materials_clouds_sky')
  m.setup(mode=='white')
  if mode=='white':m.sun(4.)
  importlib.import_module('01_alpine_megastruct').build(mode=='white')
  importlib.import_module('03_cameras_anim').cameras()
 bpy.context.preferences.filepaths.save_version=0
 if mode=='lock':render.config('final')
 elif mode=='recheck':mode='check'
 else:render.config(mode)
 if save:
  for area in bpy.context.screen.areas:
   if area.type=='VIEW_3D':
    space=area.spaces.active;space.clip_end=65000;space.clip_start=.2;space.overlay.show_overlays=False;space.region_3d.view_perspective='CAMERA';space.region_3d.view_camera_zoom=5;space.shading.color_type='MATERIAL'
  S.frame_set(440 if mode=='lock' else 40);S.render.filepath='//renders/final/frame_'
  bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/save),compress=True)
 if mode!='lock':render.frames(mode,folder,[int(f) for f in seq.split(',')] if seq else render.keys)
if __name__=='__main__' and '--' in sys.argv:
 try:worker(*sys.argv[sys.argv.index('--')+1:])
 except BaseException:
  traceback.print_exc();raise

# A plain CPython supervisor keeps the renderer independent of any interactive Blender process.
def supervise(mode,folder,seq,save='',source=''):
 import shutil
 preferred=Path(r'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe')
 fallback=ROOT/'work'/'blender-5.3.1-windows-x64'/'blender.exe'
 exe=Path(os.getenv('ALPINE_BLENDER',str(preferred if preferred.is_file() else fallback)))
 if not exe.is_file():raise FileNotFoundError('Set ALPINE_BLENDER to the 5.3.1 executable')
 if '5.3.1' not in subprocess.check_output([str(exe),'-b','--version'],text=True):raise RuntimeError('Blender 5.3.1 required')
 base=[str(exe),'-b','--factory-startup','--python-exit-code','9']
 logs=ROOT/'work';logs.mkdir(exist_ok=True)
 for attempt in range(3):
  name=Path(folder).name
  log=logs/(name+'_'+mode+('_retry'+str(attempt) if attempt else '')+'.log')
  args=base+([str(ROOT/source)] if source else [])+['-P',str(ROOT/'run_pipeline.py'),'--',mode,folder,seq,save]
  print('BEGIN',time.ctime(),args[:8],log,flush=True)
  with log.open('wb') as handle:
   handle.write(b'');handle.flush()
   process=subprocess.Popen(args,stdout=handle,stderr=subprocess.STDOUT,cwd=ROOT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   try:
    while process.poll() is None:
     if time.time()-log.stat().st_mtime>1200:
      process.kill();process.wait();print('Frame watchdog expired',flush=True);break
     time.sleep(2)
   finally:
    if process.poll() is None:process.kill();process.wait()
  if process.returncode==0:
   print('END',time.ctime(),mode,flush=True);return
  err=log.read_text('utf8',errors='replace')[-1650:]
  print(err,flush=True)
  if 'Traceback' in err and 'out of memory' not in err.lower():break
  time.sleep(5*(attempt+1))
 raise RuntimeError(f'{mode} failed, see {log}')
def mux():
 import shutil,json
 src=ROOT/'renders'/'final'
 for j in range(1,481):
  path=src/f'frame_{j:04d}.png'
  if not path.exists() or path.stat().st_size<1:raise RuntimeError(f'Missing {path}')
 out=ROOT/'outputs';out.mkdir(exist_ok=True);mp4=out/'final_alpine_mega_arch.mp4'
 draft=ROOT/'work'/'muxing.mp4'
 subprocess.run([shutil.which('ffmpeg'),'-hide_banner','-loglevel','error','-y','-framerate','24','-start_number','1','-i',str(src/'frame_%04d.png'),'-frames:v','480','-an','-map_metadata','-1','-c:v','libx264','-preset','slow','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(draft)],check=True,timeout=1200)
 data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(draft)]))['streams'][0]
 assert (data['width'],data['height'],int(data['nb_frames']),data['r_frame_rate'],data['pix_fmt'])==(1920,1080,480,'24/1','yuv420p')
 assert abs(float(data['duration'])-20)<.001
 os.replace(draft,mp4)
 (ROOT/'work'/'video.json').write_text(json.dumps(data,indent=2),'utf8')
 print('Verified',mp4,flush=True)
def command():
 import argparse
 p=argparse.ArgumentParser()
 p.add_argument('stage',choices=['white','proof','check','lock','motion','final','mux','resume'])
 p.add_argument('--iteration',type=int,default=1);p.add_argument('--frames',default='')
 a=p.parse_args();stage=a.stage;n=a.iteration
 if stage in ['white','proof','check']:
  folder=f'renders/check_round_{n}' if stage=='check' else f'work/{stage}_{n}'
  save=f'alpine_arch_v{n}.blend' if stage=='check' else ('outputs/alpine_arch_clay.blend' if stage=='white' else '')
  supervise(stage,folder,a.frames or '40,120,200,280,360,440',save)
 final='alpine_arch_final.blend'
 if stage=='lock':supervise(stage,'work/lock','',final,f'alpine_arch_v{n}.blend')
 if stage=='motion':
  seq=[1,40,79,80,81,82,100,120,140,159,160,161,162,200,239,240,241,242,280,319,320,321,322,360,399,400,401,402,440,480]
  supervise(stage,'renders/motion',a.frames or ','.join(map(str,seq)),'',final)
 if stage in ('final','resume'):
  supervise('final','renders/final',a.frames or ','.join(map(str,range(1,481))),'',final)
 if stage=='mux' or (stage in ('resume','final') and not a.frames):
  mux()
if __name__=='__main__' and '--' not in sys.argv:command()
