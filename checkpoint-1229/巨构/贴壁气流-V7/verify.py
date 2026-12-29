import bpy as b,sys,math,numpy as np,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from model import *
s=b.context.scene;d=b.data
large=Path(d.filepath).name==full
col=d.collections[root]
assert not col.hide_viewport and not col.hide_render
assert len(col.all_objects)==len(items)>183
assert len(col.children)==15
assert s.render.fps==30 and not d.libraries and s.frame_current==752
assert s.cycles.volume_biased and s.cycles.volume_max_steps>=384 and abs(s.cycles.volume_step_rate-.75)<.00001
assert (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)==(1600,900,100)
assert len([e for e in items if e['group']==1])==7 and len([e for e in items if e['group']==2])==6
assert len([e for e in items if e['group']==12])==8
assert 'SL07 · 近景保护' in d.node_groups
if large:
 baseline=read(P/'scene-v5.json')
 assert s.camera.name==baseline['camera'] and sorted([o.name for o in d.lights])==baseline['lights']
 assert sorted([a.name for a in d.actions])==baseline['actions']
 assert [[m.name,m.frame,m.camera.name if m.camera else '']for m in s.timeline_markers]==baseline['markers']
 for actor,matrix in baseline['actors'].items():assert np.max(abs(np.array(d.objects[actor].matrix_world)-matrix))<.0004

assert s.cycles.transparent_max_bounces>=128
missing=[x.name for x in [*d.images,*d.volumes] if getattr(x,'source','FILE')=='FILE' and x.filepath and not x.packed_file and not Path(b.path.abspath(x.filepath)).is_file()]
assert not missing,missing
npack=len([x for x in d.images if x.packed_file])
vpack=len([x for x in d.volumes if x.packed_file])
assert npack==(220 if large else 2)
assert vpack==(17 if large else 0)
if large:
 for name in ['SL_AIR_01 | 贴壁流雾','SL_AIR_04 | 横风 · 沿壁飞雪','SL_AIR_05 | 横风 · 贴壁雪雾','SL05 · 水面试镜底板（独立开关）']:
  assert d.collections[name].hide_render and d.collections[name].hide_viewport
 assert len(s.timeline_markers)==13 and s.camera.name=='S04 | 拍摄机位'
 assert len(d.collections['SL07 · 十二处试片机位'].objects)==12
 for i,(k,st,num,name)in enumerate(shots,1):
  o,=[o for o in d.collections['SL07 · 十二处试片机位'].objects if o.name.startswith('V7.%02d · '%i)]
  print(o.name,flush=True)
  target=shot(k)
  assert np.max(abs(np.array(o.matrix_world)-target['matrix']))<.001
  assert o.data.lens==target['lens']
 assert s.objects['Explorer | 1.75 m | +Y'] and s.objects['EXPLORER-07.Root'] and s.objects['SALVAGE-04.Root']
 car=s.objects['SL 313 / 02_Salvage.Root']
 print('convoy',car.animation_data,car.parent,len(car.constraints),car.matrix_world.translation,flush=True)
 assert abs(car.matrix_world.translation.x+332.5721)<.01
 gdata=read(V/'wind-applied.json')
 for v in gdata['volumes']:
  assert abs(d.objects[v['name']].rotation_euler.z*180/np.pi-v['yaw_deg'])<.0001
g=d.node_groups['SL07 · 横风积分与总控']
controls={k:g.nodes[k].outputs[0].default_value for k in ('Speed','Density','Eddy','Gust','WindMS')}
assert controls==dict(Speed=6,Density=.5,Eddy=1,Gust=1,WindMS=31)
times=[]
for f in ([752] if large else [1,25,26,27,87,752,765,2082]):
 if s.frame_current!=f:s.frame_set(f)
 b.context.view_layer.update()
 val=g.nodes['Time'].outputs[0].default_value
 assert val==f,(f,val)
 assert g.animation_data.drivers[0].driver.is_valid
 times.append(val)
material=d.materials['SL07 · 雪雾 | 三维消光']
coeff=next(n for n in material.node_tree.nodes if n.type=='VOLUME_COEFFICIENTS')
assert not any(coeff.inputs['Scatter Coefficients'].default_value)
assert coeff.inputs['Absorption Coefficients'].is_linked and coeff.inputs['Emission Coefficients'].is_linked
fprints=[]
for o,e in zip(sorted(col.all_objects,key=lambda o:o['编号']),sorted(items,key=lambda e:e['no'])):
 assert o['编号']==e['no'] and not o.hide_render and o.active_material==material,(o.name,o['编号'],e['no'],o.hide_render,o.active_material)
 assert np.max(abs(np.array(o.location)-e['origin']))<.0002
 assert abs(o['sl_rate']-e['v3'])<.0001 and abs(o['sl_gain']-factor(e))<.0001
 assert abs(o.rotation_euler.z-math.atan2(e['axis'][1],e['axis'][0]))<.00001
 assert o.data.validate(verbose=False)==False
 assert len(o.data.vertices)-len(o.data.edges)+len(o.data.polygons)==2
 for p,q in dict(width=e['width'],height=e['height'],texture=e['texture'],head=e.get('head',1.),tail=e.get('tail',1.),phase=e.get('shift',0.),lag=e.get('lag',0.),outer=float(11<=e['group']<=13),x=e['seed'][0],y=e['seed'][1],z=e['seed'][2],ry=e['wy'],rz=e['wz'],row=(e['idx']+.5)/len(items)).items():assert abs(o['sl_'+p]-q)<.00001
 assert o['宽度档']==e['tier'] and o['横截面']==e['label']
 fprints.append([o['sl_width'],o['sl_height'],o['sl_texture'],o['宽度档']])
 fprints.append([o['sl_head'],o['sl_tail'],o['sl_phase'],o['sl_lag'],o['sl_outer']])
 fprints.append([o.name,list(o.location),o.rotation_euler.z,o['sl_gain'],o['sl_rate'],o['sl_row']])
for a in d.images:
 if a.name.startswith('SL07 ·'):
  assert a.packed_file and a.colorspace_settings.name=='Non-Color'
  fprints.append([a.name,hashlib.sha256(a.packed_file.data).hexdigest()])
fp=hashlib.sha256(json.dumps(fprints).encode()).hexdigest()
out=dict(name=Path(d.filepath).name,blender=b.app.version_string,collection=col.name,controls=controls,times=times,missing=missing,
         packed_images=npack,packed_volumes=vpack,independent=not bool(d.libraries),domains=len(col.all_objects),checksum=fp)
out.update(fps=s.render.fps,resolution=[s.render.resolution_x,s.render.resolution_y],regions={c.name:len(c.objects)for c in col.children},gust=gust,disabled_autoexec=not b.context.preferences.filepaths.use_scripts_auto_execute)
if large:out.update(camera=s.camera.name,markers=len(s.timeline_markers))
print('verified',out,flush=True)
(P/('reopen-full.json' if large else 'reopen-kit.json')).write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')

