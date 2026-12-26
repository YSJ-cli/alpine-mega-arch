"""Read-only CPU scene probe for the R22.1 S04 upgrade."""
import sys, os, math, json
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r22_pipeline as p

if 'bpy' not in sys.modules:
    with p.isolated('probe_s04'):
        p.launch(p.R22, __file__)
else:
    import bpy
    import numpy as np
    from mathutils import Vector as V
    S = p.check_blender(p.R22)
    D, O = bpy.data, bpy.data.objects
    def matrix(m): return [list(row) for row in m]
    def box(points):
        a = np.asarray([[float(x) for x in v] for v in points], dtype=float)
        return [a.min(0).tolist(), a.max(0).tolist()]
    def scalar(v):
        try: return list(v)
        except Exception: return v if isinstance(v,(int,float,bool,str)) else str(v)
    def object_info(o, root=None):
        mw = o.matrix_world.copy()
        inv = root.matrix_world.inverted() if root else None
        local = inv @ mw if inv else mw
        out = dict(type=o.type, parent=o.parent.name if o.parent else None,
                   world=matrix(mw), basis=matrix(o.matrix_basis), local=matrix(local),
                   bbox=box([mw @ V(v) for v in o.bound_box]),
                   local_bbox=box([local @ V(v) for v in o.bound_box]),
                   materials=[s.material.name if s.material else None for s in o.material_slots],
                   hide_render=o.hide_render, hide_viewport=o.hide_viewport,
                   modifiers=[m.type for m in o.modifiers], data=getattr(o.data,'name',None))
        if o.type == 'LIGHT':
            out.update(energy=float(o.data.energy), color=list(o.data.color),
                       receiver=getattr(getattr(o,'light_linking',None).receiver_collection,'name',None),
                       blocker=getattr(getattr(o,'light_linking',None).blocker_collection,'name',None))
        if o.type == 'MESH':
            out.update(vertices=len(o.data.vertices), faces=len(o.data.polygons),
                       attributes=[a.name for a in o.data.attributes])
        return out
    def node_info(mat):
        if not mat or not mat.node_tree: return None
        out=[]
        for n in mat.node_tree.nodes:
            ins=[]
            for i in n.inputs:
                v = None
                if i.is_linked: v = {'from':i.links[0].from_node.name,'socket':i.links[0].from_socket.name}
                elif hasattr(i,'default_value'): v = scalar(i.default_value)
                ins.append(dict(name=i.name, value=v))
            out.append(dict(name=n.name,type=n.bl_idname,operation=getattr(n,'operation',None),inputs=ins))
        return out
    S.frame_set(290)
    groups={}
    for prefix in ('51 ','61 ','62 ','63 '):
        for c in D.collections:
            if c.name.startswith(prefix):
                groups[c.name]={o.name:object_info(o) for o in c.all_objects}
    jets={}
    for i in range(3):
        root=O['Kestrel.'+str(i)]
        jets[root.name]={o.name:object_info(o,root) for o in root.children_recursive}
    wanted=('Pylon plinth','Slip 07','Exhaust scatter')
    special={o.name:object_info(o) for o in S.objects if any(o.name.startswith(x) for x in wanted)}
    mat_names=sorted({m for d in [*groups.values(),*jets.values(),special] for x in d.values() for m in x['materials'] if m})
    mats={n:node_info(D.materials.get(n)) for n in mat_names}
    flight={}
    kestrel=O['Kestrel.0']
    for f in range(256,323):
        S.frame_set(f)
        mw=kestrel.matrix_world.copy()
        flight[str(f)] = dict(matrix=matrix(mw), location=list(mw.translation),
                              rotation=list(mw.to_quaternion()), euler=[math.degrees(x) for x in mw.to_euler()],
                              bbox=box([mw @ V(v) for v in kestrel.bound_box]))
    for f in range(257,322):
        a=np.asarray(flight[str(f-1)]['location']); b=np.asarray(flight[str(f+1)]['location'])
        flight[str(f)]['world_velocity'] = ((b-a)*15.0).tolist()
    links={o.name:getattr(getattr(o,'light_linking',None).receiver_collection,'name',None)
           for o in S.objects if o.type=='LIGHT'}
    out=dict(source=str(p.R22), frame_window=[256,322], groups=groups, jets=jets,
             special=special, materials=mats, light_links=links, flight=flight)
    dest=p.OUT/'r22_1_probe.json'; p.write(dest,out)
    print('S04 probe written',dest,flush=True)
