import bpy,json
from pathlib import Path
import numpy as np
from collections import Counter
dest=Path(__file__).parent
groups={n:c for n,c,_,_ in json.loads((dest/'bridge-data.json').read_text(encoding='utf8'))[0]}
extra=['90 / T237','93 / Viaduct','92 / Arch','91 / Tower','94 / Tower','Field assembly','11.1   /   Transfer table','S02 | clearance only']
for c in bpy.data.collections:
    if any(c.name.startswith(x) for x in extra):
        for o in c.objects:groups[o.name]=c.name
refs={}
batches={}
dg=bpy.context.evaluated_depsgraph_get()
for ins in dg.object_instances:
    if not ins.is_instance or not ins.parent:continue
    n=ins.parent.name
    if n not in groups:continue
    obj=ins.object
    if obj.type!='MESH':continue
    name=obj.name
    if name not in refs:
        refs[name]=[list(v) for v in obj.bound_box]
    batches.setdefault((n,name),[]).append([list(r) for r in ins.matrix_world][:3])
print('BATCHES',len(batches),sum(map(len,batches.values())),'templates',len(refs),flush=True)
print('COLLECTIONS',Counter(groups[n] for n,m in batches).most_common(30),flush=True)
if batches:
    (dest/'instances.json').write_text(json.dumps([refs,[(groups[n],n,m,batch) for (n,m),batch in batches.items()]],ensure_ascii=False,separators=(',',':')),encoding='utf8')
print('sample',[(n,m,v[0],refs[m][0],refs[m][6])for (n,m),v in list(batches.items())[:2]],flush=True)

