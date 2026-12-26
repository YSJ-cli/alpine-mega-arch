from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
import build_r21_storyboard as b
b.init_scene(b.DST)
from render_angles_r19 import ANGLE_TABLE
scout=b.scout_module()
cam=b.O[ANGLE_TABLE['05'][1]]
b.S.frame_set(538)
scout.hide_effects()
p=cam.matrix_world.translation.copy()
for x in (850,921,989):
    for y in (410,510):
        d=cam.matrix_world.to_3x3()@b.V(((x-512)/1024*cam.data.sensor_width,(288-y)/1024*cam.data.sensor_width,-cam.data.lens))
        ok,q,n,i,ob,m=b.S.ray_cast(b.C.evaluated_depsgraph_get(),p,d.normalized(),distance=300)
        print('HIT',x,y,ob.name,list(q),list(m.translation),list(m.to_scale()),flush=True)
        if x==921 and y==510:anchor=q.copy()
for o in b.S.objects:
    if o.type!='MESH' or 'Field assembly' not in o.modifiers:continue
    close=[]
    for v in o.data.vertices:
        q=o.matrix_world@v.co
        if (q-anchor).length<4.8:close.append((v.index,[round(k,2) for k in q],[round(k,2) for k in o.data.attributes['module_Scale'].data[v.index].vector]))
    if close:print(o.name,'parent',o.parent.name if o.parent else None, o.users_collection[0].name,len(close),close[:4],flush=True)
