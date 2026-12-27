import os, sys, json, time, datetime as dt, hashlib, shutil, ctypes as ct, math, collections
from pathlib import Path
import bpy
from mathutils import Matrix,Vector,Quaternion
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583');V=R/'review';D=bpy.data;C=bpy.context
sys.dont_write_bytecode=True
mode=sys.argv[sys.argv.index('--')+1];K=ct.windll.kernel32;pm=ct.c_size_t();sm=ct.c_size_t();h=ct.c_void_p(-1)
assert K.GetProcessAffinityMask(h,ct.byref(pm),ct.byref(sm)) and pm.value.bit_count()==2 and K.GetPriorityClass(h)==64 and os.environ['CUDA_VISIBLE_DEVICES']=='-1'
start=time.monotonic()
def log(*args):print('V5L',round(time.monotonic()-start,2),*args,flush=True)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text('utf-8-sig'))
def save(path,data):
 tmp=path.with_suffix('.writing');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),'utf8');tmp.replace(path)
def load(p):
 assert 'FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
 C.preferences.filepaths.save_version=0;C.preferences.filepaths.use_auto_save_temporary_files=False;C.preferences.filepaths.temporary_directory=str(R/'tmp')
 s=C.scene;assert len(D.scenes)==1 and s.cycles.device=='CPU' and s.render.threads==2
 return s
src=Path('D:/Snowline-V5-Long-8101583/shot');file=R/'Snowline_OneScene.blend';expected=read(V/'one_ready.json')['validated_sha256'];stamp=file.stat().st_mtime_ns;orig=sha(file)
track=read(src/'motion.json');rows=track['frames'];rig=read(src/'rig_check.json');ID='S02B_V5_LONG'
files={p.name:dict(path=p.as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in [src/'V5_Long.blend',src/'motion.json',src/'rig_check.json']}
assert rig['passed'] and rig['sha']==files['V5_Long.blend']['sha256'] and rig['motion_sha']==files['motion.json']['sha256']
assert track['id']==ID and track['fps']==30 and track['units']=='m' and track['untouched']==[1,360] and track['new']==[361,450] and [r['f'] for r in rows]==list(range(1,451))
backup=R/'archive'/('pre-v5-long-'+orig[:12])/file.name
log('hash',orig,expected==orig)
if mode=='probe':
 backup.parent.mkdir(exist_ok=True)
 if not backup.exists():
  with file.open('rb') as i,backup.open('xb') as o:shutil.copyfileobj(i,o,4*1024*1024)
 assert sha(backup)==orig and file.stat().st_mtime_ns==stamp
 save(V/'S02B_V5_LONG_input.json',dict(id=ID,files=files,rig_hashes_match=True,source_frames=[1,450],fps=30,master=file.as_posix(),initial_sha256=orig,initial_mtime_ns=stamp,same_as_delivered=expected==orig,backup=backup.as_posix(),time=dt.datetime.now().isoformat(),rendered=False))
 s=load(file);log(s.name,s.frame_end,s.frame_current,s.camera.name,len(s.objects),len(D.materials),len(D.meshes))
 for c in D.collections:
  if 'S02B' in c.name or 'F22' in c.name or 'cockpit' in c.name.lower():log('COLL',c.name,len(c.objects),len(c.all_objects),c.hide_viewport,c.hide_render,[x.name for x in c.children][:8],list(c.instance_offset))
 pilot=s.objects[json.loads(s['one_timeline'])['S02B']['camera']];plane=pilot.parent
 for ob in list(D.collections['S02B | cockpit and flight only'].objects)[:12]+[plane,pilot]+list(D.collections['F22 / Flight controls'].objects):
  log('OB',ob.name,ob.type,ob.parent and ob.parent.name,len(ob.children_recursive),ob.hide_viewport,ob.hide_render,ob.instance_collection and ob.instance_collection.name,ob.animation_data and ob.animation_data.action and list(ob.animation_data.action.frame_range),[c.name for c in ob.users_collection],list(ob.location),list(ob.scale))
 log('old plane children',collections.Counter((x.type,tuple(c.name for c in x.users_collection)) for x in plane.children_recursive).most_common(12))
 log('PBR',len(D.collections['F22 / Raptor PBR'].all_objects),[x.name for x in D.collections['F22 / Raptor PBR'].all_objects if any(i in x.name.lower() for i in ['pilot','canopy','cockpit','hud','glass'])][:30]);log('volumes',list(set(v.filepath for v in D.volumes))[:2])
 for f in [474,640,1632,1633,1993]:
  s.frame_set(f);log('at',f,s.camera.name,list(plane.matrix_world.translation),[(ob.name,ob.visible_get(),ob.hide_render) for ob in s.objects if ob.instance_type=='COLLECTION' and ('S02B' in ob.name or 'F22' in ob.name)])
 log('END PROBE')

# Reuse the existing cockpit and airframe. The alternate owns motion and camera offsets only.
A,B=1633,2082
BODY='V5L | 机身动作';HEAD='V5L | 飞行员眼位';TAIL='V5L | 飞离参考点';EYE='V5L | 01 座舱';REAR='V5L | 02 机外';INSTANCE='V5L | 共用机身与座舱';MARK=ID+' | HOLD';COL='01 | V5 加长备选 · 1633–2082';SOURCE='V5L | 原机共享集合';CON='V5L | 仅在加长段使用'
alt_path=R/'Snowline_OneScene_V5_candidate.blend';pre=V/'S02B_V5_LONG_before.json';proof=V/'S02B_V5_LONG_checked.json'
startinfo=read(V/'S02B_V5_LONG_input.json')
def rig_of(s):
 c=D.collections['S02B | cockpit and flight only'];pilot=s.objects[json.loads(s['one_timeline'])['S02B']['camera']];body=pilot.parent;pieces=sorted([o for o in c.objects if o.instance_type=='COLLECTION'],key=lambda o:o.name)
 assert len(pieces)==2 and body.parent is None and all(o.instance_collection.instance_offset.length<1.e-7 for o in pieces)
 return body,pilot,pieces,list(D.collections['F22 / Flight controls'].objects)
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode('utf8')).hexdigest()
def curves(ob):
 a=ob.animation_data.action
 for layer in a.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for fc in bag.fcurves:yield fc
def fingerprint(o):
 return digest([(fc.data_path,fc.array_index,fc.extrapolation,[(list(pt.co),pt.interpolation,list(pt.handle_left),list(pt.handle_right)) for pt in fc.keyframe_points]) for fc in curves(o)])
def shotdata(s):
 assert s.frame_start==1 and s.render.fps==30 and s.render.fps_base==1 and not s.use_preview_range
 shots=json.loads(s['one_timeline']);assert len(shots)==12 and shots['S02B']['held'] and s['protected_shot']=='S02B'
 body,pilot,old,ext=rig_of(s)
 marks=sorted([[m.frame,m.name,m.camera.name] for m in s.timeline_markers if m.frame<A]);assert len(marks)==12
 act={o.name:fingerprint(o) for o in [body,pilot,*old,*ext]}
 mats=sorted((ma.name, len(ma.node_tree.nodes) if ma.node_tree else 0, len(ma.node_tree.links) if ma.node_tree else 0) for ma in D.materials)
 meshes=sorted((me.name,len(me.vertices),len(me.polygons),[ma.name if ma else '' for ma in me.materials]) for me in D.meshes)
 refs=sorted((o.name,o.data.name,[ms.material.name if ms.material else '' for ms in o.material_slots]) for o in D.objects if o.type=='MESH')
 return dict(scene=s.name,world=s.world.name,original_timeline_sha256=digest(s['one_timeline']),original_markers=marks,original_flight_tracks=act,materials=len(mats),material_node_counts_sha256=digest(mats),meshes=len(meshes),mesh_topology_and_slots_sha256=digest(meshes),mesh_object_bindings_sha256=digest(refs),volumes=sorted([v.filepath for v in D.volumes]),vehicles=sorted(o.name for o in s.objects if o.name.startswith('Unit ')),config=[s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage,s.render.engine,s.render.filepath,s.render.fps,s.render.fps_base])
def mat(m):return [list(r) for r in m]
def err(a,b):return max(abs(x-y) for ar,br in zip(a,b) for x,y in zip(ar,br))
def baseline(s,prev=None):
 out={};body,pilot,old,ext=rig_of(s);shots=json.loads(s['one_timeline']);testframes={v['frame'] for v in shots.values()}|{240,241,492,493,600,601,1080,1081,1578,1579,1631,1632};log('checking original camera samples',len(testframes))
 for f in sorted(testframes):
  s.frame_set(f);k=next(k for k,r in shots.items() if r['start']<=f<=r['end']);cam=s.camera
  assert cam.name==shots[k]['camera'] and cam.get('shot_id')==k,(f,cam.name,k)
  d=dict(shot=k,camera=cam.name,lens=cam.data.lens,view=mat(cam.matrix_world),plane=mat(body.matrix_world),vehicle=mat(s.objects['Unit 313'].matrix_world),visible=[[o.visible_get(),o.hide_render] for o in [*old,*ext]])
  if prev:
   p=prev[str(f)];assert all(p[key]==d[key] for key in ['shot','camera','lens','visible']),(f,k)
   for key in ['view','plane','vehicle']:assert err(p[key],d[key])<1.e-6,(f,k,key,err(p[key],d[key]))
   assert not s.objects[INSTANCE].visible_get() and s.objects[INSTANCE].hide_render and body.constraints[CON].influence==0
  out[str(f)]=d
 return out
def motion(o,key):
 o.rotation_mode='QUATERNION';last=None
 for r in rows:
  m=Matrix(r[key]);q=m.to_quaternion().normalized();f=r['f']+1632
  if last is not None and q.dot(last)<0:q.negate()
  last=q.copy();o.location=m.translation;o.rotation_quaternion=q
  for p in ['location','rotation_quaternion']:assert o.keyframe_insert(data_path=p,frame=f,group=ID)
 o.animation_data.action.name='V5L | '+key+' | 1633-2082'
 for fc in curves(o):
  assert len(fc.keyframe_points)==450
  for pt in fc.keyframe_points:pt.interpolation='LINEAR'
  fc.extrapolation='CONSTANT';fc.update()
def attach(s):
 assert s.frame_end==1632 and not s.get('one_alternates') and len(s.timeline_markers)==12 and not D.collections.get(COL)
 body,pilot,old,ext=rig_of(s);log('rig',body.name,len(body.children_recursive),[o.name for o in old]);assert len(body.children_recursive)==rig['parts']
 col=D.collections.new(COL);s.collection.children.link(col);col.color_tag='COLOR_04'
 def obj(name,data=None,parent=None):
  assert not D.objects.get(name);o=D.objects.new(name,data);col.objects.link(o)
  if parent:o.parent=parent;o.matrix_parent_inverse=Matrix.Identity(4)
  if not data:o.empty_display_size=.16
  return o
 control=obj(BODY);head=obj(HEAD,parent=control);rearpt=obj(TAIL)
 for o,key in [(control,'body'),(head,'local'),(rearpt,'rear')]:motion(o,key)
 # The two parts refer to the very same objects as the original S02B. No registration transform.
 pair=D.collections.new(SOURCE)
 for o in old:pair.children.link(o.instance_collection)
 group=obj(INSTANCE);group.instance_type='COLLECTION';group.instance_collection=pair;group.hide_select=True
 control['v5_enabled']=0.;control['motion_sha256']=rig['motion_sha'];control['reference_space']='R22.1 world / identity registration'
 for f,on in [(1,False),(A-1,False),(A,True),(B,True),(B+1,False)]:
  control['v5_enabled']=float(on);assert control.keyframe_insert(data_path='["v5_enabled"]',frame=f,group='V5 switch')
  for path in ['hide_viewport','hide_render']:
   setattr(group,path,not on);assert group.keyframe_insert(data_path=path,frame=f,group='V5 switch')
 for o in [control,group]:
  for fc in curves(o):
   if fc.data_path not in ['location','rotation_quaternion']:
    for pt in fc.keyframe_points:pt.interpolation='CONSTANT'
    fc.update()
 con=body.constraints.new('COPY_TRANSFORMS');con.name=CON;con.target=control;con.target_space='WORLD';con.owner_space='WORLD';con.mix_mode='REPLACE';con.influence=0.
 driver=con.driver_add('influence').driver;driver.type='AVERAGE';variable=driver.variables.new();variable.type='SINGLE_PROP';variable.targets[0].id=control;variable.targets[0].data_path='["v5_enabled"]'
 def camera(name,parent,mm):
  data=D.cameras.new(name);data.sensor_width=36;data.sensor_fit='HORIZONTAL';data.lens=mm;data.clip_start=.012;data.clip_end=68000;data.display_size=.10;data.dof.use_dof=False
  o=obj(name,data,parent);o['alternate_id']=ID;o['held']=True;o['original_offset']='Location and rotation = 0';return o
 eye=camera(EYE,head,track['pilot_lens_mm']);rear=camera(REAR,rearpt,36.)
 s.frame_end=B;mk=s.timeline_markers.new(MARK,frame=A);mk.camera=eye
 meta=dict(shot=ID,source=files['motion.json']['path'],sha256=rig['motion_sha'],start=A,end=B,frame=1868,source_F=236,fps=30,held=True,render_authorized=False,body=control.name,existing_body=body.name,eye_parent=head.name,camera=eye.name,optional_camera=rear.name,climb_start=1993,source_offset=1632)
 s['one_alternates']=json.dumps({ID:meta},ensure_ascii=False);s['FRAME_'+ID]=1868
 note=D.texts.new('01 读我 · V5 加长备选');note.write('白模动作稿，未定稿。S02B 和加长备选均停渲。\n1633–2082 为连续 15 秒备选，侧望 1868，新增爬升 1993–2082。\n默认 V5L | 01 座舱，V5L | 02 机外仅供选位。两个相机本身无关键帧，可以直接移动、旋转或调焦距。\n修改 V5L | 机身动作只影响这条备选。机身和座舱使用场景原有部件。\n正式 12 镜范围仍为 1–1632。')
 s.frame_set(1868);C.view_layer.update();assert s.camera==eye and body.constraints[CON].influence==1. and group.visible_get() and not group.hide_render
 for scr in D.screens:
  for area in scr.areas:
   if area.type=='VIEW_3D':
    v=area.spaces.active;v.use_local_camera=False;v.clip_start=.012;v.clip_end=68000;v.region_3d.view_perspective='CAMERA';v.overlay.show_overlays=False;v.shading.type='SOLID';v.shading.color_type='MATERIAL'
 log('built',len(s.timeline_markers),s.camera.name,body.constraints[CON].influence,err(body.matrix_world,rows[235]['body']),err(eye.matrix_world,rows[235]['eye']))
 assert err(body.matrix_world,rows[235]['body'])<.002 and err(eye.matrix_world,rows[235]['eye'])<.002
if mode=='attach':
 assert orig==startinfo['initial_sha256'] and stamp==startinfo['initial_mtime_ns'] and files==startinfo['files'] and backup.is_file() and not alt_path.exists()
 s=load(file);log('read base',s.name,s.frame_end);before=shotdata(s);samples=baseline(s);save(pre,dict(source_sha=orig,snapshot=before,samples=samples));attach(s)
 assert shotdata(s)==before
 log('saving candidate');assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(alt_path),copy=True,compress=True,relative_remap=False)
 log('saved',alt_path.stat().st_size)


if mode=='verify':
 prior=read(pre);assert prior['source_sha']==orig==startinfo['initial_sha256'] and files==startinfo['files']
 s=load(alt_path);log('reopen',s.name,s.frame_current,s.camera.name,s.frame_end)
 assert s.frame_end==B and s.frame_current==1868 and len(s.timeline_markers)==13 and s.camera==s.objects[EYE]
 now=shotdata(s);different=[k for k in now if now[k]!=prior['snapshot'][k]];log('original diff',different)
 assert not different,different
 body,pilot,old,ext=rig_of(s);group=s.objects[INSTANCE];control=s.objects[BODY];eye=s.objects[EYE];rear=s.objects[REAR]
 assert set(group.instance_collection.children)=={o.instance_collection for o in old} and not group.parent and group.matrix_world==Matrix.Identity(4)
 assert not eye.animation_data and not rear.animation_data and len(ext)==4
 assert len([m for m in s.timeline_markers if m.frame>=A])==1 and s.timeline_markers[MARK].camera==eye and s.timeline_markers[MARK].frame==A
 meta=json.loads(s['one_alternates'])[ID];assert meta['held'] and not meta['render_authorized'] and 'S02B' in read(V/'scope.json')['held']
 assert abs(eye.data.lens-track['pilot_lens_mm'])<.0001 and abs(rear.data.lens-36.)<.0001
 oldcheck=baseline(s,prior['samples']);log('original matched',len(oldcheck))
 maxerr={k:[0.,0.] for k in ('body','eye','rear','local')};checks={};counts={};motion_deltas=[]
 objs={ob.name:ob for child in group.instance_collection.children for ob in child.all_objects if ob.type=='MESH'}
 weather=[s.objects[v['object']] for v in read(V/'one_weather.json').values()];vehicles=[s.objects[n] for n in now['vehicles']];last=None
 for r in rows:
  f=r['f']+1632;s.frame_set(f);assert s.camera==eye and group.visible_get() and not group.hide_render and body.constraints[CON].influence==1.,f
  assert all(not o.visible_get() and o.hide_render for o in old+ext),f
  assert not any(o.visible_get() or not o.hide_render for o in weather),f
  for key,wm in [('body',body.matrix_world),('eye',eye.matrix_world),('rear',rear.matrix_world),('local',s.objects[HEAD].matrix_basis)]:
   target=r[key];dst=math.dist(wm.translation,[a[3] for a in target[:3]]);ang=max(abs(wm[i][j]-target[i][j]) for i in range(3) for j in range(3))
   maxerr[key][0]=max(maxerr[key][0],dst);maxerr[key][1]=max(maxerr[key][1],ang)
   assert dst<.002 and ang<.00001,(f,key,dst,ang)
  if last is not None and f>=1993:motion_deltas.append(math.dist(last,body.matrix_world.translation))
  last=tuple(body.matrix_world.translation)
  if f in (1633,1868,1992,1993,2082):
   dg=C.evaluated_depsgraph_get();inst=collections.Counter();other=[];anchor=None
   for it in dg.object_instances:
    if not it.is_instance or it.object.original.name not in objs:continue
    if it.parent and it.parent.original==group:
     inst[it.object.original.name]+=1
     if anchor is None:
      ob=it.object.original;anchor=ob.name;assert err(it.matrix_world,ob.evaluated_get(dg).matrix_world)<.002,(f,anchor)
    else:other.append(it.object.original.name)
   log('instanced',f,len(inst),len(other),max(inst.values(),default=0));assert len(inst)>1000 and max(inst.values())==1 and not other,(f,len(inst),other[:3])
   checks[str(f)]=dict(source=r['f'],camera=s.camera.name,body=list(body.matrix_world.translation),eye=list(eye.matrix_world.translation),rear=list(rear.matrix_world.translation),single_instance_meshes=len(inst),other_airframe_instances=len(other),sample_mesh=anchor,vehicle_313=list(s.objects['Unit 313'].matrix_world.translation))
  if r['f']%75==0:log('verified',r['f'],maxerr)
 s.frame_set(B+1);assert not group.visible_get() and group.hide_render and body.constraints[CON].influence==0.
 s.frame_set(1868);prevpos=eye.matrix_world.copy();before_body=body.matrix_world.copy();eye.location.x=.125;C.view_layer.update();delta=math.dist(prevpos.translation,eye.matrix_world.translation);assert abs(delta-.125)<.001 and err(before_body,body.matrix_world)<.00001
 eye.location.x=0.;C.view_layer.update();assert err(eye.matrix_world,prevpos)<.00001
 mk=s.timeline_markers[MARK];mk.camera=rear;s.frame_set(1993);assert s.camera==rear;mk.camera=eye;s.frame_set(1632);assert s.camera.get('shot_id')=='T12';s.frame_set(1633);assert s.camera==eye
 log('camera offset and switch OK',delta);assert sha(backup)==orig and sha(file)==orig and file.stat().st_mtime_ns==stamp
 report=dict(id=ID,version=1,stage='白模动作稿，未定稿',reopened=True,passed=True,blender=bpy.app.version_string,scene_count=len(D.scenes),scene=s.name,world=s.world.name,source_files=files,base_sha256=orig,backup=backup.as_posix(),candidate=alt_path.as_posix(),bytes=alt_path.stat().st_size,sha256=sha(alt_path),original_shots=12,original_range=[1,1632],original_markers_unchanged=True,original_timeline_unchanged=True,original_samples_checked=sorted(map(int,oldcheck)),original_mesh_material_bindings_unchanged=True,materials=now['materials'],meshes=now['meshes'],vehicles=len(vehicles),alternate=meta,frames_checked=len(rows),cuts_within_alternate=0,source_V5=[1633,1992],climb=[1993,2082],world_registration='identity',max_errors_position_m_and_rotation_component=maxerr,airframe_controls_visible=1,shared_collections=[o.instance_collection.name for o in old],camera_offset_test_m=delta,optional_camera_swap_test=True,tests_restored_without_save=True,samples=checks,climb_distance_m=sum(motion_deltas),rendered=False,visual_review=False,render_queue_started=False,held=['S02B',ID],limitations=['加长段未增加专用暴雪、风挡光学、撞雪及融水效果。','车辆延续原时间线末态，未新增车流动作。','未进行视觉验收。'],verified_at=dt.datetime.now().isoformat())
 save(proof,report);log('PASS',report['sha256'],maxerr)

