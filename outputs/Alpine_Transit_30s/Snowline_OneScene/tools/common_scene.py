from pathlib import Path
import bpy,sys,json,runpy,math
import truck,s02_world
R=Path.cwd();D=bpy.data;C=bpy.context;read=truck._read
SHARED=R/'S02_Unified_T09.blend'
def init(scene):
 base=read(R/'stage/T09.pending.json')['source'];s02=read(R/'stage/S02.json')
 assert Path(D.filepath)==SHARED and scene.world.name==s02['world']=='Oxygen'
 assert abs(scene.view_settings.exposure-s02['exposure'])<1e-5 and scene.view_settings.view_transform==s02['view']
 assert not any(scene.objects.get(k) for k in ('R6 | Tower','R6 | Panel','R6 | Deck','Raking afternoon'))
 assert scene.objects.get('S02 / cut / Pylon plinth') and scene.objects.get('West | projected carriageway')
 original=scene.objects['Pylon plinth'].material_slots[0].material
 active=scene.objects['S02 / cut / Pylon plinth'].material_slots[0].material
 assert active==original,(active.name,original.name)
 assert all(scene.objects[n].material_slots[0].material.name==m for n,m in base['tower']['bound'].items())
 assert all(D.collections.get(n) for n in base['tower']['road_collections'])
 scene.timeline_markers.clear()
 for o in scene.objects:
  if o.name.startswith(('Wind / snow exposure ','PV / Spindrift / ')):o.hide_render=True;o.hide_viewport=True
 print('S02 SHARED',SHARED,scene.world.name,active.name,flush=True)
 return base

def traffic(s,shot):
 base=init(s);meta,asset,orig,ref,tower,report=truck._resolve(shot);hall=shot=='T12'
 meta['source_sha256']=truck._verify(meta['source_blend'],asset['sha256']);assert base['tower']['sha256']==tower['sha256']
 meta.update(tower=base['tower'],lighting=base['lighting'],unchanged_materials=base['unchanged_materials'],master_scene=base['master_scene'],shared_build=SHARED.as_posix(),scene_name=s.name,shutter=.17)
 if hall:
  for name in base['source_cols']:
   if name.startswith('02    /    West carriageway'):continue
   col=D.collections[name];col.hide_render=col.hide_viewport=True
   if col.name in s.collection.children:s.collection.children.unlink(col)
  rows=read(R/'review/inventory_east.json')['collections'];cols=[n for n in rows if n.startswith(('12    /    T237 traffic','R6  /  313','14    /    Entrance crosswind'))]
  old={m.as_pointer() for m in D.materials};groups,cams=s02_world.append(s,meta['source_blend'],cols,[meta['camera']]);cam=cams[0]
  for m in list(D.materials):
   if m.as_pointer() in old:continue
   name=m.name.split('.')[0]
   if name!=m.name and (name.startswith('R4 | ') or name.startswith('R6 / ')) and D.materials.get(name):m.user_remap(D.materials[name])
  meta['source_cols']=cols
 else:
  cam=s.objects.get(meta['camera'])
  if cam is None:cam=s02_world.append(s,meta['source_blend'],[],[meta['camera']])[1][0]
  meta['source_cols']=base['source_cols']
 s.camera=cam;s.frame_set(meta['source']);C.view_layer.update()
 for col in D.collections:
  if col.name.startswith(('08    /    S01 crosswind','14    /    Entrance crosswind')):col.hide_render=True
 meta.update(truck._inspect(s,asset,orig,ref,hall,shared=True));meta['weather_source']='S02 five depth bands, donor wind disabled';return meta
