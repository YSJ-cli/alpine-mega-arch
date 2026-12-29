from pathlib import Path
import bpy as b,json,sys,numpy as np,hashlib
P=Path(__file__).resolve().parent;D=b.data;s=b.context.scene
c=D.collections['SL_AIR_04 | 横风 · 沿壁飞雪']
assert len(c.all_objects)==69 and not c.hide_render and not c.hide_viewport
kit=len(D.objects)<100
assert not D.libraries
assert s.render.fps==30 and s.frame_current==752 and s.cycles.transparent_max_bounces>=128
if not kit:
 assert D.collections['SL_AIR_01 | 贴壁流雾'].hide_render and D.collections['SL_AIR_01 | 贴壁流雾'].hide_viewport
 assert len(D.collections['SL_AIR_04 · 试片机位'].objects)==7
 assert len(s.timeline_markers)==13 and s.camera.name=='S04 | 拍摄机位'
 assert len([i for i in D.images if i.packed_file])==216
 assert len([i for i in D.volumes if i.packed_file])==17
 for v in json.loads((P/'wind-applied.json').read_text(encoding='utf8'))['volumes']:
  assert abs(D.objects[v['name']].rotation_euler.z*180/np.pi-v['yaw_deg'])<.0001
missing=[x.name for x in [*D.images,*D.volumes] if getattr(x,'source','FILE')=='FILE' and x.filepath and not x.packed_file and not Path(b.path.abspath(x.filepath)).is_file()]
print('missing',missing,flush=True);assert not missing
g=D.node_groups['SL_AIR_04 · 阵风积分与沿壁输运']
values={name:g.nodes[name].outputs[0].default_value for name in ('Speed','Density','Gust','Eddy','WindMS','Yaw')}
assert values==dict(Speed=6,Density=1,Gust=1,Eddy=1,WindMS=31,Yaw=-75)
out=dict(file=Path(D.filepath).name,version=b.app.version_string,missing=missing,count=len(c.all_objects),collections={k.name:len(k.objects)for k in c.children},controls=values,framecheck={})
for f in ([752,753,784,2082] if kit else [752]):
 if s.frame_current!=f:s.frame_set(f)
 dg=b.context.evaluated_depsgraph_get();ms=[];vs=[]
 for o in sorted(c.all_objects,key=lambda o:o['编号']):
  assert o.modifiers[0].node_group==g and not o.hide_render
  e=o.evaluated_get(dg);m=e.data
  assert m.materials[0].name.startswith('SL_AIR_04')
  n=len(m.vertices);xyz=np.empty((n,3),'f');mag=np.empty(n,'f')
  m.vertices.foreach_get('co',xyz.ravel());m.attributes['spray'].data.foreach_get('value',mag)
  assert mag.max()>.0001 and np.isfinite(xyz).all() and np.isfinite(mag).all()
  vs.append(xyz+np.array(o.location,'f'));ms.append(mag)
 buf=np.concatenate(vs).tobytes()+np.concatenate(ms).tobytes()
 fp=P/'samples'/('%04d.bin'%f)
 if fp.exists():
  ref=np.fromfile(fp,'f');m=np.max(np.abs(np.frombuffer(buf,'f')-ref));print('delta',f,m,flush=True);assert m<.001
 out['framecheck'][f]=hashlib.sha256(buf).hexdigest()
assert len(set(out['framecheck'].values()))==len(out['framecheck'])
(P/('reopen-'+('kit' if kit else 'full')+'.json')).write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
print('OK',out,flush=True)
