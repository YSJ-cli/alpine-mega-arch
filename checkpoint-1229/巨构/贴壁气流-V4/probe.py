import bpy as b, math, json
from mathutils import Vector
from pathlib import Path
s=b.context.scene
def short(x):return str(x)[:160]
print('scene',[(k,short(v)) for k,v in s.items() if 'wind' in k.lower() or 'gust' in k.lower() or '风' in k])
print('fields',[(o.name,o.field.strength) for o in s.objects if o.field and o.field.type=='WIND'][:8])
print('world',s.world, s.render.engine,s.view_settings.view_transform,s.view_settings.look,s.view_settings.exposure, s.render.resolution_x,s.render.resolution_y)
print('nodegroups', [k for k in b.data.node_groups.keys() if any(t in k.lower() for t in ['wind','风','gust','flight','pelting'])][:50])
print('objects',[k for k in b.data.objects.keys() if any(t in k.lower() for t in ['wind','风力','gust','weather'])][:22])
print('props',[(o.name,[(k,short(v)) for k,v in o.items() if 'wind' in k.lower() or 'gust' in k.lower() or '风' in k]) for o in s.objects if any('wind' in k.lower() or 'gust' in k.lower() or '风' in k for k in o.keys())][:10])
print('markers',[(t.frame,t.name,t.camera.name if t.camera else '') for t in s.timeline_markers][:22])
print('texts',b.data.texts.keys()[:30])
print('lights',[(o.name,o.data.type,o.data.energy) for o in s.objects if o.type=='LIGHT' and not o.hide_render][:10])
print('cam',s.camera.name, s.camera.matrix_world,s.camera.data.lens)
print('lib',b.app.version_string)
for n in b.data.node_groups:
 if 'Flight' in n.name or '风力' in n.name:
  print(n.name,[ (f.data_path,f.driver.expression) for f in n.animation_data.drivers] if n.animation_data else 'no anim')
print('collections',[(c.name,len(c.objects)) for c in b.data.collections if any(k in c.name for k in ('arches','blade columns','Continuous pier','Summit survey','transfer table','Frost caps','Cantilever','Axial bearing','rain','Arch · external'))])
print('frame ',s.frame_current, 'units',s.unit_settings.scale_length)

