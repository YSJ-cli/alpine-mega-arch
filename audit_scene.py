"""Read back the locked .blend and validate its edited cuts and animated transforms."""
import bpy,sys,json,math
from pathlib import Path
from mathutils import Vector as V,Euler
from mathutils.bvhtree import BVHTree
s=bpy.context.scene;root=Path(__file__).resolve().parent
def anim(o,attr):
 a=o.animation_data.action
 curves=sorted([c for layer in a.layers for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves if c.data_path==attr],key=lambda c:c.array_index)
 assert curves,(o.name,attr)
 return lambda f:V(tuple(c.evaluate(f) for c in curves))
cuts=sorted(s.timeline_markers,key=lambda m:m.frame)
assert [m.frame for m in cuts]==list(range(1,481,80))
assert (s.frame_start,s.frame_end,s.render.fps)==(1,480,24)
assert [round(m.camera.data.lens) for m in cuts]==[85,35,24,50,100,35]
assert s.render.engine=='CYCLES' and s.cycles.samples==128 and s.render.use_motion_blur and s.cycles.use_denoising
assert not any(o.type=='FONT' for o in s.objects)
report={'version':bpy.app.version_string,'markers':[],'fps':s.render.fps,'samples':s.cycles.samples,'denoiser':s.cycles.denoiser,'volume':s.cycles.volume_bounces,'step':s.cycles.volume_step_rate,'instances':sum(len(o.data.vertices) for o in s.objects if o.type=='MESH' and any(m.type=='NODES' for m in o.modifiers)),'look':s.view_settings.look}
dg=bpy.context.evaluated_depsgraph_get()
relief=[BVHTree.FromObject(o,dg) for o in s.objects if o.name.startswith(('Snow range','Traverse / wind'))]
def terrain(p):
 h=[b.ray_cast(p,(0,0,-1),5000)[-1] for b in relief];h=[d for d in h if d is not None];return min(h or [5000.])
for i,m in enumerate(cuts):
 c=m.camera
 pos=anim(c,'location');rot=anim(c,'rotation_euler');dist=999999;step=0;angle=0
 for f in range(m.frame,m.frame+80):
  p=pos(f);q=Euler(rot(f)).to_quaternion()
  if f!=m.frame:
   step=max(step,(p-last).length);angle=max(angle,math.degrees(q.rotation_difference(lq).angle))
  last=p;lq=q
  dist=min(dist,terrain(p))
  assert dist>1 and math.hypot(p.x,p.y)>100
 report['markers'].append(dict(start=m.frame,lens=c.data.lens,gate=c.data.sensor_width,camera=c.name,terrain_clearance_m=round(dist,2),max_step=round(step,3),max_turn=round(angle,3)))
report['aircraft']={}
for name in ['Kestrel.0','Kestrel.1','Kestrel.2','Atlas','Tern','Pika']:
 o=s.objects[name];p=anim(o,'location')
 positions=[p(j) for j in range(1,481)];report['aircraft'][name]=dict(speed_max=round(24*max((q-r).length for q,r in zip(positions,positions[1:])),2),closest_to_axis=round(min(math.hypot(q.x,q.y) for q in positions),2))
assert bpy.data.materials['red'].node_tree.animation_data
print('READBACK',json.dumps(report,ensure_ascii=False))
(root/'work'/'scene_audit.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),'utf8')
