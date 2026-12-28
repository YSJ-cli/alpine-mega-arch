"""Single-scene four-thread hybrid clay pass. Render original frames only, never save the blend."""
from pathlib import Path
import sys, os, json, hashlib, time, math, ctypes, importlib.util, types
sys.dont_write_bytecode=True
import bpy
from mathutils import Quaternion
W=Path(__file__).resolve().parents[1]; R=W.parent
assert Path.cwd()==W and W==Path(str(Path(__file__).resolve().parents[1]))
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,d):
 t=p.with_suffix('.json.part');t.write_text(json.dumps(d,ensure_ascii=False,allow_nan=False),'utf8');t.replace(p)
def log(*msg):print('CLAY',*msg,flush=True)
K=ctypes.windll.kernel32;h=ctypes.c_void_p(-1);pm=ctypes.c_size_t();sm=ctypes.c_size_t()
assert K.GetProcessAffinityMask(h,ctypes.byref(pm),ctypes.byref(sm)) and pm.value.bit_count()==4 and pm.value==int(os.environ['CLAY_MASK']) and K.GetPriorityClass(h)==64
assert os.environ['OIDN_DEFAULT_DEVICE']=='CPU' and bpy.app.background
plan=read(W/'review/plan.json')
args=sys.argv[sys.argv.index('--')+1:]
key,lo,hi=args[:3];lo=int(lo);hi=int(hi)
row=plan['shots'][key]; group=row['group']
assert row['start']<=lo<=hi<=row['end'] and args[-2]=='--cycles-device'
device=args[-1];hybrid=device!='CPU'
assert device in ('OPTIX+CPU','CUDA+CPU','CPU')
assert os.environ['CUDA_VISIBLE_DEVICES']==('0' if hybrid else '-1')
output=W/group/key;output.mkdir(exist_ok=True)
src=Path(plan['source']);stamp=src.stat().st_mtime_ns
assert sha(src)==plan['sha256']
hook=W/group/'prepare.py';ready=read(hook.with_name('ready.json'))
assert key in ready['shots'] and ready['group']==group and ready['status']=='ready' and sha(hook)==ready['prepare_sha256']
spec=importlib.util.spec_from_file_location('clay_hook',hook);prep=importlib.util.module_from_spec(spec);spec.loader.exec_module(prep)
assert 'FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
D=bpy.data;C=bpy.context;s=C.scene;r=s.render;cy=s.cycles
C.preferences.filepaths.use_auto_save_temporary_files=False
C.preferences.filepaths.temporary_directory=str(W/'tmp')
assert len(D.scenes)==1 and s.frame_end==2082 and len(s.timeline_markers)==13 and r.fps==30 and r.fps_base==1
s.frame_set(lo);C.view_layer.update()
assert s.camera.name==row['camera'],(key,lo,s.camera.name,row['camera'])
info=prep.prepare(s,key)
if group=='cabin':
 if info.get('reason')=='canopy_missing':
  # The shared canopy belongs to a collection instance, not the scene's direct object list.
  info=prep.prepare(types.SimpleNamespace(objects=D.objects),key)
 assert info.get('ok') and info.get('structure')==884 and info.get('removed',0)>0,info
else:assert info['camera_name']==row['camera']
log('prepared',key,info)
# Single-frame shutter meshes were laid out for the still cameras only.
weather={item['object'] for item in read(Path(__file__).resolve().parents[3]/'review/one_weather.json').values() if 'object' in item}
excluded=[]
for obj in list(s.objects):
 if obj.type in {'VOLUME','LIGHT'} or obj.name in weather or obj.name.startswith('Archived camera snow'):
  excluded.append(obj.name)
  for col in list(obj.users_collection):col.objects.unlink(obj)
for camera in D.cameras:camera.dof.use_dof=False
r.engine='CYCLES';cy.device='GPU' if hybrid else 'CPU';r.threads_mode='FIXED';r.threads=4
assert r.threads==4 and r.threads_mode=='FIXED'
enabled=['CPU']
if hybrid:
 backend=device.split('+')[0]
 pref=C.preferences.addons['cycles'].preferences
 pref.compute_device_type=backend
 choices=pref.get_devices_for_type(backend)
 for dev in pref.devices:dev.use=dev.type in {backend,'CPU'}
 enabled=sorted(dev.type for dev in choices if dev.use)
 if enabled!=sorted([backend,'CPU']) or not pref.has_active_device() or not pref.has_multi_device():
  raise RuntimeError('CLAY_GPU_UNAVAILABLE')
log('devices',enabled,'scene',cy.device,'threads',r.threads,'mask',pm.value)
r.compositor_device='CPU';r.use_compositing=False;r.use_sequencer=False
r.resolution_x,r.resolution_y=plan['size'];r.resolution_percentage=100
r.pixel_aspect_x=r.pixel_aspect_y=1.;r.use_border=False;r.use_motion_blur=False;r.film_transparent=False
r.use_persistent_data=True;r.use_file_extension=True;r.use_stamp=False
r.image_settings.file_format='JPEG';r.image_settings.color_mode='RGB';r.image_settings.quality=94
cy.samples=2;cy.max_bounces=0;cy.transparent_max_bounces=0;cy.volume_bounces=0
cy.use_denoising=False;cy.denoising_use_gpu=False;cy.use_adaptive_sampling=False;cy.use_auto_tile=False
cy.use_animated_seed=False;cy.seed=23
if hasattr(cy,'use_bvh_spatial_split'):cy.use_bvh_spatial_split=False
if hasattr(cy,'use_bvh_compact_structure'):cy.use_bvh_compact_structure=True
if hasattr(cy,'pixel_filter_type'):cy.pixel_filter_type='BOX'
s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=0;s.view_settings.gamma=1.
s.view_settings.use_curve_mapping=False
s.world=D.worlds.new('Clay | Sky');s.world.use_nodes=True
s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.65,.735,.81,1.)
mat=D.materials.new('Clay | Limestone');mat.use_nodes=True
nt=mat.node_tree;nt.nodes.clear()
def node(name):return nt.nodes.new('ShaderNode'+name)
def plug(value,socket):
 if isinstance(value,bpy.types.NodeSocket):nt.links.new(value,socket)
 else:socket.default_value=value
def calc(op,a,b,clamp=False):
 n=node('Math');n.operation=op;n.use_clamp=clamp;plug(a,n.inputs[0]);plug(b,n.inputs[1]);return n.outputs[0]
def mix(t,a,b):
 n=node('MixRGB');plug(t,n.inputs[0]);plug(a,n.inputs[1]);plug(b,n.inputs[2]);return n.outputs[0]
geo=node('NewGeometry');normal=geo.outputs['Normal']
def dot(vec):
 n=node('VectorMath');n.operation='DOT_PRODUCT';plug(normal,n.inputs[0]);plug(vec,n.inputs[1]);return n.outputs['Value']
up=calc('ADD',.5,calc('MULTIPLY',dot((0,0,1)),.5),True)
keylight=calc('MAXIMUM',0,dot((-.454,-.556,.696)))
energy=calc('ADD',calc('MULTIPLY',up,.48),calc('MULTIPLY',keylight,.52),True)
stone=mix(energy,(.146,.166,.189,1),(.94,.93,.893,1))
ao=node('AmbientOcclusion');ao.samples=2;ao.inputs['Distance'].default_value={'main':1.25,'truck':.85,'cabin':.25}[group]
if key=='S01':ao.inputs['Distance'].default_value=.32
shade=calc('ADD',.40,calc('MULTIPLY',.60,ao.outputs['AO']),True)
mul=node('MixRGB');mul.blend_type='MULTIPLY';mul.inputs[0].default_value=1.;plug(stone,mul.inputs[1]);plug(shade,mul.inputs[2])
dist=node('CameraData').outputs['View Distance']
fog=calc('MULTIPLY',calc('DIVIDE',dist,calc('ADD',dist,1650.)),.88,True)
base=mix(fog,mul.outputs[0],(.65,.735,.81,1))
em=node('Emission');plug(base,em.inputs['Color']);plug(em.outputs['Emission'],node('OutputMaterial').inputs['Surface'])
for layer in s.view_layers:layer.material_override=mat;layer.samples=0
report=dict(shot=key,project=plan['sha256'],engine='CYCLES',device=device,enabled=enabled,threads=r.threads,mask=pm.value,priority=64,samples=cy.samples,version=bpy.app.version_string,preparation=info,hook=sha(hook),script=sha(Path(__file__)),excluded=len(excluded),size=plan['size'])
# The camera sees the emission closure directly. There are no diffuse/glossy
# closures or indirect bounces in this temporary override. Preserve AO, the
# actual emission node, exposure, sampler, and every source material.
assert cy.max_bounces==0 and r.engine=='CYCLES' and em.type=='EMISSION'
assert all(layer.material_override==mat for layer in s.view_layers)
assert mat.cycles.emission_sampling=='AUTO'
factory=mat.cycles.emission_sampling
proof_path=W/'review'/('clay_emission_'+group+'_'+device.replace('+','_')+'_'+report['script'][:10]+'.json')
def mode(optimize):
 mat.cycles.emission_sampling='NONE' if optimize else factory
 mat.update_tag()
 C.view_layer.update()
def compare_pixels(ref, trial):
 # Only inspect verified, bounded JPEGs. Identical encodings need no decoding.
 assert all(0<p.stat().st_size<1000000 for p in (ref,trial))
 if sha(ref)==sha(trial):return dict(identical=True,max_delta=0,changed_pixels=0,mean_delta=0.0)
 import numpy as np
 def pixels(p):
  image=D.images.load(str(p),check_existing=False)
  try:
   assert list(image.size)==plan['size']
   image.colorspace_settings.name='Non-Color'
   buf=np.empty(len(image.pixels),dtype=np.float32)
   image.pixels.foreach_get(buf)
   return np.rint(buf.reshape(-1,4)[:,:3]*255).astype(np.int16)
  finally:D.images.remove(image)
 delta=np.abs(pixels(ref)-pixels(trial))
 return dict(identical=False,max_delta=int(delta.max()),changed_pixels=int(np.count_nonzero(delta.max(axis=1))),mean_delta=float(delta.mean()))
proof=None
if proof_path.exists():
 proof=read(proof_path)
 for field in ('script','project','device','hook','version'):
  assert proof[field]==report[field]
 if proof['accepted']:mode(True)
report.update(emission_check=proof_path.name,emission_initial=mat.cycles.emission_sampling)
write(output/('pass_%04d.json'%lo),report)
start=time.monotonic()
for f in range(lo,hi+1):
 if (W/'PAUSE').exists():break
 tick=time.monotonic();s.frame_set(f);C.view_layer.update();cam=s.camera
 assert cam.name==row['camera'] and s.frame_current==f and src.stat().st_mtime_ns==stamp
 loc=list(cam.matrix_world.translation);q=list(cam.matrix_world.to_quaternion());mm=cam.data.lens
 if f==row['frame']:
  ref=row['expected'];assert math.dist(loc,ref['camera_location'])<.002
  if 'rotation_wxyz' in ref:assert abs(Quaternion(q).dot(Quaternion(ref['rotation_wxyz'])))>.999998 and abs(mm-ref['lens_mm'])<.002
 jpg=output/('%04d.jpg'%f);rec=jpg.with_suffix('.json')
 assert not jpg.exists() and not rec.exists()
 temp=W/'tmp'/('render_%s_%04d.jpg'%(key,f));r.filepath=str(temp)
 def draw(p):
  assert not p.exists()
  r.filepath=str(p)
  begin=time.monotonic()
  assert 'FINISHED' in bpy.ops.render.render(write_still=True,scene=s.name)
  return round(time.monotonic()-begin,3)
 # Two useful, normal frames allow the hybrid tile scheduler to settle.
 # Avoid attributing initial CPU/GPU work redistribution to the shader change.
 if proof is None and f-lo>=min(2,hi-lo):
  # Both files are temporary and concern the same previously missing frame.
  # Publish the unmodified control on any mismatch. Never replace an old frame.
  token=str(os.getpid())+'_'+str(time.time_ns())
  ref=W/'tmp'/('clay_ref_'+token+'.jpg')
  trial=W/'tmp'/('clay_trial_'+token+'.jpg')
  control_seconds=draw(ref)
  assert 0<ref.stat().st_size<1000000
  mode(True)
  trial_seconds=draw(trial)
  metrics=compare_pixels(ref,trial)
  ok=metrics['max_delta']==0
  proof={field:report[field] for field in ('script','project','device','hook','version')}
  proof.update(group=group,shot=key,frame=f,control_seconds=control_seconds,trial_seconds=trial_seconds,
               control_sha=sha(ref),trial_sha=sha(trial),accepted=ok,metrics=metrics)
  assert not temp.exists()
  if ok:
   trial.replace(temp);ref.unlink()
  else:
   ref.replace(temp);mode(False)
   proof['trial_file']=trial.name
  write(proof_path,proof)
  log('emission comparison',ok,metrics)
  report.update(emission_selected=mat.cycles.emission_sampling)
  write(output/('pass_%04d.json'%lo),report)
 else:
  draw(temp)
 if temp.stat().st_size>=1000000:
  for quality in [90,84,78]:
   r.image_settings.quality=quality;D.images['Render Result'].save_render(filepath=str(temp),scene=s)
   if temp.stat().st_size<1000000:break
  r.image_settings.quality=94
 assert 0<temp.stat().st_size<1000000
 record=dict(shot=key,frame=f,camera=cam.name,p=loc,q=q,lens=mm,shift=[cam.data.shift_x,cam.data.shift_y],sensor=cam.data.sensor_width,bytes=temp.stat().st_size,sha256=sha(temp),project=plan['sha256'],script=report['script'],device=device,threads=r.threads,emission_sampling=mat.cycles.emission_sampling,emission_check=proof_path.name if proof is not None else None,seconds=round(time.monotonic()-tick,3))
 temp.replace(jpg);write(rec,record);log(key,'frame',f,record['bytes'],'seconds',record['seconds'])
 if time.monotonic()-start>=480:break
log('finished',key,lo,f)
