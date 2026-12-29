import bpy as b,re,sys,json
from mathutils import Vector
from pathlib import Path
P=Path(__file__).parent
s=b.context.scene;d=b.data
def vec(p):return [round(x,4)for x in p]
def entry(o):
 q=o.matrix_world
 return [o.name,o.type,vec(q.translation),vec(o.dimensions),[c.name for c in o.users_collection],o.hide_render,o.parent.name if o.parent else '',vec(q.to_euler()),vec(q@Vector(tuple(sum(pt[i]for pt in o.bound_box)/8 for i in range(3))))if o.type=='MESH' else []]
(P/'world-index.json').write_text(json.dumps([entry(o)for o in s.objects],ensure_ascii=False),encoding='utf8')
(P/'all-collections.txt').write_text('\n'.join(str(len(c.objects))+' '+str(c.hide_render)+' '+c.name for c in d.collections),encoding='utf8')
print(len(s.objects),'done',flush=True)
