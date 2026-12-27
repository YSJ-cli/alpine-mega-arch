import bpy, json, re, math
from collections import Counter, defaultdict
out={}
def base(n): return re.sub(r'\.\d{3,}$','',n)
def coll_tree(c): return {'name':c.name,'objects':[o.name for o in c.objects[:10]],'object_count':len(c.objects),'children':[coll_tree(x) for x in c.children]}
out['scene_tree']=coll_tree(bpy.context.scene.collection)
col=next((c for c in bpy.data.collections if base(c.name)=='F22 / Raptor PBR' and c.library is None),None)
out['col']=col.name if col else None
out['children']={}
if col:
  for ch in col.children:
    rows=[]
    for ob in ch.objects:
      if ob.type!='MESH': continue
      mats=[]
      for slot in ob.material_slots:
        mats.append(slot.material.name if slot.material else None)
      me=ob.data
      smooth=sum(p.use_smooth for p in me.polygons)
      rows.append({'name':ob.name,'verts':len(me.vertices),'polys':len(me.polygons),'smooth':smooth,'mats':mats,'dims':[round(v,4) for v in ob.dimensions],'attrs':list(me.attributes.keys())})
    out['children'][ch.name]=rows
# inspect important material sockets and node labels
out['materials']={}
if col:
  mats={slot.material for ob in col.all_objects for slot in ob.material_slots if slot.material}
  for m in sorted(mats,key=lambda x:x.name):
    if not (m.name.startswith('PV S03') or m.name in ('MX22 | Absorber','MX22 | Duct liners','MX22 | Canopy bedding')): continue
    d={'users':m.users,'props':{k:m.get(k) for k in ('pv_skin_s03_v1','pv_skin_s03_v2') if m.get(k) is not None}}
    if m.use_nodes:
      bs=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
      if bs:
        d['bsdf']={}
        for key in ('Base Color','Metallic','Roughness','IOR','Specular IOR Level','Coat Weight','Coat Roughness','Anisotropic','Anisotropic Rotation','Normal'):
          s=bs.inputs.get(key)
          if s: d['bsdf'][key]={'linked':bool(s.is_linked),'value':list(s.default_value) if hasattr(s.default_value,'__len__') and not isinstance(s.default_value,str) else s.default_value,'from':s.links[0].from_node.label if s.is_linked else None}
        d['nodes']=[{'type':n.type,'name':n.name,'label':n.label} for n in m.node_tree.nodes]
    out['materials'][m.name]=d
path='D:/Snowline-Final-1K-8101583/aircraft_v2/skin/inspect_focus.json'
open(path,'w',encoding='utf8').write(json.dumps(out,ensure_ascii=False,indent=2,default=str))
print('WROTE',path,'children',len(out['children']),'materials',len(out['materials']))
