import bpy, math, runpy,json,hashlib
from pathlib import Path
from mathutils import Vector
B=Path('D:/alpine-mega-arch-backup-20261227-023304/outputs/Alpine_Transit_30s/PV_Stormlight_R13')
def finish(meta):
 s=bpy.context.scene;D=bpy.data;shot=meta['shot'];hall=shot=='T12'
 file=B/'bridge/storm.py';fx=runpy.run_path(str(file));contract=json.loads((B/'source/contract.json').read_text('utf-8-sig'))
 recipe=fx['setup'](s,hall,contract)
 s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.gamma=1;s.view_settings.use_white_balance=False
 s.view_settings.exposure={'T05':-.12,'T06':-.08,'T08':-.08,'T09':-.08,'T12':.28}[shot]
 grp=D.collections[meta['tower']['collection']];bound={}
 for ob in grp.objects:
  if ob.name.startswith('T237'):continue
  key='Panel' if 'Panel' in ob.name else 'Tower' if 'Tower' in ob.name or 'projected' in ob.name else 'Deck'
  donor=s.objects.get('R6 | '+key) or s.objects.get(key)
  mat=donor.material_slots[0].material
  if ob.name.startswith('Opening |'):
   mat=mat.copy();mat.name='Frosted concrete / return '+ob.name
   surface=fx['Surface'](mat);surface.set('Metallic',.04);surface.set('Roughness',.63);surface.set('Emission Strength',0.);surface.set('Base Color',surface.mix(.68,surface.old('Base Color'),(.43,.48,.53,1)))
  ob.material_slots[0].link='OBJECT';ob.material_slots[0].material=mat;bound[ob.name]=mat.name
 assert len(bound)==6 and not any(o.name.startswith('Portal | diffuse daylight') for o in s.objects)
 # Cool skylight reflected through the west mouth, not a self-lit soffit.
 if not hall:
  light=D.lights.new('West / indirect snow sky','AREA');light.shape='RECTANGLE';light.size=30;light.size_y=8;light.energy=8300;light.color=(.62,.77,1)
  ob=D.objects.new(light.name,light);s.collection.objects.link(ob);ob.location=(-123,0,108);ob.rotation_euler=Vector((1,0,.14)).to_track_quat('-Z','Y').to_euler();ob.visible_glossy=False
  recipe['west_return_W']=light.energy
 recipe['rebound_centre']=bound;recipe['shader_source']=str(file);recipe['shader_hash']=hashlib.sha256(file.read_bytes()).hexdigest();meta['lighting']=recipe
 meta['shutter']=.17

