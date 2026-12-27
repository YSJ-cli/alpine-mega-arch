import bpy,os,sys,ctypes as c,time,json,hashlib,math,datetime as dt
from pathlib import Path
sys.dont_write_bytecode=True
R=Path(__file__).resolve().parents[1]
assert R==Path.cwd()==Path('D:/Snowline-Final-1K-8101583')
WORK=Path('D:/alpine-mega-arch/work')
BASE=WORK.parent/'outputs/Alpine_Transit_30s'
MASTER=BASE/'MX_assets_r22_1_master_30fps.blend'
SH=sys.argv[sys.argv.index('--')+1]
if SH.upper() in json.loads((R/'review/scope.json').read_text('utf8'))['held']:raise RuntimeError('On hold: '+SH)
sys.path[:0]=[str(R/'tools'),str(WORK)]
start=time.monotonic()
def log(*x):print('PHOTO',round(time.monotonic()-start,2),*x,flush=True)
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=1,allow_nan=False),'utf8')
def check():
 k=c.windll.kernel32;h=c.c_void_p(-1);pm=c.c_size_t();sm=c.c_size_t()
 assert k.GetProcessAffinityMask(h,c.byref(pm),c.byref(sm)) and pm.value.bit_count()==2 and k.GetPriorityClass(h)==64 and os.environ['CUDA_VISIBLE_DEVICES']=='-1' and os.environ['OIDN_DEFAULT_DEVICE']=='CPU'
 assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute and sys.argv[-2:]==['--cycles-device','CPU']
 return dict(cores=[i for i in range(64) if pm.value & 1<<i],priority=k.GetPriorityClass(h),engine='CYCLES',device='CPU',gpu=False,version=bpy.app.version_string)
def run():
 info=check();log(SH,info)
 project=R/'Snowline_OneScene.blend';proof=read(R/'review/one_scene.json')
 assert proof['scene_count']==1 and proof['restored'] and SH in proof['shots']
 if SH=='S02B':
  permit=read(R/'review/priority_S02B.json');assert permit['authorized'] and permit['shot']==SH and permit['frame']==474 and permit['F']==234 and permit['limit']==1
  assert not (R/'stage/S02B.jpg').exists() and not (R/'stage/S02B.dry.jpg').exists()
 else:assert SH not in proof['held']
 before_open=project.stat().st_mtime_ns
 assert 'FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(project),load_ui=False,use_scripts=False)
 assert project.stat().st_mtime_ns==before_open
 D=bpy.data;S=bpy.context.scene;r=S.render;cy=S.cycles;cy.device='CPU';r.compositor_device='CPU'
 assert len(D.scenes)==1 and Path(D.filepath)==project
 rows=json.loads(S['one_timeline']);meta=rows[SH];assert not meta['held'] or (SH=='S02B' and meta['frame']==474 and meta['F']==234)
 S.frame_set(meta['frame']);bpy.context.view_layer.update();cam=S.camera
 assert cam and cam.get('shot_id')==SH,(SH,cam.name if cam else None)
 meta['camera']=cam.name;meta['shared_build']=str(project);meta['timeline_frame']=S.frame_current
 info['project_mtime_ns']=before_open;info['project_sha256']=sha(project);info['scene_name']=S.name
 assert before_open==project.stat().st_mtime_ns
 grids={v.name:[g.name for g in v.grids] if v.grids.load() else [] for v in D.volumes}
 assert len(grids)>=17 and all('density' in g for g in grids.values()),grids
 if SH.startswith('T'):
  plan=read(R/'review/truck_plan.json');fleet=read(R/'review/one_traffic.json');zone=plan['shots'][SH]['scene'];donor=plan['assets'][zone]
  meta.update(source_blend=str(Path(plan['root'])/donor['file']),source_sha256=donor['sha256'],fleet={n:list(S.objects[fleet['fleet'][n]['root']].matrix_world.translation) for n in fleet['west' if zone=='01' else 'east']},vehicle='Unit 313',vehicle_xyz=list(S.objects['Unit 313'].matrix_world.translation))
  prev=read(R/'stage/T09.pending.json')['source'];meta.update(tower=prev['tower'],lighting=prev['lighting'])
 if SH in ('S03','S04','S06'):
  flight=read(R/'review/one_flight.json');air=[];sample=read(Path(meta['document']))['frames'][meta['F']-1]
  for a in flight['instances']:
   if SH not in a['shots']:continue
   ob=S.objects[a['name']];assert ob.instance_collection==D.collections[flight['group']] and not ob.hide_render
   q=sample['jets'][a['s06_track']] if SH=='S06' else sample['jet'] if SH=='S03' else sample
   pos=list(ob.matrix_world.translation);rot=list(ob.matrix_world.to_quaternion())
   air.append(dict(name=ob.name,position=pos,rotation=rot,translation_error_m=math.dist(pos,q['position']),quaternion_dot=abs(sum(x*y for x,y in zip(rot,q['rotation_wxyz'])))))
  meta.update(aircraft=dict(group=flight['group'],asset=flight['asset'],sha256=sha(Path(flight['asset'])),instances=air),skin=flight['skin'],exhaust=flight['exhaust'])
 if SH=='S02B':
  import cockpit
  from mathutils import Matrix
  assert info['project_sha256']==permit['project_sha256'] and (meta['start'],meta['end'],meta['G'])==(241,600,474)
  receipt=read(R/'review/S02B_flight_receipt.json');route=Path(meta['document']);flight=read(route);sample=flight['frames'][233];assert sample['f']==234 and flight['sha']==receipt['sha256'] and sha(route)==next(v for p,v in receipt['reports'].items() if Path(p)==route)
  assert sha(Path(receipt['source_blend']))==receipt['sha256']
  err={k:max(abs(o.matrix_world[i][j]-sample[k][i][j]) for i in range(4) for j in range(4)) for k,o in [('body',cam.parent),('eye',cam)]}
  assert max(err.values())<.002 and abs(cam.data.sensor_width-36)<.001 and abs(cam.data.lens-17.8)<.001 and abs(cam.data.shift_x)+abs(cam.data.shift_y)<.0001,err
  proxies=[o for o in D.collections['S02B | cockpit and flight only'].objects if o.instance_type=='COLLECTION' and not o.hide_render];assert len(proxies)==2 and all(o.hide_render for o in D.collections['F22 / Flight controls'].objects)
  assert all(o.hide_render for o in S.objects if o.name.startswith('V5L | ') and o.instance_type=='COLLECTION')
  panes=[o for p in proxies for o in p.instance_collection.all_objects if o.name.startswith(cockpit.PANE)];assert panes and not panes[0].hide_render
  weather=cockpit._mapping();meta.update(held=False,source_blend=receipt['source_blend'],source_sha256=receipt['sha256'],expected=proof['shots'][SH]['expected'],pose_errors=err,canopy=panes[0].name,canopy_materials=[x.name for x in panes[0].data.materials if x],original_weather_frame=weather['F'],snow_exposure='Wind / native F234 impact, water and refraction',postprocess=dict(required=True,state='pending',frame=234,add_other_snow=False));log('S02B validated',err,meta['canopy_materials'])
 else:meta['snow_exposure']=read(R/'review/one_weather.json')[SH]
 log('ONE',SH,S.frame_current,cam.name,project,info['project_sha256'])
 if 'expected' in meta:
  ref=meta['expected']
  gap=math.dist(cam.matrix_world.translation,ref['camera_location'])
  dot=abs(sum(a*b for a,b in zip(cam.matrix_world.to_quaternion(),ref['rotation_wxyz'])))
  log('camera',gap,dot)
  assert gap<.001 and dot>.999999 and abs(cam.data.lens-ref['lens_mm'])<.001
  meta.update(camera_error_m=gap,rotation_dot=dot)
 assert all(l.material_override is None for l in S.view_layers)
 for l in S.view_layers:l.samples=0
 r.engine='CYCLES';r.threads_mode='FIXED';r.threads=2;cy.device='CPU'
 r.resolution_x,r.resolution_y,r.resolution_percentage=1024,576,100
 r.pixel_aspect_x=r.pixel_aspect_y=1.;r.use_border=False;r.use_persistent_data=False
 r.use_motion_blur=SH=='S01' or SH.startswith('T');r.motion_blur_shutter=float(meta.get('shutter',.21))
 r.film_transparent=False;r.use_sequencer=False
 if hasattr(r,'compositor_device'):r.compositor_device='CPU'
 cy.use_adaptive_sampling=True;cy.adaptive_threshold=.05;cy.adaptive_min_samples=4;cy.samples=12
 cy.max_bounces=4;cy.diffuse_bounces=1;cy.glossy_bounces=2;cy.transmission_bounces=3;cy.transparent_max_bounces=14;cy.volume_bounces=0
 if SH.startswith('T'):cy.samples=12
 if SH in ('S03','S04','S06'):cy.samples=18;cy.transparent_max_bounces=32
 if SH=='S02B':cy.samples=20;cy.max_bounces=7;cy.transparent_max_bounces=32;cy.transmission_bounces=6;cy.glossy_bounces=3
 if SH=='S01':meta.update(read(R/'review/one_explorer.json'))
 cy.volume_step_rate=4;cy.volume_max_steps=72
 cy.use_denoising=True;cy.denoiser='OPENIMAGEDENOISE';cy.denoising_use_gpu=False
 cy.denoising_prefilter='ACCURATE';cy.denoising_input_passes=next(t.identifier for t in cy.bl_rna.properties['denoising_input_passes'].enum_items if 'ALBEDO' in t.identifier and 'NORMAL' in t.identifier)
 cy.use_auto_tile=True;cy.tile_size=256
 if hasattr(cy,'use_bvh_spatial_split'):cy.use_bvh_spatial_split=False
 if hasattr(cy,'use_bvh_compact_structure'):cy.use_bvh_compact_structure=True
 info['tile_px']=cy.tile_size
 if hasattr(cy,'texture_limit_render'):cy.texture_limit_render='2048'
 r.image_settings.file_format='JPEG';r.image_settings.quality=99;r.image_settings.color_mode='RGB'
 r.filepath=str(R/'stage'/(SH+('.dry.jpg' if SH=='S02B' else '.jpg')))
 log('config',cy.samples,cy.device,r.threads,cam.name,cam.data.lens,S.frame_current_final,r.filepath)
 info.update(started=dt.datetime.now().isoformat(),shot=SH,source=meta,blend=D.filepath,camera=cam.name,eye=list(cam.matrix_world.translation),quaternion=list(cam.matrix_world.to_quaternion()),lens=cam.data.lens,blender_frame=S.frame_current_final,
  samples_max=cy.samples,materials=len(D.materials),lights=len(D.lights),world=S.world.name,exposure=S.view_settings.exposure,view=S.view_settings.view_transform,grids=grids,blur=r.use_motion_blur,material_override=False,render_script=sha(Path(__file__)))
 info['build']='S02-unified-v1'
 save(R/'stage'/(SH+'.rendering.json'),info)
 check()
 assert cy.device=='CPU' and r.threads==2
 before=time.monotonic()
 def stats(*args):
  if args and isinstance(args[-1],str):log('progress',args[-1][:150])
 bpy.app.handlers.render_stats.append(stats)
 if SH in read(R/'review/scope.json')['held']:raise RuntimeError('On hold: '+SH)
 assert 'FINISHED' in bpy.ops.render.render(write_still=True,scene=S.name)
 bpy.app.handlers.render_stats.remove(stats)
 file=Path(r.filepath)
 if file.stat().st_size>=1000000:
  for q in (97,94,91,87):
   r.image_settings.quality=q;D.images['Render Result'].save_render(filepath=str(file),scene=S)
   if file.stat().st_size<1000000:break
 assert 0<file.stat().st_size<1000000
 info.update(finished=dt.datetime.now().isoformat(),render_sec=round(time.monotonic()-before,2),total_sec=round(time.monotonic()-start,2),bytes=file.stat().st_size,sha256=sha(file))
 if SH=='S02B':
  import subprocess
  info['dry_sha256']=info['sha256'];info['dry_bytes']=info['bytes'];save(R/'stage/S02B.dry.json',info)
  host=(Path.home()/'AppData/Local/Programs/Python/Python315/python.exe')
  subprocess.run([str(host),'-B',str(R/'tools/publish_s02b.py')],creationflags=subprocess.IDLE_PRIORITY_CLASS|subprocess.CREATE_NO_WINDOW,check=True)
  info=read(R/'stage/S02B.json')
 else:save(R/'stage'/(SH+'.json'),info)
 log('done',SH,info['bytes'],info['sha256'])
 import subprocess
 host=(Path.home()/'AppData/Local/Programs/Python/Python315/python.exe')
 subprocess.run([str(host),'-B',str(R/'tools/review.py')],creationflags=subprocess.IDLE_PRIORITY_CLASS|subprocess.CREATE_NO_WINDOW,check=True)
run()

