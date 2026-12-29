from pathlib import Path
import bpy,sys,importlib.util,json,hashlib,math,time
root=Path(__file__).resolve().parent
args=sys.argv[sys.argv.index('--')+1:];s=bpy.context.scene;v=bpy.context.view_layer
sys.dont_write_bytecode=True
source='8b9bc03393867c90b5e912762c2a7d1907485d7c99bdee244cff7f7605c88d4c'
def digest(f):
 with open(f,'rb') as data:return hashlib.file_digest(data,'sha256').hexdigest()
def log(*a):print('JOIN06',*a,flush=True)
def check():
 assert len(bpy.data.scenes)==1 and not bpy.data.libraries and s.frame_end==2082
 assert sorted(m.frame for m in s.timeline_markers if m.camera)==[1,181,241,601,691,781,931,1081,1180,1319,1393,1579,1633]
 sun=next(o for o in s.objects if o.type=='LIGHT' and o.data.type=='SUN' and not o.hide_render)
 ls=[o for o in v.objects if o.type=='LIGHT' and o!=sun];log('VIEW lights',len(ls));table={}
 for f in [90,193,210,228,420,528,646,1179,1180,1249,1377,1392,1393,1486,1498,1578,1579,1858,1992]:
  s.frame_set(f);v.update();active=1180<=f<=1578
  info=dict(cam=s.camera.name,energy=round(sun.data.energy,5),alt=round(math.degrees(math.asin(sun.matrix_world.col[2].xyz.z)),3),practicals=sum(x.data.energy>0 and not x.hide_render for x in ls),lamp=[round(o.data.energy,3) for o in ls if o.name.startswith('Refuge lamp')],arc=s.world.node_tree.nodes['11 · 迎塔逆光'].inputs[0].default_value,ev=s.compositing_node_group.nodes['11 · 迎塔开关'].inputs[1].default_value,exp=round(s.view_settings.exposure,4));log(f,info);table[f]=info
  assert info['energy']==(.936 if active else 4.8) and info['alt']==(3.5 if active else 10.) and info['lamp']==[52.92]*2 and info['exp']==.08 and info['arc']==info['ev']==int(1393<=f<1579)
  if active:
   live=[o.original.name for o in bpy.context.evaluated_depsgraph_get().objects if o.type=='LIGHT' and o.data.type!='SUN' and not o.hide_render and o.data.energy>0]
   info['evaluated_lamps']=live;assert sorted(live)==['Refuge lamp','Refuge lamp.001']
  if 'SL06 · 世界风雪 R2' in s.objects:
   snow=s.objects['SL06 · 世界风雪 R2'];manifest=json.loads(snow['sl06_manifest']);assert not snow.parent and all(s.objects[o].hide_render for o in manifest['retired']) and abs(manifest['axis'][0]-.258819)<.0001
   info['snow']=len(snow.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons);assert info['snow']>0
 return table
if args[0]=='verify':
 report={'measured':check(),'sha256':digest(bpy.data.filepath)}; (root/'reopened.json').write_text(json.dumps(report,ensure_ascii=False,indent=1),'utf8');log('REOPENED')
else:
 assert digest(bpy.data.filepath)==source
 report={'source':source,'patches':{}}
 for k in args[1:]:
  path=root/k/'patch.py';spec=importlib.util.spec_from_file_location('sl06_'+k,path);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);log('begin',k);s.frame_set(474);v.update();report['patches'][k]={'sha256':digest(path),'info':m.apply(s)};log('end',k)
 report['measured']=check();(root/(args[0]+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=1,default=str),'utf8')
 if args[0]=='join':
  s.frame_set(210);v.update();s['06 · 专项']='远山 / 13镜世界风雪 / 座舱光学 / 09–11暮光复建';bpy.context.preferences.filepaths.save_version=0
  assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(root/'雪线巨拱_联合06.blend'),relative_remap=True,compress=True,copy=True)
 log('PASS')
