"""Generate small display meshes from local Blender scenes. The source projects remain untouched."""
import bpy, ctypes, zlib, json, base64, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),64)
from tempfile import TemporaryDirectory
root=Path(__file__).resolve().parents[2]
tmp=TemporaryDirectory(prefix="snowline-")
cache=Path(tmp.name)
out=root/'viewer/models'
specs=[
 ('atlas','atlas/Atlas_B_雪线夜航.blend','Atlas_Clay_B'),
 ('raptor','f22/MX_f22_raptor_pbr.blend','F22_Raptor_Root'),
 ('salvage','tracked/Tracked_Pair_PBR.blend','SALVAGE-04.Root'),
 ('scout','tracked/Tracked_Pair_PBR.blend','EXPLORER-07.Root'),
 ('kestrel','studies/Kestrel_clay.blend','Kestrel.0'),
 ('tern','studies/Tern_clay.blend','Tern'),
 ('pika','studies/Pika_clay.blend','Pika')]
def array(data,name,k,dtype=np.float32):
 a=np.empty(len(data)*k,dtype=dtype)
 data.foreach_get(name,a)
 return a.reshape((-1,k)) if k>1 else a

def material(m,key):
 n=m.name
 b=next((a for a in m.node_tree.nodes if a.type=='BSDF_PRINCIPLED'),None) if m.node_tree else None
 vals=lambda v:[round(i,4) for i in v[:3]]
 c=vals(m.diffuse_color);rough=.54;metal=.18;emit=[0.,0.,0.]
 if b:
  rough=round(b.inputs['Roughness'].default_value,3)
  metal=round(b.inputs['Metallic'].default_value,3)
  if key=='atlas' or not b.inputs['Base Color'].is_linked: c=vals(b.inputs['Base Color'].default_value)
  e=min(4.,b.inputs['Emission Strength'].default_value)
  emit=[round(i*e,3) for i in b.inputs['Emission Color'].default_value[:3]]
 if 'worn stencil' in n:c=[.61,.68,.72]
 if 'Weathered Rescue' in n:c=[.88,.176,.024]
 if 'Armor' in n:c=[.119,.149,.19];metal=.48;rough=.46
 if 'Canopy | gold' in n:c=[.26,.12,.036];rough=.135;metal=.57
 if 'Smoked Armored' in n:c=[.011,.032,.054];rough=.12;metal=.45
 if 'MX22 | 0' in n:metal=.4;rough=.45
 if '有色灯罩' in n:emit=[i*2 for i in c]
 tex=None
 if '·   PBR' in n and key in ('salvage','scout'):
  label,slot=[s.strip() for s in n.split('·')[0].split('/')]
  im=bpy.data.images[label+'_'+slot+'_BaseColor.png'].copy()
  tex=key+'-'+slot+'.jpg'
  im.scale(1536,1536)
  im.filepath_raw=str(cache/tex)
  im.file_format='JPEG'
  im.save(quality=82)
  assert 0<(cache/tex).stat().st_size<1000000
  tex='data:image/jpeg;base64,'+base64.b64encode((cache/tex).read_bytes()).decode()
  bpy.data.images.remove(im)
  c=[1,1,1];rough=.6;metal=.19
 return dict(name=n,color=c,metal=metal,rough=rough,light=emit,tex=tex)

for key,src,parent in specs:
 if '--' in sys.argv and key not in sys.argv[sys.argv.index('--')+1:]:continue
 bpy.ops.wm.open_mainfile(filepath=str(root/src),load_ui=False,use_scripts=False)
 sc=bpy.context.scene;g=bpy.context.evaluated_depsgraph_get()
 buckets=defaultdict(list)
 for ob in bpy.data.objects[parent].children_recursive:
  if ob.hide_render or ob.type not in ('MESH','CURVE','FONT'):continue
  o=ob.evaluated_get(g);me=o.to_mesh()
  if not me or not len(me.loop_triangles):continue
  mat=np.array(o.matrix_world,dtype=np.float32)
  pos=array(me.vertices,'co',3)@mat[:3,:3].T+mat[:3,3]
  nn=array(me.corner_normals,'vector',3)@np.linalg.inv(mat[:3,:3])
  nn/=np.maximum(np.linalg.norm(nn,axis=1)[:,None],1e-7)
  uv=array(me.uv_layers.active.data,'uv',2) if key in ('salvage','scout') and me.uv_layers.active else None
  tris=me.loop_triangles
  idx=array(tris,'material_index',1,np.int32)
  vi=array(tris,'vertices',3,np.int32);li=array(tris,'loops',3,np.int32)
  if np.linalg.det(mat[:3,:3])<0:vi=vi[:,::-1];li=li[:,::-1]
  for i in np.unique(idx):
   m=me.materials[i] if i<len(me.materials) else None
   if not m or any(s in m.name for s in ('冷雾散射','Vortex |','Exhaust |')):continue
   sel=idx==i;loops=li[sel].reshape(-1)
   points=pos[vi[sel].reshape(-1)]
   if key=='atlas' and ('Variable pitch fan' in ob.name and ob.name.endswith('fan') or '准直灯芯' in m.name):
    print('LANDMARK',ob.name,points.mean(0))
   buckets[m.name].append((points,nn[loops],uv[loops] if uv is not None else None))
  o.to_mesh_clear()
 bounds=np.array([(p.min(0),p.max(0)) for parts in buckets.values() for p,_,_ in parts])
 lo=bounds[:,0].min(0);hi=bounds[:,1].max(0)
 print('BOUNDS',key,lo,hi,flush=True)
 scale=60000/max(hi-lo)
 origin=(hi+lo)*.5
 payload=bytearray()
 info=[]
 for name,parts in buckets.items():
  item=material(bpy.data.materials[name],key)
  p=np.concatenate([q[0] for q in parts])
  n=np.concatenate([q[1] for q in parts])
  item['count']=len(p)
  positions=np.rint((p-origin)*scale).astype('<i2')
  normals=np.rint(n*127).astype('i1')
  payload+=positions.tobytes()+normals.tobytes()
  if item['tex']:
   uv=np.concatenate([q[2] for q in parts])
   assert uv.min()>-1 and uv.max()<1.999
   payload+=np.rint((uv+.0)*16384).astype('<i2').tobytes()
  info.append(item)
 packed=base64.b64encode(zlib.compress(payload,6)).decode()
 meta=dict(origin=origin.tolist(),unit=1./float(scale),parts=info,span=(hi-lo).tolist())
 if key=='atlas':
  source=root/'atlas/贴图回传/D01_2K.jpg'
  assert source.stat().st_size<1_000_000
  meta['paint']='data:image/jpeg;base64,'+base64.b64encode(source.read_bytes()).decode()
 (out/(key+'.js')).write_text('window.snowlineMesh("'+key+'",'+json.dumps(meta,ensure_ascii=False,separators=(',',':'))+',"'+packed+'");\n',encoding='utf8')
 print('EXPORTED',key,sum(i['count']//3 for i in info),len(packed),flush=True)
