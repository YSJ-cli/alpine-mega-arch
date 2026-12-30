import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path.cwd()))
from audit3 import *
s=start(B)
pre=read(D/'check/baseline.json')
times(s,313)
rows=[]
items=[s.objects[n] for n in pre['protected']['snow']]
dg=b.context.evaluated_depsgraph_get()
raw={}
def transform(o):
    return [val(o.parent),val(o.location),val(o.rotation_euler),val(o.rotation_quaternion),val(o.scale),val(o.matrix_basis),val(o.matrix_parent_inverse),anim(o),val(o.data)]
for o in items:
    ev=o.evaluated_get(dg)
    vis=o.visible_get()
    row=[o.name,ev.hide_render,ev.hide_viewport,vis,ev.visible_camera,ev.visible_transmission]
    if vis or not ev.hide_render:row.append(val(ev.matrix_world))
    rows.append(row)
    raw[o.name]=transform(o)
need(all(digest(rows)==r['observed']['snow'] for r in pre['frames']),'source unstable')
write(D/'check/snowbase.json',dict(rows=rows,raw=raw))
stage('snow source',len(rows),sum(row[3] for row in rows))
