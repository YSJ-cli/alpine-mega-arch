"""Reconstitute the approved, per-shot transform rather than the parked master camera."""
import bpy, json, math, hashlib, ast, numpy as np
from pathlib import Path
from mathutils import Vector as V,Quaternion,Matrix
import r22_pipeline as pipe
R=Path(__file__).resolve().parents[1]
BASE=pipe.BASE
trailer=BASE/'trailer_r22'
work=BASE.parents[1]/'work'
D=bpy.data
frames={'S02':31,'S03':40,'S04':33,'S05':75,'S06':72}
lookup={'S02':'s02_s05','S03':'s03_v2','S04':'s04_v2','S05':'s02_s05','S06':'s06_v3'}
def read(p):return json.loads(p.read_text('utf-8-sig'))
def apply_rail(scene):
 path=work/'scout_s03_v2_redbox_3s_clay.py'
 fun=next(n for n in ast.parse(path.read_text('utf8')).body if isinstance(n,ast.FunctionDef) and n.name=='rail')
 env=dict(S=scene,D=D,np=np,V=V,math=math)
 exec(compile(ast.Module(body=[fun],type_ignores=[]),str(path),'exec'),env)
 rails=env['rail']()
 for ob in rails:ob.data.materials.append(D.materials['Steel / Zinc and blasted steel'])
 return len(rails)
def aircraft(scene,shot,ref):
 old=['Atlas_Freight','Kestrel.0','Kestrel.1','Kestrel.2','Pika','Pika_Service','Tern']
 if shot=='S03':old.append('Atlas')
 for name in old:
  for obj in [D.objects[name],*D.objects[name].children_recursive]:
   obj.driver_remove('hide_render');obj.hide_render=True
 asset=BASE/'MX_f22_raptor_pbr.blend'
 with D.libraries.load(str(asset),link=False) as (src,dst):
  assert 'F22 / Raptor PBR' in src.collections,src.collections
  dst.collections=['F22 / Raptor PBR']
 group=dst.collections[0];group.hide_render=False
 root=next(o for o in group.all_objects if o.name.startswith('F22_Raptor_Root'))
 assert root.location.length<.001 and len(group.all_objects)>900
 # Transform the whole library collection, including the project's exhaust and ice nuclei.
 jets=ref['jets'] if shot=='S06' else {'F22_'+shot:ref['jet'] if shot=='S03' else ref}
 out=[]
 for key,row in jets.items():
  if not row.get('active',True):continue
  jet=D.objects.new(key,None);scene.collection.objects.link(jet);jet.instance_type='COLLECTION';jet.instance_collection=group
  jet.rotation_mode='QUATERNION';jet.rotation_quaternion=row['rotation_wxyz'];jet.location=row['position']
  bpy.context.view_layer.update()
  error=math.dist(row['position'],jet.matrix_world.translation)
  qdot=abs(jet.matrix_world.to_quaternion().dot(Quaternion(row['rotation_wxyz'])))
  assert error<.001 and qdot>.999999
  out.append(dict(name=key,position=row['position'],rotation=row['rotation_wxyz'],translation_error_m=error,quaternion_dot=qdot))
 return dict(asset=str(asset),sha256=hashlib.sha256(asset.read_bytes()).hexdigest(),group=group.name,parts=len(group.all_objects),instances=out)
def prepare(shot,_loader):
 scene=bpy.context.scene;scene.timeline_markers.clear();scene.render.fps=30;scene.render.fps_base=1
 path,=trailer.rglob(lookup[shot]+'*audit.json')
 report=read(path);assert report['passed']
 f=frames[shot];cut=next(x for x in read(Path('D:/Snowline-Wind-8101583/review/assembly.json'))['cuts'] if x['shot']==shot)
 data=report['shots'][shot] if 'shots' in report else report
 assert len(data['frames'])==cut['frames']
 row=data['frames'][f-1];source=next(row[n] for n in ['src_frame','source_frame','source'] if n in row)
 check=dict(camera_location=row['camera_location'],rotation_wxyz=row.get('camera_rotation_wxyz',row['rotation_wxyz']),lens_mm=row['lens_mm'] if 'lens_mm' in row else report['camera']['lens_mm'])
 meta=dict(shot=shot,F=f,G=cut['start']+f,source=source,document=str(path),expected=check,shutter=row.get('shutter',report['shutter']))
 scene.frame_set(math.floor(source),subframe=source%1)
 # Only the blizzard and the applicable ridge are enabled. Streaks use the new shot camera.
 pipe.visibility(scene,shot,pipe.L4)
 if shot!='S06':
  cam=D.objects.new(shot+' / Wind / F%03d'%f,D.cameras.new(shot+' / 36mm gate'));scene.collection.objects.link(cam)
  cam.data.sensor_width=36;cam.data.sensor_fit='HORIZONTAL';cam.data.lens=check['lens_mm'];cam.data.clip_start=.12 if shot=='S04' else .08;cam.data.clip_end=68000
  cam.rotation_mode='QUATERNION';cam.location=check['camera_location'];cam.rotation_quaternion=check['rotation_wxyz'];scene.camera=cam
  for ob in pipe.pelting(scene):ob.hide_render=True
 if shot=='S03':meta['rail_objects']=apply_rail(scene)
 if shot in ('S03','S04','S06'):meta['aircraft']=aircraft(scene,shot,row)
 if shot=='S05':
  lamp=D.lights.new('Hangar / diffuse sky return','AREA');lamp.energy=60000;lamp.shape='DISK';lamp.size=32;lamp.color=(.67,.81,1)
  obj=D.objects.new('Hangar / diffuse sky return',lamp);scene.collection.objects.link(obj)
  loc=D.objects['Atlas'].matrix_world.translation;obj.location=loc+V((-10,-32,20));obj.rotation_euler=(loc-obj.location).to_track_quat('-Z','Y').to_euler()
 bpy.context.view_layer.update()
 return meta

