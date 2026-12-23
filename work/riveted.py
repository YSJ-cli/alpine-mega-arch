"""Still F440. Balance old galvanised silver with storm-exposed anodised and rust streaks."""
from pathlib import Path
import bpy,sys,os,time,math
work=Path(__file__).resolve().parent;proj=work.parent;sys.path[:0]=[str(work),str(proj)]
from pathlight import set_quality,S,Graph
from assembly import *
from viaduct import spans
from hub_square import podium,perimeter
from bpy_extras.object_utils import world_to_camera_view
tag=sys.argv[sys.argv.index('--')+1]
study=tag.startswith('study')
start=time.time()
def temper():
 bases={'skin':(.452,.479,.503),'steel':(.253,.279,.308),'iron':(.114,.138,.161),'ash':(.356,.389,.421),'bright':(.516,.54,.556),'pipe':(.12,.137,.156)}
 for name,tint in bases.items():
  m=M[name];g=Graph.__new__(Graph);g.t=m.node_tree;g.count=0
  bs=next(n for n in g.t.nodes if n.type=='BSDF_PRINCIPLED')
  out=next(n for n in g.t.nodes if n.type=='OUTPUT_MATERIAL')
  geo=next(n for n in g.t.nodes if n.type=='NEW_GEOMETRY')
  ao=next(n for n in g.t.nodes if n.type=='AMBIENT_OCCLUSION')
  def base(i):return bs.inputs[i].links[0].from_socket
  col=base('Base Color');metal=base('Metallic');rough=base('Roughness')
  p=geo.outputs['Position']
  pat=g.noise(g.vec(p,(.76,.76,.164)),.343,4,.56,'Old galvanized sheet · leaching')
  fleck=g.noise(p,1.56,3,.543,'Blasted zinc · dull facets')
  val=g.ramp(g.add(g.mul(pat,.607),g.mul(fleck,.393)),.347,.672)
  zinc=g.mix(val,tuple(.69*v for v in tint),tuple(1.136*v for v in tint))
  sheltered=g.sub(1,ao.outputs['AO'])
  zinc=g.mix(g.mul(sheltered,.625),zinc,(.032,.032,.035))
  dusting=g.mul(.32,g.ramp(g.add(g.z(geo.outputs['Normal']),g.mul(.74,g.sub(fleck,.5))),.99,1.157))
  zinc=g.mix(dusting,zinc,(.748,.825,.893))
  mix=g.mul(.554 if name in ('skin','steel','ash') else .417,g.sub(1,g.mul(sheltered,.659)))
  g.put(bs,'Base Color',g.mix(mix,col,zinc))
  g.put(bs,'Metallic',g.add(g.mul(metal,.738),g.mul(.264,g.sub(.543,g.mul(.51,dusting)))))
  g.put(bs,'Roughness',g.add(.16,g.mul(.76,rough)))
  g.put(bs,'Coat Weight',.025);g.put(bs,'Coat Roughness',.464)
  bp=next(n for n in g.t.nodes if n.type=='BUMP');g.put(bp,'Strength',.29)
  g.arrange(out)
def replace():
 # Original toroidal dampers, flight, cables and dock heads remain in their exact positions.
 for col in list(bpy.data.collections):
  if col.name.startswith('03   /   Deck span'):
   for ob in list(col.objects):bpy.data.objects.remove(ob,do_unlink=True)
   bpy.data.collections.remove(col)
 for o in list(S.objects):
  if o.name.startswith('Foundation bow') or o.name.startswith('Service loop'):
   bpy.data.objects.remove(o,do_unlink=True)
 # Reduce the veil immediately in front of the service deck only. Retain the wind over the arch.
 m=M['Blowing snow / clearjet']
 g=Graph.__new__(Graph);g.t=m.node_tree;g.count=0
 scat=next(n for n in g.t.nodes if n.type=='PRINCIPLED_VOLUME')
 out=next(n for n in g.t.nodes if n.type=='OUTPUT_MATERIAL')
 pts=g.new('NewGeometry');sep=g.new('SeparateXYZ');g.put(sep,0,pts.outputs['Position'])
 # Loosen the scud around the west arm without affecting either snow peak.
 east=g.ramp(sep.outputs[0],-120.,-414.)
 zd=g.op('ABSOLUTE',g.sub(sep.outputs[2],91.),0.)
 yd=g.op('ABSOLUTE',g.add(sep.outputs[1],96.),0.)
 stripe=g.mul(g.ramp(zd,139,42),g.ramp(yd,316,78))
 g.put(scat,'Density',g.mul(.013,g.sub(1.,g.mul(.57,g.mul(east,stripe)))))
 g.arrange(out)
 # The courier follows the lower clearance envelope.
 S.objects['Kestrel.2'].location+=V((-14,-13,-25))
 temper();spans();podium();perimeter();build_parts()
 for _,col in links.items():
  for ob in col.objects:ob.cycles.use_motion_blur=False
 print('ASSEMBLY',len(links),len(S.objects),flush=True)
S.frame_set(440);assert S.camera.name.startswith('C06') and S.camera.data.lens==35
if not any(col.name.startswith('30  /  ') for col in bpy.data.collections):replace()
r=S.render;c=S.cycles
set_quality('test' if study else 'still')
S.frame_set(440);S.frame_start=440;S.frame_end=440
r.resolution_x=1280 if study else 1920;r.resolution_y=r.resolution_x*9//16
c.samples=14 if study else 256;c.adaptive_min_samples=7 if study else 32;c.adaptive_threshold=.061 if study else .016
r.use_motion_blur=True;r.motion_blur_shutter=.316;r.motion_blur_position='CENTER'
S.view_settings.exposure=-.094
r.use_persistent_data=False
folder=work/'wind';r.filepath=str(folder/(tag+'.png'))
bpy.context.preferences.filepaths.save_version=0
if not study:bpy.ops.wm.save_as_mainfile(filepath=str(folder/(tag+'.blend')),compress=True)
print('SHOT',S.camera.name,S.camera.location[:],S.frame_current,c.samples,'PREP SEC',round(time.time()-start,2),flush=True)
bpy.ops.render.render(write_still=True)
print('OK',tag,'TIME',round(time.time()-start,2),flush=True)
