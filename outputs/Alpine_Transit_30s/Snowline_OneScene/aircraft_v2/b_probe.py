import bpy,math,sys,os,json,hashlib,ctypes as c,datetime as dt,collections,time
from pathlib import Path
from mathutils import Matrix,Vector
from bpy_extras.object_utils import world_to_camera_view
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583');W=R/'aircraft_v2';V=W/'review';D=bpy.data;C=bpy.context
sys.dont_write_bytecode=True;sys.path[:0]=[str(W),str(R/'tools')];K=c.windll.kernel32;pm=c.c_size_t();sm=c.c_size_t();h=c.c_void_p(-1)
assert K.GetProcessAffinityMask(h,c.byref(pm),c.byref(sm)) and pm.value.bit_count()==2 and K.GetPriorityClass(h)==64 and os.environ['CUDA_VISIBLE_DEVICES']=='-1'
def log(*a):print(*a,flush=True)
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,d):
 t=p.with_suffix('.partial');t.write_text(json.dumps(d,indent=1,ensure_ascii=False,default=str,allow_nan=False),'utf8');t.replace(p)
master=R/'Snowline_OneScene.blend';expected=read(R/'review/one_ready.json')['validated_sha256'];job=sys.argv[sys.argv.index('--')+1]
def load(p):
 assert 'FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
 C.preferences.filepaths.save_version=0;C.preferences.filepaths.use_auto_save_temporary_files=False;C.preferences.filepaths.temporary_directory=str(W/'tmp');s=C.scene
 assert len(D.scenes)==1 and s.frame_end==2082 and len(s.timeline_markers)==13 and s.world.name=='Oxygen'
 s.cycles.device='CPU';s.cycles.denoising_use_gpu=False;s.render.compositor_device='CPU';s.render.threads_mode='FIXED';s.render.threads=2
 return s
s=load(master);s.frame_set(474);C.view_layer.update();cam=s.camera;assert cam.get('shot_id')=='S02B';p=D.objects['MX  /  Single piece smoke canopy']
log('PANE',p.name,len(p.data.vertices),len(p.data.polygons),collections.Counter(f.material_index for f in p.data.polygons),[(m.name,m.type,m.show_render) for m in p.modifiers])
def val(x):
 if isinstance(x,(str,float,int,bool)):return x
 try:return [round(y,6) for y in x]
 except:return str(x)
def graph(mat):
 t=mat.node_tree;nodes=[]
 for n in t.nodes:
  d=dict(name=n.name,kind=n.type,label=n.label,op=getattr(n,'operation',''),sub=getattr(getattr(n,'node_tree',None),'name',None),inputs=[(i.name,val(i.default_value)) for i in n.inputs if hasattr(i,'default_value') and not i.is_linked and i.enabled]);nodes.append(d)
  if n.type=='VALTORGB':d['colours']=[(e.position,list(e.color)) for e in n.color_ramp.elements]
 return dict(name=mat.name,users=mat.users,nodes=nodes,links=[(l.from_node.name,l.from_socket.name,l.to_node.name,l.to_socket.name) for l in t.links])
graphs=[graph(m) for m in D.materials if ('canopy' in m.name.lower() or 'combiner' in m.name.lower()) and m.node_tree];save(V/'optics_nodes.json',graphs);log('materials',[(q['name'],q['users'],len(q['nodes'])) for q in graphs]);log('PANE WORLD',p.matrix_world,cam.matrix_world)
from mathutils.bvhtree import BVHTree
mesh=p.data;verts=[v.co.copy() for v in mesh.vertices];faces=[list(f.vertices) for f in mesh.polygons];tree=BVHTree.FromPolygons(verts,faces);view=p.matrix_world.inverted()@cam.matrix_world;org=view.translation;focus=cam.data.lens/cam.data.sensor_width;mask=[]
for y in range(16,576,36):
 row=[]
 for x in range(0,1024,4):
  v=(view.to_3x3()@Vector(((x-512)/1024,(288-y)/1024,-focus))).normalized();pt,n,i,d=tree.ray_cast(org,v);row.append(None if i is None else [i,mesh.polygons[i].material_index,round(d,5),round(n.dot(v),5),*[round(t,5) for t in pt]])
 mask.append(row)
log('counts',collections.Counter('no' if v is None else (v[1],v[3]>0) for row in mask for v in row));save(V/'glass_hits.json',mask)
for key in ['S02B','S03']:
 s.frame_set(474 if key=='S02B' else 640);C.view_layer.update();log(key,s.view_settings.view_transform,s.view_settings.exposure,s.camera.name,s.camera.data.lens)
log('done')
