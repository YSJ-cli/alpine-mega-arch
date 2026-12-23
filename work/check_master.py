"""Verify the delivered tunnel and camera geometry on the serialized single-frame endpoint."""
import bpy,sys,math,os,json
from pathlib import Path
from mathutils import Vector as V
from bpy_extras.object_utils import world_to_camera_view as project
root=Path(__file__).resolve().parent
s=bpy.context.scene;s.frame_set(440);cam=s.camera;dg=bpy.context.evaluated_depsgraph_get()
assert s.frame_start==s.frame_end==s.frame_current==440
assert cam.name.startswith('C06') and cam.data.lens==35.
assert s.render.engine=='CYCLES' and s.cycles.samples==256 and s.cycles.diffuse_bounces==s.cycles.glossy_bounces==s.cycles.volume_bounces==6
assert (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)==(2560,1440,100)
assert len([o for o in s.objects if o.name.startswith('Locked coil strand')])==32
assert not any(o.type=='FONT' for o in s.objects)
assert all(n in s.objects for n in ('Kestrel.0','Kestrel.1','Kestrel.2','Pika','Tern','Atlas'))
checks={'frame':s.frame_current,'cam':cam.name,'engine':s.render.engine,'look':s.view_settings.look,'denoiser':s.cycles.denoiser,'sun':[], 'grid':{},'ext':[],'hits':[],'path_tests':0,'visible':{},'size':{}}
for o in s.objects:
 if o.type=='LIGHT' and o.data.type=='SUN':checks['sun']=[math.degrees(math.asin((o.matrix_world.to_quaternion()@V((0,0,1))).z)),o.data.energy]
 if o.name.startswith(('Octagonal transfer core','Bell-shaped pier head','Pylon plinth','Gallery visor','Axial fluted core')):checks['size'][o.name]=[round(x,2) for x in o.dimensions]
for v in bpy.data.volumes:
 if not v.users:continue
 assert v.packed_file and v.packed_file.size>0,v.name
 v.grids.load();assert v.grids.is_loaded and 'density' in v.grids.keys(),v.name
 checks['grid'][v.name]=v.packed_file.size
for f in bpy.utils.blend_paths(absolute=True,packed=False):
 if f and not os.path.exists(f):checks['ext'].append(f)
print('VOLUMES',checks['grid'],'MISSING',checks['ext'],flush=True)
def cast(a,b):
 d=b-a;u=d.normalized();p=a.copy()
 for i in range(10):
  if (b-p).dot(u)<.01:return None
  hit,at,n,idx,ob,mat=s.ray_cast(dg,p,u,distance=(b-p).length)
  if not hit:return None
  if ob.type!="VOLUME" and ob.visible_camera and not ob.hide_render and not ob.name.startswith(('glints','spray','grains','Snow rotor','Cloud field')):
   return [ob.name,[round(x,1) for x in at]]
  p=at+u*.11
for sign,base in [(-1,808),(1,888)]:
 def path(d,y,z):return V((sign*d,y+sign*.00151*max(0,d-1120.)**2,z))
 segments=[775.,1110.,1160.,1200.,1240.,1280.,1320.,1358.]
 for y in (-25,-15,0,15,25):
  for z in (106.,116.,124.,132.,136.):
   for u,v in zip(segments[:-1],segments[1:]):
    checks['path_tests']+=1
    hit=cast(path(u,y,z),path(v,y,z))
    if hit:checks['hits'].append([sign,y,z,u,v,hit])
 for y in (-17.,0.,17.):
  x=sign*(base-(1.31*y if sign<0 else 0.))
  for z in (117.,131.,143.):
   p=V((x,y,z));q=project(s,cam,p);v=cast(cam.location,p)
   checks['visible'][str((sign,y,z))]=[int(q.x*2560),1440-int(q.y*1440),v]
 print('TUNNEL',sign,checks['path_tests'],len(checks['hits']),flush=True)
print('ACCESS',checks['hits'][:15]);print('SIGHTLINES',checks['visible'])
(root/'check_master.json').write_text(json.dumps(checks,indent=2,ensure_ascii=False),'utf8')
assert not checks['ext']
print('END READBACK')
