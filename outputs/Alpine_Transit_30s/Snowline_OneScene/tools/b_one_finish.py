from pathlib import Path
import bpy,sys,os,hashlib,ctypes as c,datetime as dt,json,math
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583');sys.path.insert(0,str(R/'tools'));sys.dont_write_bytecode=True
import one_master as m
V=R/'review';D=bpy.data;C=bpy.context;K=c.windll.kernel32;pm=c.c_size_t();sm=c.c_size_t();h=c.c_void_p(-1)
assert K.GetProcessAffinityMask(h,c.byref(pm),c.byref(sm)) and pm.value.bit_count()==2 and K.GetPriorityClass(h)==64 and os.environ['CUDA_VISIBLE_DEVICES']=='-1'
old=m.read(V/'one_scene.json');file=m.dst;assert old['sha256']==m.sha(file)=='6665bc9e3d6ca213b90e35362532316566229c075dd692fe2651ae5ebbc78d5d'
assert not (V/'one_ready.json').exists();shots=m.cameras.info();fleet=m.read(V/'one_traffic.json');flight=m.read(V/'one_flight.json');weather=m.read(V/'one_weather.json')
for key,row in old['shots'].items():shots[key]['camera']=row['camera']
s=m.load(file);assert len(D.scenes)==1
cam=s.objects[shots['S01']['camera']];s.frame_set(78);C.view_layer.update();assert s.camera==cam
orig=s.objects['S01 / OTS Explorer'];assert abs(orig.data.sensor_width-51.5)<.001
old_sw=cam.data.sensor_width;cam.data.sensor_width=orig.data.sensor_width;cam.data.clip_start=orig.data.clip_start;cam.data.clip_end=orig.data.clip_end
snow=s.objects[weather['S01']['object']];assert snow.parent==cam;snow.scale.x*=cam.data.sensor_width/old_sw;snow.scale.y*=cam.data.sensor_width/old_sw
shots['S01']['sw']=cam.data.sensor_width;shots['S01']['clip']=[cam.data.clip_start,cam.data.clip_end]
rows=json.loads(s['one_timeline']);rows['S01']['sw']=cam.data.sensor_width;rows['S01']['clip']=shots['S01']['clip'];s['one_timeline']=json.dumps(rows,ensure_ascii=False)
# Only keep the main edit camera in the camera view. The other original source cameras remain available for inspection.
for screen in D.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   space=area.spaces.active;space.use_local_camera=False;space.region_3d.view_perspective='CAMERA';space.overlay.show_overlays=False
s.frame_set(1498);C.view_layer.update();assert s.camera.get('shot_id')=='T09'
assert all(not o.library and not o.data.library for o in s.objects['Unit 313'].children_recursive if o.type=='MESH')
assert all(not v.library for v in D.volumes)
print('READY TO SAVE',cam.data.sensor_width,old_sw,flush=True)
tmp=R/'tmp/OneScene_sensor.blend';m.store(tmp);s=m.load(tmp);print('REOPEN',s.name,flush=True)
assert len(D.scenes)==1 and len(s.timeline_markers)==12 and s.frame_end==1632
assert abs(s.objects[shots['S01']['camera']].data.sensor_width-51.5)<.00001
report=m.validate(s,shots,fleet,flight)
# Test one material edit in the evaluated dependency graph, without saving the test state.
part=s.objects[report['same_mesh_across_cameras']['T09']['object']];paint=next(slot.material for slot in part.material_slots if slot.material and slot.material.name=='R4 | Door');base=paint.diffuse_color[:];tag=(.073,.27,.39,1.);checks={}
try:
 paint.diffuse_color=tag;paint.update_tag()
 for key,row in shots.items():
  s.frame_set(row['frame']);C.view_layer.update();assert s.camera.get('shot_id')==key
  assert s.objects['Unit 313'].name=='Unit 313'
  if key.startswith('T'):
   dg=C.evaluated_depsgraph_get();q=part.evaluated_get(dg);slot=next(ms for ms in q.material_slots if ms.material and ms.material.name==paint.name);assert slot.material.original==paint and math.dist(slot.material.diffuse_color,tag)<1.e-5
   checks[key]=dict(frame=row['frame'],mesh=part.data.name,material=paint.name,visible=bool(part.visible_get()),verified=True)
finally:paint.diffuse_color=base;paint.update_tag();C.view_layer.update()
assert math.dist(base,paint.diffuse_color)<1.e-6 and len(checks)==5
vols={v.name:[g.name for g in v.grids] if v.grids.load() else [] for v in D.volumes};assert len(vols)>=17 and all('density' in g for g in vols.values()),vols
report.update(file=file.as_posix(),bytes=tmp.stat().st_size,sha256=m.sha(tmp),time=dt.datetime.now().isoformat(),blender=bpy.app.version_string,external_volumes=sorted({v.filepath for v in D.volumes}),sensor_width_s01=51.5,material_link_check=checks,material_restored=True,volumes_checked=len(vols),timeline_frames=s.frame_end,all_cameras_checked=True)
assert m.sha(file)==old['sha256'];archive=R/'archive/one_before_sensor';archive.mkdir(exist_ok=True);copy=archive/file.name
if not copy.exists():os.link(file,copy)
assert m.sha(copy)==old['sha256'];tmp.replace(file);m.save(V/'one_scene.json',report);print('LINK OK',len(checks),report['bytes'],report['sha256'],flush=True)

