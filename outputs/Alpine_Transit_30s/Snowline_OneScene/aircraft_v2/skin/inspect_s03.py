import bpy, json, math, re
from collections import Counter, defaultdict

scene = bpy.context.scene

def base(n):
    return re.sub(r'\.\d{3,}$', '', n)

def mat_summary(mat):
    out = {'name': mat.name, 'users': mat.users, 'mark': mat.get('pv_skin_s03_v1'), 'nodes': len(mat.node_tree.nodes) if mat.use_nodes else 0}
    if mat.use_nodes:
        bs = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bs:
            def val(key):
                s=bs.inputs.get(key)
                if not s:return None
                return s.default_value if not s.is_linked else 'LINK:'+s.links[0].from_node.label
            for k in ('Base Color','Metallic','Roughness','IOR','Specular IOR Level','Coat Weight','Anisotropic'):
                out[k]=val(k)
        out['node_types']=Counter(n.type for n in mat.node_tree.nodes)
    return out

def mesh_stats(ob):
    me=ob.data
    polys=list(me.polygons)
    areas=[p.area for p in polys]
    smooth=sum(p.use_smooth for p in polys)
    # weighted normal angular discontinuity proxy: edge with two linked polys
    edge_faces=defaultdict(list)
    for p in polys:
        for ei in p.edge_keys: edge_faces[ei].append(p)
    hard=sum(1 for fs in edge_faces.values() if len(fs)==2 and (not fs[0].use_smooth or not fs[1].use_smooth))
    return {'verts':len(me.vertices),'polys':len(polys),'smooth':smooth,'smooth_ratio':round(smooth/max(len(polys),1),4),'area':round(sum(areas),4),'hard_edges':hard,'dims':[round(x,4) for x in ob.dimensions]}

# locate F22 collection candidates and instances
collections=[]
def walk(c, depth=0):
    if 'F22' in c.name or 'Raptor' in c.name:
        collections.append({'name':c.name,'objects':len(c.objects),'all_objects':len(c.all_objects),'children':[x.name for x in c.children]})
    for ch in c.children: walk(ch, depth+1)
for c in bpy.data.collections: walk(c)

root=bpy.data.objects.get('F22_Raptor_Root')
col=bpy.data.collections.get('F22 / Raptor PBR')
# if exact missing, use any candidate
if col is None:
    for c in bpy.data.collections:
        if base(c.name)=='F22 / Raptor PBR': col=c; break

surface=Counter(); matcounts=Counter(); objects=[]; candidates=[]
if col:
    for ob in col.all_objects:
        if ob.type!='MESH': continue
        mn=[slot.material.name for slot in ob.material_slots if slot.material]
        for m in mn: matcounts[m]+=1
        n=base(ob.name)
        if any(x in n.lower() for x in ('wing','fuselage','body','leading','edge','belly','ventral','dorsal','stabil','tail','canard','radome','intake','panel','skin','foil','flap')):
            candidates.append({'name':ob.name,'base':n,'mats':mn[:8],'stats':mesh_stats(ob)})

# sample every material used by F22 sorted by mark/name
used=[]
if col:
    allm={slot.material for ob in col.all_objects if ob.type=='MESH' for slot in ob.material_slots if slot.material}
    used=[mat_summary(m) for m in sorted(allm,key=lambda x:x.name)]

print(json.dumps({'scene':scene.name,'frame':scene.frame_current,'collections':collections,'exact_collection':col.name if col else None,'root':root.name if root else None,'all_materials':len(used),'material_usage_top':matcounts.most_common(80),'used_materials':used,'candidates':candidates[:220]},ensure_ascii=False,default=str,indent=2))
