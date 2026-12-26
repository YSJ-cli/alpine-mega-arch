import bpy, mathutils
from pathlib import Path
D=bpy.data
S=bpy.context.scene
print(bpy.app.version,bpy.app.tempdir,S.cycles.volume_step_rate if hasattr(S.cycles,'volume_step_rate') else '?',S.cycles.volume_max_steps if hasattr(S.cycles,'volume_max_steps') else '?',S.cycles.volume_bounces, S.cycles.transparent_max_bounces)
assert Path(bpy.app.tempdir).resolve().is_relative_to(Path('D:/alpine-mega-arch/.tmp'))
def val(s):
 if s.is_linked:return '@'+s.links[0].from_node.name
 a=getattr(s,'default_value',None)
 if isinstance(a,float):return round(a,7)
 if type(a) is str:return a
 if hasattr(a,'__iter__'):return [round(i,4) for i in a]
 return a
def dump(m,filter=[]):
 print(m.name)
 for n in m.node_tree.nodes:
  if filter and n.name not in filter and n.type!='PRINCIPLED_VOLUME':continue
  print(' ',n.name,n.type,getattr(n,'operation',''),[(s.name,val(s)) for s in n.inputs if s.enabled and not s.hide and (n.type!='PRINCIPLED_VOLUME' or s.name in ['Density','Density Attribute','Color','Anisotropy','Emission Color','Emission Strength'])])
dump(S.world,['Sky Texture','Math.095','Mix (Legacy).022','Mix (Legacy).017','Mix (Legacy).018','Background','Background.001'])
for m in D.materials:
 if 'rock' in m.name.lower() or 'iron' in m.name.lower() or 'steel' in m.name.lower(): dump(m,['Math.080','Math.079','Mix (Legacy).007','Emission.001'])
 if m.name.startswith(('R18.2 /','R18.3 /')):dump(m,['R18_2_DistantSkyReturn','R18_2_SoftSky'])
 elif m.name.startswith(('MX / R18 B07','MX / R18 Tower','MX / wind snow','Blowing snow','Ice / Snow','Ice / Entrained','R8 / Stormlight','Droplets')):dump(m)
for o in D.objects:
 if o.type=='VOLUME' or 'snow particles' in str(o.active_material) or o.type=='LIGHT' and o.data.type in ('AREA','SUN') and o.data.energy>20000 or o.name.startswith(('Stormlight','Break /')):print('OBJ',o.name,o.visible_shadow,o.hide_render,o.active_material.name if o.active_material else '-', getattr(o.data,'energy',''),list(o.dimensions))
for i,f in enumerate([114,182,286,422,548,666]):
 S.frame_set(f)
 o=S.camera
 print(o.name,o.data.lens,o.data.sensor_width,o.data.shift_x,o.data.shift_y,o.data.clip_start,o.matrix_world.translation,o.matrix_world.to_3x3().inverted()@mathutils.Vector((.741797,-.670625,0)),o.data.view_frame(scene=S)[0])
print('CYCS',[(k,str(getattr(S.cycles,k))) for k in dir(S.cycles) if 'volume' in k or 'clamp' in k])
