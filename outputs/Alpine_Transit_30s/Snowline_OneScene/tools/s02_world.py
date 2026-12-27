"""All stills begin in the approved R22.1 scene. Only transfer the road kit and active traffic clock."""
from pathlib import Path
import bpy, math, json, hashlib, os, sys, runpy, numpy as np, collections
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
import truck
R=Path.cwd();D=bpy.data;C=bpy.context
read=truck._read
def log(*s): print('UNITY',*s,flush=True)
STRIPS=[(797.,21.5,102.39,115.1),(21.5,797.,102.39,115.1),(53.,53.,101.7,115.1)]
# Bore through the five-way clearance envelope only. Never re-assign a material to a master object.
def intersect(poly,k,sign,b):
 a=poly[-1];u=sign*a[k]-b;inside=[];outside=[]
 for p in poly:
  v=sign*p[k]-b
  if (u>0)!=(v>0):
   hit=a+(p-a)*(u/(u-v));inside.append(hit);outside.append(hit)
  (outside if v>0 else inside).append(p);a=p;u=v
 return inside,outside
def subtract(poly,box):
 x,y,low,high=box
 for k,sign,b in ((2,1,high),(2,-1,-low),(1,1,y),(1,-1,y),(0,1,x),(0,-1,x)):
  poly,out=intersect(poly,k,sign,b)
  if len(out)>=3:yield out
  if len(poly)<3:return
def touched(lo,hi):
 return ((hi[...,2]>102.39)&(lo[...,2]<115.1)&(lo[...,0]<797)&(hi[...,0]>-797)&(lo[...,1]<797)&(hi[...,1]>-797)&(((lo[...,0]<21.5)&(hi[...,0]>-21.5))|((lo[...,1]<21.5)&(hi[...,1]>-21.5))|((lo[...,0]<53)&(hi[...,0]>-53)&(lo[...,1]<53)&(hi[...,1]>-53))))
def convert(o,graph):
 ev=o.evaluated_get(graph);me=ev.to_mesh();out=None
 try:
  if not len(me.polygons):return None
  verts=np.empty(len(me.vertices)*3,'f');me.vertices.foreach_get('co',verts);M=np.asarray(ev.matrix_world,dtype=float);vs=verts.reshape(-1,3)@M[:3,:3].T+M[:3,3]
  t=me.loop_triangles;f=np.empty(len(t)*3,'i');mi=np.empty(len(t),'i');smooth=np.empty(len(t),'?');t.foreach_get('vertices',f);t.foreach_get('material_index',mi);t.foreach_get('use_smooth',smooth);f=f.reshape(-1,3)
  tr=vs[f];flag=touched(tr.min(1),tr.max(1))
  if not np.any(flag):return None
  # Do not retessellate a solid whose actual geometry is outside each portal.
  extra=[];mats=[];sm=[];ncut=0
  for j in np.flatnonzero(flag):
   original=tr[j];pieces=[list(original)]
   for box in STRIPS:pieces=[z for p in pieces for z in subtract(p,box)]
   if len(pieces)==1 and len(pieces[0])==3 and np.array_equal(pieces[0],original):flag[j]=False;continue
   ncut+=1
   for p in pieces:
    for i in range(2,len(p)):
     extra.append((p[0],p[i-1],p[i]));mats.append(mi[j]);sm.append(smooth[j])
  if not ncut:return None
  faces=f[~flag];indices=mi[~flag];smoothing=smooth[~flag]
  if extra:
   arr=np.asarray(extra,dtype=float);good=np.linalg.norm(np.cross(arr[:,1]-arr[:,0],arr[:,2]-arr[:,0]),axis=1)>1e-7
   add,idx=np.unique(arr[good].reshape(-1,3),axis=0,return_inverse=True);faces=np.vstack((faces,idx.reshape(-1,3)+len(vs)));vs=np.vstack((vs,add));indices=np.r_[indices,np.asarray(mats,'i')[good]];smoothing=np.r_[smoothing,np.asarray(sm,'?')[good]]
  if len(faces):
   # Keep the source local coordinate system for procedural material textures.
   inverse=np.linalg.inv(M);points=vs@inverse[:3,:3].T+inverse[:3,3];used,ix=np.unique(faces,return_inverse=True);nm=D.meshes.new('S02 / clearance / '+o.name);nm.from_pydata(points[used].tolist(),[],ix.reshape(-1,3).tolist())
   for mat in me.materials:nm.materials.append(mat.original if mat else None)
   if len(me.materials):nm.polygons.foreach_set('material_index',np.ascontiguousarray(indices,'i'))
   nm.polygons.foreach_set('use_smooth',np.ascontiguousarray(smoothing,'?'));nm.update()
   out=D.objects.new('S02 / cut / '+o.name,nm);out.matrix_world=ev.matrix_world.copy()
   for i,slot in enumerate(ev.material_slots):
    if i<len(out.material_slots) and slot.link=='OBJECT':
     out.material_slots[i].link='OBJECT'
     out.material_slots[i].material=slot.material.original if slot.material else None
   assert len(nm.materials)>0 or not len(me.materials)
  return (out,int(ncut),len(faces),[m.name if m else None for m in me.materials])
 finally:ev.to_mesh_clear()
def clearance(s):
 inventory=read(R/'review/inventory_master.json')['objects'];targets=[];mods=[];cut={};dest=D.collections.new('S02 | clearance only · original surfaces');s.collection.children.link(dest)
 for name,(cs,lo,hi,ma,hide,kind,pa,pol) in inventory.items():
  if hide or kind not in ('MESH','CURVE','SURFACE') or not cs:continue
  code=cs[0].split(' ')[0]
  if code not in ('01','02','04','05','25','30','31','32','33','34','35','36','52','53','90','91','92','93','94','99','100'):continue
  if not touched(np.array(lo)-1.5,np.array(hi)+1.5):continue
  o=s.objects.get(name)
  if o is None or o.hide_render:continue
  targets.append(o)
  if kind=='MESH' and not pol and any(m.type=='NODES' for m in o.modifiers):
   if not mods:
    g=D.node_groups.new('S02 | realize for local trim','GeometryNodeTree');g.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');g.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    a=g.nodes.new('NodeGroupInput');b=g.nodes.new('GeometryNodeRealizeInstances');c=g.nodes.new('NodeGroupOutput');g.links.new(a.outputs[0],b.inputs[0]);g.links.new(b.outputs[0],c.inputs[0])
   md=o.modifiers.new('S02 / trim evaluation','NODES');md.node_group=g;mods.append((o,md))
 C.view_layer.update();graph=C.evaluated_depsgraph_get();log('clearance candidates',len(targets),'realized groups',len(mods));replacements=[]
 for o in targets:
  a=convert(o,graph)
  if a is not None:
   obj,n,remain,mats=a;cut[o.name]=dict(intersecting_triangles=n,retained_triangles=remain,materials=mats);replacements.append((o,obj))
 log('trim complete',len(replacements))
 for o,md in mods:o.modifiers.remove(md)
 log('modifiers released')
 for o,replace in replacements:
  o.hide_render=True;o.hide_viewport=True
  if replace:
   assert all(not mat or not mat.is_evaluated for mat in replace.data.materials)
   dest.objects.link(replace)
 C.view_layer.update();log('cut items',len(cut),'plinth',cut.get('Pylon plinth'),'core',cut.get('Axial fluted core'))
 assert 'Pylon plinth' in cut and 'Axial fluted core' in cut
 return cut
def append(s,filename,cols,objects):
 with D.libraries.load(str(filename),link=False) as (a,b):
  assert set(cols)<=set(a.collections),set(cols)-set(a.collections)
  assert set(objects)<=set(a.objects),set(objects)-set(a.objects)
  b.collections=list(cols);b.objects=list(objects)
 for col in b.collections:s.collection.children.link(col)
 for obj in b.objects:s.collection.objects.link(obj)
 return b.collections,b.objects
def add_road(s,tower,report):
 sign=report['views']['wide']['sign_hit'];names=['Opening | S01 pale inner face','Opening | returns','West | projected carriageway',sign]
 cols,parts=append(s,tower['model'],['11.1   /   Transfer table and viaducts','11.2   /   Four-way freight routes'],names)
 refs=['MX / PBR Concrete049 / RC / glacial pier lifts','MX / PBR Concrete049 / RC / glacial pier lifts','R22 / S04 / PylonPlinth Satin'];bound={}
 for obj,name in zip(parts,refs):
  slot=obj.material_slots[0];slot.link='OBJECT';slot.material=D.materials[name];bound[obj.name]=name
 for col in cols:
  for obj in col.all_objects:
   for slot in obj.material_slots:
    n=slot.material.name.split('.')[0] if slot.material else ''
    repl={'J / zinc':'Steel / Zinc and blasted steel','J / iron':'Steel / Weathering plate','J / cast':'MX / PBR Concrete049 / RC / glacial pier lifts','J / slate':'Steel / Gunmetal saddles'}.get(n)
    if repl:slot.link='OBJECT';slot.material=D.materials[repl]
 C.view_layer.update()
 verts=[];faces=[]
 for ob in parts:
  offset=len(verts)
  verts.extend(ob.matrix_world @ v.co for v in ob.data.vertices)
  faces.extend([tuple(offset+i for i in t.vertices) for t in ob.data.polygons])
 tree=BVHTree.FromPolygons(verts,faces);n=0
 for y in np.arange(-21.35,21.45,.35):
  for z in np.arange(102.64,115.04,.35):
   assert tree.ray_cast(Vector((-190,y,z)),Vector((1,0,0)),380)[0] is None,(y,z);n+=1
 return dict(model=tower['model'],sha256=tower['sha256'],source='S02 master building, Centre road and lining only',bound=bound,width_m=43,clear_height_m=12.535,lining_clearance_rays=n,road_collections=[c.name for c in cols])
def setup(s,shot):
 import r22_pipeline as pipe
 assert s.world.name=='Oxygen' and Path(D.filepath)==Path(read(R/'stage/S02.json')['blend'])
 s.timeline_markers.clear();s.render.fps=30;s.render.fps_base=1
 for o in pipe.pelting(s):
  for field in ('hide_viewport','hide_render'):o.driver_remove(field);setattr(o,field,True)
 for c in D.collections:
  if c.name.startswith(('09   /   Snow tractors','51 / Shift change','R21 / OTS Foreground Ridge')):c.hide_render=c.hide_viewport=True
 sig={m.name:(m.as_pointer(),len(m.node_tree.nodes) if m.node_tree else 0) for m in D.materials};sky=s.world;lamps={o.name:o.data.as_pointer() for o in s.objects if o.type=='LIGHT'}
 meta,asset,orig,ref,tower,report=truck._resolve(shot);hall=shot=='T12'
 meta['source_sha256']=truck._verify(meta['source_blend'],asset['sha256']);truck._verify(tower['model'],tower['sha256'])
 s.frame_set(meta['source']);C.view_layer.update();cuts=clearance(s);meta['tower']=add_road(s,tower,report)
 inventory=read(R/'review'/('inventory_east.json' if hall else 'inventory_west.json'))['collections'];prefixes=('02    /    West carriageway','12    /    T237 traffic','R6  /  313','14    /    Entrance crosswind') if hall else ('02    /    West carriageway','05    /    Convoy','09    /    Contact','R4  /  Unit','R4  /  oncoming','08    /    S01 crosswind')
 names=[n for n in inventory if n.startswith(prefixes)];assert len(names)==len(prefixes),names
 cols,obs=append(s,meta['source_blend'],names,[meta['camera']]);s.camera=obs[0];s.frame_set(meta['source']);C.view_layer.update()
 log('master + imports',s.name,s.world.name,s.camera.name,names)
 meta.update(truck._inspect(s,asset,orig,ref,hall))
 for n in meta['active_snow']:
  o=s.objects[n];o.driver_remove('hide_render');o.hide_render=True
 for col in cols:
  if col.name.startswith(('08    /','14    /')):col.hide_render=True
 # Retain the donor's rubber and clearcoat, never run the R13 architecture/lighting override.
 mats={slot.material for col in cols for ob in col.all_objects for slot in ob.material_slots if slot.material}
 surface=runpy.run_path(str(Path(read(R/'review/truck_plan.json')['root'])/'PV_Stormlight_R13/bridge/storm.py'))['Surface'];weather=[]
 for m in mats:
  if m.name in sig or not m.node_tree:continue
  part=m.name.removeprefix('R4 | ').removeprefix('R6 / ')
  if part in ('Tread','Carcass','Rib','Door','Panel','Tank','Fleet','Sea','Wet basalt | two lanes','Clear ice on basalt','Tire polish','Hot zinc','Lock','Dish','Rail') and any(n.type=='BSDF_PRINCIPLED' for n in m.node_tree.nodes):surface(m).vehicle(part);weather.append(m.name)
 for col in cols:
  for obj in col.all_objects:
   for slot in obj.material_slots:
    repl={'clay':'Steel / Weathering plate','clay2':'Steel / Zinc and blasted steel','clay4':'Steel / Gunmetal saddles'}.get(slot.material.name.split('.')[0] if slot.material else '')
    if repl:slot.link='OBJECT';slot.material=D.materials[repl]
 assert all(sig[n]==(D.materials[n].as_pointer(),len(D.materials[n].node_tree.nodes) if D.materials[n].node_tree else 0) for n in sig)
 assert s.world==sky and all(s.objects[k].data.as_pointer()==v for k,v in lamps.items())
 assert not any(s.objects.get(k) for k in ('R6 | Tower','R6 | Panel','R6 | Deck','Raking afternoon'))
 assert abs(s.view_settings.exposure-.08)<.0001 and s.world.name=='Oxygen'
 meta['lighting']=dict(world=sky.name,rebound_centre=meta['tower']['bound'],reference='S02',retained_master_lights=len(lamps),override_world=False)
 meta.update(scene_name=s.name,shutter=.17,master_scene=D.filepath,unchanged_materials=len(sig),source_cols=names,vehicle_coats=sorted(weather),clearance_changes=cuts)
 log('ready',shot,'vehicle',meta['vehicle_xyz'],'materials',len(sig),'fleet',len(meta['fleet']),'clearance rays',meta['tower']['lining_clearance_rays']);return meta

