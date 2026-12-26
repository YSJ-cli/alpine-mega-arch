from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
import build_r21_storyboard as b
b.init_scene(b.SRC)
b.S.frame_set(666)
V=b.V
O=b.O
center=V((-1229,-650,406))
for o in b.S.objects:
    if 'orb' in o.name and o.name.startswith(('snow ','stone ')):
        m=o.modifiers[0]
        print(o.name,len(o.data.vertices),o.matrix_world, m.name,m.node_group.name)
        print([(s.name,s.identifier,getattr(m.properties.inputs,s.identifier).value.name) for s in m.node_group.interface.items_tree if s.name=='Section'])
        print('inside',sum((o.matrix_world@v.co-center).length<24 for v in o.data.vertices))
o=O['Traverse / wind cornice']
print(o.name,o.matrix_world, len(o.data.vertices),list(o.modifiers),o.active_material.name)
root=O['Explorer · 1.75 m']
p=root.matrix_world.translation
r=V((.55,-.835,0)).normalized()
u=V((-r.y,r.x,0))
print('p',p,r,u)
for y in range(1,13):
    row=[]
    for x in range(-5,8):
        hit,l,n,i=o.ray_cast(o.matrix_world.inverted()@(p+x*r+y*u+V((0,0,40))),V((0,0,-1)))
        assert hit
        row.append(round((o.matrix_world@l-p).z,2))
    print(y,row)
print('axis',O['Survey camp'].matrix_world)
