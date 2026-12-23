"""Verify the two mountain passages at three rail alignments, including rock and portal forms."""
import bpy,sys,json,math
from pathlib import Path
from mathutils import Vector as V
from bpy_extras.object_utils import world_to_camera_view
s=bpy.context.scene;s.frame_set(440);dg=bpy.context.evaluated_depsgraph_get()
cam=s.camera;report={}
def cast(a,b):
 d=b-a;u=d.normalized();hits=[];p=a.copy()
 for i in range(12):
  if (b-p).dot(u)<.01:break
  hit,at,n,idx,ob,mat=s.ray_cast(dg,p,u,distance=(b-p).length)
  if not hit:break
  if ob.type!="VOLUME" and ob.visible_camera and not ob.hide_render and not ob.name.startswith(('glints','spray','grains','Snow rotor','Cloud field')):
   hits.append([ob.name,tuple(round(v,1) for v in at)])
   if len(hits)>=1:break
  p=at+u*.11
 return hits
for sign,base in [(-1,808),(1,888)]:
 for y in (-15,0,15):
  for z in (108.,122.,136.):
   a=V((sign*775.,y,z));b=V((sign*1110.,y,z))
   report[str((sign,y,z))]=cast(a,b)
 for y in [-31.,-17.,0.,17.,31.]:
  x=sign*(base-(1.31*y if sign<0 else 0.))
  for z in [112.,127.,144.]:
   p=V((x,y,z));q=world_to_camera_view(s,cam,p)
   v=cast(cam.location,p)
   report['eye'+str((sign,y,z))]=[int(q.x*1920),1080-int(q.y*1080),v]
print('SECTION')
for k,v in report.items():
 print(k,v)
Path(__file__).with_suffix('.json').write_text(json.dumps(report,indent=2),'utf8')
