import bpy,math,sys,os,json,hashlib,ctypes as c,datetime as dt,collections,time
from pathlib import Path
from mathutils import Matrix,Vector
from bpy_extras.object_utils import world_to_camera_view
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583');W=R/'aircraft_v2';V=W/'review';D=bpy.data;C=bpy.context
sys.dont_write_bytecode=True;sys.path[:0]=[str(W),str(R/'tools')];K=c.windll.kernel32;pm=c.c_size_t();sm=c.c_size_t();h=c.c_void_p(-1)
assert K.GetProcessAffinityMask(h,c.byref(pm),c.byref(sm)) and pm.value.bit_count()==2 and K.GetPriorityClass(h)==64 and os.environ['CUDA_VISIBLE_DEVICES']=='-1'
def log(*a):print(*a,flush=True)
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,d):
 t=p.with_suffix('.partial');t.write_text(json.dumps(d,indent=1,ensure_ascii=False,default=str,allow_nan=False),'utf8');t.replace(p)
master=R/'Snowline_OneScene.blend';expected=read(R/'review/one_ready.json')['validated_sha256'];job=sys.argv[sys.argv.index('--')+1]
def load(p):
 assert 'FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
 C.preferences.filepaths.save_version=0;C.preferences.filepaths.use_auto_save_temporary_files=False;C.preferences.filepaths.temporary_directory=str(W/'tmp');s=C.scene
 assert len(D.scenes)==1 and s.frame_end==2082 and len(s.timeline_markers)==13 and s.world.name=='Oxygen'
 s.cycles.device='CPU';s.cycles.denoising_use_gpu=False;s.render.compositor_device='CPU';s.render.threads_mode='FIXED';s.render.threads=2
 return s

import subprocess,importlib.util,glass
assert sha(master)==expected=='e44205730fa9912455079e11c8b80bec7ccad01dbb963b0da334ab8f17d965f3'
roles=['skin','plume','light'];candidate=W/'Snowline_OneScene_Aircraft.blend';shots={'S02B':474,'S03':640};s=load(master);before=s['one_timeline'];baseline=read(R/'review/one_scene.json')['shots'];fleet=read(R/'review/one_flight.json')
def switch(k):
 f=baseline[k]['frame'];s.frame_set(f);C.view_layer.update();cam=s.camera;ref=baseline[k]['expected'];assert cam.get('shot_id')==k and s['one_timeline']==before and s.world.name=='Oxygen'
 pos=math.dist(ref['camera_location'],cam.matrix_world.translation);dot=abs(sum(x*y for x,y in zip(ref['rotation_wxyz'],cam.matrix_world.to_quaternion())));assert pos<.002 and dot>.999998 and abs(ref['lens_mm']-cam.data.lens)<.002,(k,pos,dot)
 return dict(frame=f,camera=cam.name,camera_error_m=pos,rotation_dot=dot,lens_mm=cam.data.lens)
def check_fleet():
 out={}
 for k in ['S03','S04','S06']:
  switch(k);n=0
  for v in fleet['instances']:
   o=s.objects[v['name']];assert o.instance_collection==D.collections[fleet['group']] and o.hide_render==(k not in v['shots']);n+=int(not o.hide_render)
  out[k]=n
 assert list(out.values())==[1,1,4];return out
if job=='build':
 assert not candidate.exists();switch('S02B');parts={'glass':glass.apply(s)};switch('S03')
 for role in roles:
  path=W/role/'patch.py';assert (path.parent/'ready.json').is_file();spec=importlib.util.spec_from_file_location('wing_'+role,str(path));module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;sys.path.insert(0,str(path.parent));spec.loader.exec_module(module);log('apply',role);parts[role]={'source_sha256':sha(path),'result':module.apply(s)};sys.path.pop(0);switch('S03')
 out=dict(source_sha256=expected,changes=parts,visible_fleet=check_fleet(),shots={k:switch(k) for k in baseline},scene=s.name,world=s.world.name)
 switch('S02B');s['aircraft_revision']='Skyglass / Flight v2';s['aircraft_notes']=json.dumps(parts,ensure_ascii=False,default=str)[:50000]
 tmp=W/'tmp/aircraft_integration.blend';assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(tmp),copy=True,compress=True,relative_remap=True)
 s=load(tmp);assert s['one_timeline']==before and 'skyglass_v2' in D.materials['Optics  /  clear canopy'];assert out['visible_fleet']==check_fleet()
 for k in baseline:switch(k)
 assert sha(master)==expected;out.update(reopened=True,sha256=sha(tmp),bytes=tmp.stat().st_size);tmp.replace(candidate);save(V/'combined.json',out);log('COMBINED OK',out['sha256']);sys.exit(0)
assert job in shots;d=read(R/('stage/'+job+'.json'));camcheck=switch(job);cam=s.camera
if job=='S02B':
 assert camcheck['frame']==474 and not s.objects['V5L | 共用机身与座舱'].visible_get()
 glassdata=glass.apply(s);log('glass',glassdata);assert glassdata['frame_faces']==884
else:
 assert sha(candidate)==read(V/'combined.json')['sha256'];s=load(candidate);camcheck=switch(job);cam=s.camera;glassdata=None
assert len(D.scenes)==1 and all(v.material_override is None for v in s.view_layers)
for v in s.view_layers:v.samples=0
for v in D.volumes:assert v.grids.load() and 'density' in [q.name for q in v.grids]
r=s.render;cy=s.cycles;r.engine='CYCLES';r.threads_mode='FIXED';r.threads=2;cy.device='CPU';r.resolution_x=1024;r.resolution_y=576;r.resolution_percentage=100;r.pixel_aspect_x=r.pixel_aspect_y=1.;r.use_border=False;r.use_persistent_data=False;r.use_sequencer=False;r.use_motion_blur=False;r.film_transparent=False
cy.use_adaptive_sampling=True;cy.adaptive_threshold=.048;cy.adaptive_min_samples=5;cy.samples=20 if job=='S02B' else 22;cy.max_bounces=7 if job=='S02B' else 5;cy.diffuse_bounces=1;cy.glossy_bounces=3;cy.transmission_bounces=6 if job=='S02B' else 3;cy.transparent_max_bounces=32;cy.volume_bounces=0;cy.volume_step_rate=4;cy.volume_max_steps=72;cy.use_denoising=True;cy.denoiser='OPENIMAGEDENOISE';cy.denoising_use_gpu=False;cy.denoising_prefilter='ACCURATE';cy.denoising_input_passes=next(t.identifier for t in cy.bl_rna.properties['denoising_input_passes'].enum_items if 'ALBEDO' in t.identifier and 'NORMAL' in t.identifier);cy.use_auto_tile=True;cy.tile_size=256
if hasattr(cy,'use_bvh_spatial_split'):cy.use_bvh_spatial_split=False
if hasattr(cy,'use_bvh_compact_structure'):cy.use_bvh_compact_structure=True
if hasattr(cy,'texture_limit_render'):cy.texture_limit_render='2048'
file=W/('S02B_F234_blue_1K.jpg' if job=='S02B' else 'S03_F040_flight_1K.jpg');raw=W/'tmp/S02B_F234_dry.jpg' if job=='S02B' else file;assert not file.exists() and not raw.exists()
r.image_settings.file_format='JPEG';r.image_settings.quality=99;r.image_settings.color_mode='RGB';r.filepath=str(raw)
info=dict(shot=job,frame=shots[job],lens=cam.data.lens,source=Path(D.filepath).as_posix(),project_sha256=sha(Path(D.filepath)),base_sha256=expected,scene=s.name,view=s.view_settings.view_transform,exposure=s.view_settings.exposure,camera=camcheck,glass=glassdata,glass_code=sha(W/'glass.py'),device=cy.device,threads=r.threads,priority=K.GetPriorityClass(h),samples=cy.samples,started=dt.datetime.now().isoformat(),reference=d['sha256'],file=file.as_posix())
save(V/(job+'_rendering.json'),info);log('RENDER',job,s.frame_current,raw);start=time.monotonic();assert 'FINISHED' in bpy.ops.render.render(write_still=True,scene=s.name)
if raw.stat().st_size>=1000000:
 for quality in (97,94,90):
  r.image_settings.quality=quality;D.images['Render Result'].save_render(filepath=str(raw),scene=s)
  if raw.stat().st_size<1000000:break
assert 0<raw.stat().st_size<1000000;info.update(raw=raw.as_posix(),raw_sha256=sha(raw),render_seconds=round(time.monotonic()-start,2));save(V/(job+'_rendered.json'),info)
subprocess.run([str(Path.home()/'AppData/Local/Programs/Python/Python315/python.exe'),'-B',str(W/'publish.py'),job],creationflags=subprocess.IDLE_PRIORITY_CLASS|subprocess.CREATE_NO_WINDOW,check=True);log('DONE',file,file.stat().st_size)

