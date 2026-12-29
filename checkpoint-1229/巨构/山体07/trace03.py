import bpy,numpy as np,math,json,sys
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from pathlib import Path
r=Path(__file__).parent
with bpy.data.libraries.load(str(r/'雪线巨拱_联合07_02北壁.blend'),link=False) as (src,trg):
 trg.objects=[n for n in src.objects if n in ['S02B | 舱内参考 · 停渲','S02B | world registration','V5L | 01 座舱','R21 / OTS Sastrugi Ridge','Explorer · 1.75 m','Traverse / wind cornice','Snow range  /  42 km','Stratocumulus · opaque multiple scatter core','East cut','Foreground nunatak · cornice','Northern abutment','Overcut cornice']]
s=bpy.context.scene;obs=trg.objects
for o in obs:
 if o:s.collection.objects.link(o)
s.render.resolution_x=2560;s.render.resolution_y=1440
s.frame_set(313);dg=bpy.context.evaluated_depsgraph_get();trees=[]
for ob in obs:
 print(ob.name,ob.parent,ob.location,'hidden',ob.hide_render,'move',ob.animation_data,'mods',list(ob.modifiers));
 if ob.type=='MESH':trees.append((ob,BVHTree.FromObject(ob,dg)))
cam=s.objects['S02B | 舱内参考 · 停渲']; print('constraints',list(cam.constraints),cam.data.lens,cam.data.sensor_width,flush=True)
hood=V((-1233.16235,-652.89471,407.81418));path=[];out={}
for f in range(241,601):
 s.frame_set(f);m=cam.matrix_world;p=m.translation;path.append(list(p));q=m.to_quaternion();a,b,k,d=cam.data.view_frame(scene=s);hv=m.inverted()@hood; u=(hv.x*(-a.z)/-hv.z-d.x)/(a.x-d.x);v=(hv.y*(-a.z)/-hv.z-d.y)/(k.y-d.y);hproj=1.75*(-a.z)/(-hv.z)/(d.y-k.y)*1440
 if f not in [241,270,313,350,390,420,430,440,445,449,454,458,460,462,464,466,468,470,472,478,482,490,500,528,580,600] and not (0<u<1 and 0<v<1 and hproj>55):continue
 grid=[];cnt={};depth={};norms={}
 for iy in range(18):
  line=''
  for ix in range(32):
   vec=(q@(d+(ix+.5)/32*(a-d)+(iy+.5)/18*(k-d))).normalized();hits=[]
   for ob,t in trees:
    if ob.hide_render:continue
    shift=ob.matrix_world.translation;co,no,i,l=t.ray_cast(p-shift,vec)
    if co is not None:hits.append((l,ob.name,co+shift,no.z))
   if not hits:line+=' ';continue
   l,n,loc,nz=min(hits);c=n[0] if not n.startswith('Stratocumulus') else 'C';line+=c;cnt[c]=cnt.get(c,0)+1;depth.setdefault(c,[]).append(l);norms.setdefault(c,[]).append(nz)
  grid.append(line)
 out[f]=dict(eye=list(p),uv=[u,v],dist=hv.length,pixels=hproj,count=cnt,grid=grid,depth={c:np.percentile(a,[0,50,95]).round(2).tolist() for c,a in depth.items()},slope={c:np.percentile(a,[10,50,90]).round(3).tolist() for c,a in norms.items()});print(f,'eye',np.round(p,1),'hood',np.round([u,v,hv.length,hproj],3),cnt,flush=True)
(r/'cam03.json').write_text(json.dumps(out,indent=1),encoding='utf8');np.save(r/'flight.npy',np.array(path))
