import bpy,sys,json,math,os,ctypes as ct,collections
from pathlib import Path
sys.dont_write_bytecode=True
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583');D=bpy.data;C=bpy.context
k=ct.windll.kernel32;pm=ct.c_size_t();sm=ct.c_size_t();h=ct.c_void_p(-1)
assert k.GetProcessAffinityMask(h,ct.byref(pm),ct.byref(sm)) and pm.value.bit_count()==2 and k.GetPriorityClass(h)==64 and os.getenv('CUDA_VISIBLE_DEVICES')=='-1'
plan=json.loads((R/'review/truck_plan.json').read_text('utf8'))
src=json.loads((R/'stage/S02.json').read_text('utf8'))
for key,path in [('master',src['blend']),('west',Path(plan['root'])/plan['assets']['01']['file']),('east',Path(plan['root'])/plan['assets']['02']['file'])]:
 print('OPEN',key,path,flush=True)
 bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);s=C.scene;s.cycles.device='CPU';s.render.threads_mode='FIXED';s.render.threads=2;s.render.compositor_device='CPU'
 if key=='master':s.frame_set(586)
 C.view_layer.update()
 colls={};d={};from mathutils import Vector
 for col in [s.collection,*s.collection.children_recursive]:
  obs=list(col.objects);colls[col.name]={'objects':len(obs),'children':[c.name for c in col.children],'types':dict(collections.Counter(o.type for o in obs)),'examples':[o.name for o in obs[:4]],'hidden':col.hide_render}
 for o in s.objects:
  if o.type not in {'MESH','CURVE','FONT','SURFACE','LIGHT','CAMERA','EMPTY'}:continue
  bb=[o.matrix_world@Vector(b) for b in o.bound_box] if o.type not in ('LIGHT','EMPTY','CAMERA') else [o.matrix_world.translation]
  a,b=([round(f(p[i] for p in bb),3) for i in range(3)] for f in [min,max]);m=[slot.material.name if slot.material else None for slot in o.material_slots]
  d[o.name]=[[c.name for c in o.users_collection],a,b,m,o.hide_render,o.type,o.parent.name if o.parent else None,len(o.data.polygons) if o.type=='MESH' else 0]
 p=R/'review'/('inventory_'+key+'.json');p.write_text(json.dumps(dict(name=s.name,world=s.world.name,collections=colls,objects=d),ensure_ascii=False,separators=(',',':')),'utf8');print('SAVED',key,len(d),len(colls),flush=True)

