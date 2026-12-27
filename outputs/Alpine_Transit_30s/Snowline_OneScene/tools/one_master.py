import sys,json,os,math,time,ctypes as c,hashlib,types,datetime as dt
from pathlib import Path
import bpy
from mathutils import Vector,Quaternion
R=Path.cwd();V=R/'review';D=bpy.data;C=bpy.context;W=Path('D:/alpine-mega-arch/work');sys.path.insert(0,str(W));sys.dont_write_bytecode=True
import one_cameras as cameras,one_traffic,one_flight
source=R/'S02_Unified_T09.blend';dst=R/'Snowline_OneScene.blend';temp=R/'tmp/OneScene_candidate.blend';checkpoint=R/'tmp/OneScene_motion.blend'
start=time.monotonic()
def log(*a):print('MASTER',round(time.monotonic()-start,2),*a,flush=True)
def read(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,obj):
 t=p.with_suffix('.part');t.write_text(json.dumps(obj,ensure_ascii=False,indent=1,allow_nan=False,default=lambda x:x.tolist()),'utf8');t.replace(p)
def sha(p):
 with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def load(path):
 assert 'FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
 s=C.scene;s.cycles.device='CPU';s.cycles.denoising_use_gpu=False;s.render.threads_mode='FIXED';s.render.threads=2;s.render.compositor_device='CPU';s.render.fps=30;s.render.fps_base=1.;s.render.engine='CYCLES';C.preferences.filepaths.save_version=0;C.preferences.filepaths.use_auto_save_temporary_files=False
 assert len(D.scenes)==1 and s.world.name=='Oxygen'
 return s
def store(path):
 assert path.parent==R/'tmp';assert len(D.scenes)==1
 assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(path),copy=True,compress=True,relative_remap=False)
 log('SAVED',path,path.stat().st_size)
def explorer(s):
 p=W/'scout_s01_v3_6s_preview.py';mod=types.ModuleType('s01_in_master');mod.__file__=str(p)
 code=p.read_text('utf8').replace("TMP = ROOT / '.tmp_s01_v3_6s'","TMP = Path('D:/Snowline-Final-1K-8101583/tmp')").replace(' == 0x4000',' == 64').replace('for k in REDIRECT)','for k in ("TEMP","TMP","BLENDER_USER_CACHE"))').replace('Path(D.filepath).resolve()==MASTER',"Path(D.filepath).resolve() in (Path('D:/Snowline-Final-1K-8101583/S02_Unified_T09.blend'),Path('D:/Snowline-Final-1K-8101583/tmp/OneScene_motion.blend'))").replace('self.t = self.mul(self.add(clock,-FIRST),1/(STEP*FPS))','self.t = self.mul(self.add(clock,-1.),1/FPS)')
 exec(compile(code,str(p),'exec'),vars(mod));stage=mod.prepare();log('S01 cloth',len(stage.scarf))
 for o in [D.objects[n] for n in ('Whip','Jacket hem','OTS · Look / crown') if n in D.objects]:
  for fc in cameras.curves(o):
   for k in fc.keyframe_points:
    x=k.co.x;l=k.handle_left.x;r=k.handle_right.x;k.co.x=1+(x-mod.FIRST)/mod.STEP;k.handle_left.x=1+(l-mod.FIRST)/mod.STEP;k.handle_right.x=1+(r-mod.FIRST)/mod.STEP
   fc.update()
 for ob in stage.rigs:ob.hide_render=True;ob.hide_viewport=True
 for ob in stage.snow:cameras.select_range(ob,1,180)
 return dict(scarf=[o.name for o in stage.scarf],crystals=stage.counts,root=stage.root.name)
def set_time(s,k,row):
 s.frame_set(row['frame']);C.view_layer.update();o=s.objects[row['camera']];assert s.camera==o,(k,s.camera.name,o.name);return o
def weather(s,shots,flight):
 import squall,pv_air
 weather={};old=s.objects.get('Wind / snow exposure T09')
 if old:old.name='Archived camera snow - off';old.hide_render=True;old.hide_viewport=True
 for k,row in shots.items():
  if row['held']:continue
  cam=set_time(s,k,row);desc=dict(shot=k,F=row['F'],shutter=row['shutter'])
  if k in ('S03','S04'):
   desc['aircraft']=dict(instances=[dict(name=flight['main'])]);data=pv_air.apply(s,k,desc);ob=D.objects[data['object']]
  else:
   data=squall.scatter(k,desc);ob=D.objects['Wind / snow exposure '+k]
  cameras.select_range(ob,row['start'],row['end']);weather[k]=dict(data,object=ob.name)
 return weather
def cameras_report(s,shots):
 out={};log('camera checks')
 for k,row in shots.items():
  o=set_time(s,k,row);ref=row['poses'][row['F']-1];err=math.dist(o.matrix_world.translation,ref['p']);dot=abs(o.matrix_world.to_quaternion().dot(Quaternion(ref['q'])));mm=o.data.lens
  log(k,row['frame'],o.name,err,dot,mm);assert err<.002 and dot>.999998,(k,err,dot)
  if not row['held']:assert abs(mm-ref['l'])<.002,(k,mm,ref['l'])
  out[k]=dict({key:v for key,v in row.items() if key!='poses'},expected=dict(camera_location=ref['p'],rotation_wxyz=ref['q'],lens_mm=mm),camera_error_m=err,rotation_dot=dot)
 return out
def motion(s):
 import common_scene
 common_scene.init(s);s.frame_end=1632
 t=one_traffic.build(s);log('fleet',t['unique']);save(V/'one_traffic.json',t)
 f=one_flight.build(s);log('jets',f['main']);save(V/'one_flight.json',f)
 return t,f
def configure(s,rows):
 s.name='雪线巨拱 | ONE';s.frame_start=1;s.frame_end=1632;s.frame_step=1;s.use_preview_range=False;s.render.filepath='//stage/manual_';s.render.resolution_x=1024;s.render.resolution_y=576;s.render.resolution_percentage=100;s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=98;s.render.use_sequencer=False;s.render.use_border=False
 s['one_scene_version']='8101583.1';s['hero_vehicle']='Unit 313';s['protected_shot']='S02B';s['shared_project']='Snowline_OneScene.blend';s['source_scene']='S02';s['one_timeline']=json.dumps(rows,ensure_ascii=False)
 s.frame_set(rows['T09']['frame']);s.camera=s.objects[rows['T09']['camera']];C.view_layer.update()
 for scr in D.screens:
  for area in scr.areas:
   if area.type=='VIEW_3D':
    v=area.spaces.active;v.clip_start=.02;v.clip_end=80000;v.region_3d.view_perspective='CAMERA';v.overlay.show_overlays=False;v.shading.type='SOLID';v.shading.color_type='MATERIAL'
 lines=['雪线巨拱 ｜ 单场景编辑','在时间线切换分镜。所有机位拍摄同一份建筑、车辆和飞机。','车辆按车号搜索 Unit 313、Unit 241、Unit 632。改车身网格用编辑模式。改车位用车根动作，整体偏移可以用增量变换。','飞机原型在 F22 / Edit prototype here。四架共用同一个原型。','S02B 镜头只作轨迹参考，保持停渲。1–1080 为主片，1081–1632 为货车保留镜头。','已导出的 JPG 为静帧，修改后按需重渲。','']
 for k,r in rows.items():lines.append('%s     %04d–%04d     看图帧 %04d    %s'%(k,r['start'],r['end'],r['frame'],r['camera']))
 text=D.texts.new('00 读我 · 单场景');text.write(chr(10).join(lines))
 (V/'one_scene.md').write_text((chr(10)*2).join(lines),'utf8')
def validate(s,shots,traffic,flight):
 assert len(D.scenes)==1 and len(s.timeline_markers)==12 and s.world.name=='Oxygen';rows=cameras_report(s,shots)
 assert len({m.camera.name for m in s.timeline_markers})==12
 assert all(s.objects.get('Junction '+n) is None for n in ('313','241','632'))
 assert all(s.objects[n].instance_collection==D.collections[flight['group']] for n in [flight['main']]+flight['others'])
 assert len([o for o in s.objects if o.name=='Unit 313'])==1
 obj=s.objects['Unit 313'];panel=next(o for o in sorted(obj.children_recursive,key=lambda o:o.name) if o.type=='MESH' and not o.hide_render and any(x.material and x.material.name=='R4 | Door' for x in o.material_slots))
 mesh=panel.data;v=mesh.vertices[0];orig=v.co.copy();delta=Vector((.0125,0,0));v.co=orig+delta;mesh.update();mesh.update_tag();C.view_layer.update();measure={}
 try:
  for k,row in rows.items():
   if not k.startswith('T'):continue
   cam=set_time(s,k,row);car=s.objects['Unit 313'];ref=traffic['checks_313'][k]['expected'];err=math.dist(car.matrix_world.translation,ref);assert err<.001,(k,err)
   part=s.objects[panel.name];assert part.data==mesh and part==panel and car==obj and not part.hide_render
   actual=part.data.vertices[0].co.copy();diff=(actual-orig).length;assert abs(diff-.0125)<.00001
   measure[k]=dict(frame=row['frame'],camera=cam.name,car_error_m=err,vertex_delta_m=diff,object=part.name,mesh=part.data.name)
 finally:v.co=orig;mesh.update();mesh.update_tag();C.view_layer.update()
 assert len(measure)==5 and (v.co-orig).length<1.e-6
 return dict(reopened=True,scene=s.name,scene_count=len(D.scenes),camera_markers=len(s.timeline_markers),vehicles=traffic['unique'],shared_vehicle_ids=traffic['shared'],same_mesh_across_cameras=measure,restored=True,aircraft_instances=4,aircraft_data=flight['group'],held=['S02B'],rendered=False,shots=rows)
def run():
 K=c.windll.kernel32;pm=c.c_size_t();sm=c.c_size_t();h=c.c_void_p(-1);assert K.GetProcessAffinityMask(h,c.byref(pm),c.byref(sm)) and pm.value.bit_count()==2 and K.GetPriorityClass(h)==64
 assert not dst.exists(), 'Refusing to overwrite an editable project';shots=cameras.info();log('clock',[(k,r['frame']) for k,r in shots.items()]);assert sha(source)==read(V/'surface_audit.json')['shared_sha256']
 if checkpoint.is_file() and (V/'one_flight.json').exists():
  s=load(checkpoint);traffic=read(V/'one_traffic.json');flight=read(V/'one_flight.json');log('resume from motion')
 else:
  s=load(source);traffic,flight=motion(s);store(checkpoint)
 # Construct the same S01 clothing and body snow, using only the in-memory master.
 cloth=R/'tmp/OneScene_cloth.blend'
 if cloth.exists():s=load(cloth)
 else:
  log('S01 prep');hero=explorer(s);save(V/'one_explorer.json',hero);store(cloth)
 log('Cameras');cameras.build(s,shots);rows=cameras_report(s,shots);log('snow');w=weather(s,shots,flight);save(V/'one_weather.json',w)
 configure(s,rows);store(temp);s=load(temp);log('reopened');out=validate(s,shots,traffic,flight);out.update(file=dst.as_posix(),bytes=temp.stat().st_size,sha256=sha(temp),time=dt.datetime.now().isoformat(),blender=bpy.app.version_string,external_volumes=sorted({x.filepath for x in D.volumes}))
 assert not dst.exists();temp.rename(dst);save(V/'one_scene.json',out);log('SINGLE SCENE VERIFIED',dst,out['bytes'],out['sha256'])

