import bpy,sys,os,numpy as np,json,math,runpy
from mathutils import Vector as V
from pathlib import Path
r=Path(__file__).parent
# only load local mesh blocks to inspect the two grids
with bpy.data.libraries.load(str(r/'雪线巨拱_联合07_02北壁.blend'),link=False) as (src,trg):
 print('names',[n for n in src.meshes if any(k in n.lower() for k in ('traverse','sastrugi','granite','cornice','summit','snow range','stratocumulus','survey camp'))]);trg.meshes=[n for n in src.meshes if any(k in n.lower() for k in ('traverse','sastrugi','cornice','stratocumulus'))]
for m in trg.meshes:
 print(m.name,len(m.vertices),[ma.name for ma in m.materials if ma],flush=True);co=np.empty((len(m.vertices),3),np.float32);m.vertices.foreach_get('co',co.ravel());print(co[:3],co.min(0),co.max(0));
 if len(co)==210320:
  print(co[478],co[-1]);np.save(r/'traverse.npy',co.reshape(-1,478,3))
