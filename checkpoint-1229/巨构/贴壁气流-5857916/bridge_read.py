"""Extract the bridge's structural geometry at the source frame, for local inspection."""
import bpy,json,numpy as np
from pathlib import Path
from mathutils import Vector
src=Path(__file__).parent
d=bpy.data
S=bpy.context.scene
key=('parallel arches','blade columns','Continuous pier','pin suspension','Cantilever ','Summit survey','Trussed double deck','Widened transfer table','outer service ledge','Axial bearing','inspection race','Compression straps','traction lifts','inspection shoes','Frost caps','Arch · external','twin approach fingers','service gantry')
collections=[c for c in d.collections if any(k in c.name for k in key)]
print('COLL',len(collections),flush=True)
objects={o for c in collections for o in c.objects if not o.hide_viewport and not o.hide_render and o.type in ('MESH','CURVE')}
print('ACTIVE',len(objects),flush=True)
inst=[];raw=[]
for o in sorted(objects,key=lambda x:x.name):
    if 'Field assembly' in o.modifiers:
        m=o.data
        attrs={}
        for a in m.attributes:
            if a.domain!='POINT' or a.data_type not in ('FLOAT_VECTOR','FLOAT','FLOAT_COLOR','QUATERNION'):continue
            length={'FLOAT_VECTOR':3,'FLOAT':1,'FLOAT_COLOR':4,'QUATERNION':4}[a.data_type]
            v=np.empty(length*len(a.data),dtype=np.float32)
            a.data.foreach_get({'FLOAT_VECTOR':'vector','FLOAT':'value','FLOAT_COLOR':'color','QUATERNION':'value'}[a.data_type],v)
            attrs[a.name]=v.reshape(-1,length).tolist()
        inst.append((o.name,o.users_collection[0].name,[list(row) for row in o.matrix_world],attrs))
    else:
        if o.type=='MESH':
            m=o.data
            if not len(m.vertices):continue
            vs=[list(o.matrix_world@v.co) for v in m.vertices]
            tris=[list(t.vertices) for t in m.loop_triangles]
            raw.append((o.name,vs,tris))
        elif o.type=='CURVE':
            for spline in o.data.splines:
                vs=[list(o.matrix_world@v.co.xyz) for v in spline.points] or [list(o.matrix_world@v.co) for v in spline.bezier_points]
                raw.append((o.name,vs,o.data.bevel_depth))
print('BATCHES',len(inst),'RAW',len(raw),flush=True)
for name,c,m,a in inst:
    if 'arches' in c:
        print(name,[(k,x[0]) for k,x in a.items()],flush=True)
        break
(src/'bridge-data.json').write_text(json.dumps([inst,raw],ensure_ascii=False,separators=(',',':')),encoding='utf8')
for o in objects:
    if 'Field assembly' in o.modifiers:
        mod=o.modifiers['Field assembly']
        print('NODES',[(n.type,n.name,getattr(n,'attribute_name',''),[p.default_value for p in n.inputs if p.name=='Name' and hasattr(p,'default_value')]) for n in mod.node_group.nodes][:40],flush=True)
        break
