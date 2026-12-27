import bpy,json,sys,os,ctypes,hashlib,math,datetime
from pathlib import Path
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583');V=R/'review';I=R/'stage';sys.dont_write_bytecode=True
sys.path.insert(0,str(R/'tools'))
K=ctypes.windll.kernel32;H=ctypes.c_void_p(-1);a=ctypes.c_size_t();b=ctypes.c_size_t();assert K.GetProcessAffinityMask(H,ctypes.byref(a),ctypes.byref(b)) and a.value.bit_count()==2 and K.GetPriorityClass(H)==64 and os.environ['CUDA_VISIBLE_DEVICES']=='-1'
def rd(p):return json.loads(p.read_text('utf8'))
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def val(x):
 if hasattr(x,'name'):return x.name
 if isinstance(x,(int,float,bool,str)) or x is None:return x
 try:return [val(v) for v in x]
 except TypeError:return type(x).__name__
def sig(t):
 if not t:return None
 ns=[]
 for n in t.nodes:
  rec=[n.name,n.bl_idname,n.mute,[(i.identifier,val(i.default_value)) for i in n.inputs if not i.is_linked and hasattr(i,'default_value')],[(i.identifier,val(i.default_value)) for i in n.outputs if n.type in ('RGB','VALUE') and hasattr(i,'default_value')]]
  rec.append([(k,val(getattr(n,k))) for k in ('blend_type','data_type','operation','interpolation','distribution','image','node_tree','attribute_name','uv_map','noise_dimensions','use_clamp','normalize','projection') if hasattr(n,k)])
  if hasattr(n,'color_ramp'):rec.append([(v.position,list(v.color)) for v in n.color_ramp.elements])
  ns.append(rec)
 links=sorted((l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier) for l in t.links)
 return hashlib.sha256(json.dumps([sorted(ns),links],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
ref=rd(I/'S02.json');new=rd(I/'T09.pending.json');m=Path(ref['blend']);p=R/'S02_Unified_T09.blend';assert digest(m)==rd(V/'acceptance.json')['master'];assert ref['sha256']==digest(R/'S/S02_F031_1K.jpg');report=dict(approved_frame=ref['sha256'],master=m.as_posix(),shared=p.as_posix(),shared_sha256=digest(p),date=datetime.datetime.now().isoformat(),build=new['build']);D=bpy.data
for j,path in enumerate([m,p]):
 bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);s=bpy.context.scene;s.cycles.device='CPU';s.render.compositor_device='CPU';s.render.threads_mode='FIXED';s.render.threads=2
 s.timeline_markers.clear();s.frame_set(586);bpy.context.view_layer.update();print('OPEN',path,s.name,flush=True)
 mats={mat.name:sig(mat.node_tree) for mat in D.materials};lights={o.name:[o.data.type,o.data.energy,list(o.data.color)] for o in s.objects if o.type=='LIGHT'};world=[s.world.name,sig(s.world.node_tree),s.view_settings.exposure,s.view_settings.view_transform,s.view_settings.look]
 arch={o.name:[slot.material.name if slot.material else None for slot in o.material_slots] for o in s.objects if any(c.name.split(' ')[0] in ('01','02','04','30','31','32','33','34','35','53','90','91','92','93','94','99','100') for c in o.users_collection)}
 if j==0:
  base=mats;sun=lights;sky=world;objects=arch;continue
 def diff(d,e):return [k for k,v in d.items() if v!=e.get(k)]
 changed=diff(base,mats);slots=diff(objects,arch);lighting=diff(sun,lights)
 report.update(node_graphs_tested=len(base),graph_differences=changed,source_bindings_tested=len(objects),binding_differences=slots,lights_checked=len(sun),lighting_changes=lighting,world_matches=sky==world,world=world,refined_areas={k:base[k] for k in base if k.startswith(('T237 /','Steel /','MX / PBR Concrete','R22 / S04 / Pylon'))})
 checks={};bad=[]
 for n,src in new['source']['clearance_changes'].items():
  orig=s.objects.get(n);ob=s.objects.get('S02 / cut / '+n)
  if not src['retained_triangles']:continue
  if not ob or not orig:bad.append(n);continue
  expected=[slot.material.name if slot.material else None for slot in orig.material_slots] or src['materials'];active=[slot.material.name if slot.material else None for slot in ob.material_slots];checks[n]=active
  if expected!=active or not orig.hide_render or ob.hide_render:bad.append(n)
 report.update(cut_bindings=checks,cut_differences=bad)
 source=new['source'];report['portal']={n:s.objects[n].material_slots[0].material.name for n in source['tower']['bound']};report['opening_matches']=report['portal']==source['tower']['bound'];report['road_collections']=source['tower']['road_collections'];report['road_objects']=sum(len(D.collections[n].all_objects) for n in report['road_collections']);report['vehicle_errors_m']={n:math.dist(s.objects[n].matrix_world.translation,xyz) for n,xyz in source['fleet'].items()};report['camera_error_m']=math.dist(s.camera.matrix_world.translation,new['eye']);report['camera']=s.camera.name
 report['pass']=not any([changed,slots,lighting,bad]) and sky==world and report['opening_matches'] and report['road_objects']>0 and max(report['vehicle_errors_m'].values())<.001 and report['camera_error_m']<.001
 (V/'surface_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print('S02 AUDIT',report['pass'],len(base),len(objects),len(checks),'changes',changed[:10],slots[:10],bad[:10],lighting[:4],flush=True)

