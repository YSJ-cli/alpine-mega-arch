"""Interface test on exported SL_AIR records. No blender file access."""
from types import SimpleNamespace as NS
import json,math,sys
sys.dont_write_bytecode=True
import air21 as air

class Source(dict):
    pass
class Rotation(list):
    @property
    def z(self):return self[2]
    @z.setter
    def z(self,val):self[2]=val

src=json.loads((air.SOURCE/'scene-air.json').read_text('utf8'))
actual=json.loads((air.ROOT/'air21.json').read_text('utf8'))
assert air.validate(src,actual)==actual['checks']
kit=NS(name=air.NAME,all_objects=[]);scene=NS(collection=NS(children_recursive=[]))
assert air.apply(scene)['status']=='absent'
scene.collection.children_recursive.append(kit)
for a in src['items']:
    obj=Source(编号=a['id'],源区=a['region']);obj['速度 m/s']=a['mps'];obj.name=a['name']
    obj.location=tuple(a['xyz']);obj.scale=(1,1,1);obj.rotation_mode='XYZ';obj.rotation_euler=Rotation([0,0,math.radians(air.yaw_of(a))])
    obj.parent=obj.constraints=obj.animation_data=obj.library=None
    inp={k:NS(default_value=v,is_linked=False) for k,v in a['values'].items()}
    group=NS(type='GROUP',node_tree=NS(name=src['node']),inputs=inp)
    obj.active_material=NS(users=1,node_tree=NS(nodes=[group]));kit.all_objects.append(obj)
kit.all_objects[-1].active_material.users=2
initial=[o.rotation_euler.z for o in kit.all_objects]
try:air.apply(scene)
except ValueError:pass
else:raise AssertionError('Ambiguous input accepted')
assert [o.rotation_euler.z for o in kit.all_objects]==initial
kit.all_objects[-1].active_material.users=1
assert air.apply(scene)['changed']==list(range(1,22)) and not air.apply(scene)['changed']
for a,b,o in zip(src['items'],actual['items'],kit.all_objects,strict=True):
    assert list(o.location)==a['xyz']
    assert all(abs(v-o.active_material.node_tree.nodes[0].inputs[k].default_value)<1e-6 for k,v in b['values'].items())
    for p,q in zip(a['corners'],b['corners'],strict=True):
        assert math.dist(air.rot(p,a['xyz'],math.degrees(o.rotation_euler.z)-air.yaw_of(a)),q)<1e-7
print('PASS 21 data fixtures, 168 corners. Absent / shared material / repeat application checked.')
