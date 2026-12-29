"""Read the two SL_AIR files in a factory Blender session. No scene changes."""
import bpy as b
from pathlib import Path
from collections import Counter
from mathutils import Vector
import json,sys

d=b.data
s=b.context.scene
dest=Path(__file__).resolve().parent
short='kit' if len(d.objects)<100 else 'scene'
coll=d.collections['SL_AIR_01 | 贴壁流雾']
group=d.node_groups['SL_AIR_01 · 沿壁输运']
def xyz(v):return [round(float(x),5) for x in v]
def save(name, obj):
    (dest/name).write_text(json.dumps(obj,ensure_ascii=False,indent=1),encoding='utf8')
def details(o):
    mat=o.active_material
    node=next(n for n in mat.node_tree.nodes if n.type=='GROUP')
    assert node.node_tree==group
    return dict(id=o['编号'],name=o.name.split('  ',1)[-1],region=o['源区'],mps=o['速度 m/s'],
                corners=[xyz(o.matrix_world@Vector(v)) for v in o.bound_box],
                xyz=xyz(o.matrix_world.translation),values={i.name:round(i.default_value,6) for i in node.inputs},
                display=o.display_type)
air=[details(o) for o in sorted(coll.all_objects,key=lambda o:o['编号'])]
assert [x['id'] for x in air]==list(range(1,22))
assert all(x['mps']==x['values']['流速'] for x in air)
data=dict(note=coll.get('使用说明'),items=air,node=group.name,nodes=len(group.nodes),
          driver=[x.driver.expression for x in group.animation_data.drivers],
          global_speed=group.nodes['Speed'].outputs[0].default_value,global_density=group.nodes['Density'].outputs[0].default_value)
save(short+'-air.json',data)
about=dict(file=Path(d.filepath).name,blender=b.app.version_string,sourceVersion=list(d.version),libraries=list(d.libraries.keys()),
        scenes=list(d.scenes.keys()),frames=[s.frame_start,s.frame_end],current=s.frame_current,fps=s.render.fps,
        objects=len(d.objects),camera=s.camera.name if s.camera else None,cameras=[o.name for o in s.objects if o.type=='CAMERA'],
        imagesPacked=sum(bool(i.packed_file) for i in d.images),volumesPacked=sum(bool(v.packed_file) for v in d.volumes),
        assetsMissing=[x.name for x in [*d.images,*d.volumes] if getattr(x,'source','FILE')=='FILE' and x.filepath and not x.packed_file and not Path(b.path.abspath(x.filepath)).is_file()],
        collections=[(c.name,len(c.objects),c.hide_render,c.hide_viewport) for c in d.collections])
save(short+'-inspect.json',about)
print('STATS',str(about)[:1250],flush=True)
print('GROUP',data['note'],data['global_speed'],data['global_density'],data['driver'],flush=True)
print('SAMPLE',air[0],flush=True)
if short=='scene':
    mesh=[]
    for o in s.objects:
        if o.type not in ('MESH','CURVE'): continue
        w=o.matrix_world
        center=w@(sum((Vector(p) for p in o.bound_box),Vector())/8)
        mesh.append([o.name,o.type,[c.name for c in o.users_collection],o.hide_viewport,o.hide_render,xyz(center),xyz(o.dimensions),len(o.data.vertices) if o.type=='MESH' else 0,list(o.modifiers.keys())])
    save('mesh-list.json',mesh)
    print('LARGE',sorted(mesh,key=lambda m:-m[7])[:5])
