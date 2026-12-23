"""Regenerate the standalone modelling study with no environment geometry or graphics."""
import sys,bpy,importlib
from pathlib import Path
root=Path(__file__).resolve().parent;sys.path.insert(0,str(root))
bpy.ops.wm.read_factory_settings(use_empty=True)
from assembly import *
from airframe import flight
from aviation import create,fleet
kind=sys.argv[-1] if '--' in sys.argv else 'Kestrel'
span,height=fleet.get(kind,(30,9));ratio=span/30.
S.world=bpy.data.worlds.new('Studio')
importlib.import_module('02_materials_clouds_sky').setup(True)
importlib.import_module('04_render').config('white')
for k,m in M.items():
 c={'glass':.285,'dark':.17,'iron':.39,'bright':.79,'steel':.56,'rust':.47}.get(k,.705)
 m.diffuse_color=(c,c,c,1);bs=m.node_tree.nodes['Principled BSDF'];bs.inputs['Base Color'].default_value=m.diffuse_color;bs.inputs['Roughness'].default_value=.53
if kind=='Kestrel':flight(1,True)
else:create(kind,True)
build_parts()
group('12   /   Product stage')
S.world.node_tree.nodes['Background'].inputs[0].default_value=(.099,.121,.152,1)
for p,e,size,col in [((-10,-17,28),11200,17,(1,.966,.921)),((13,23,14),12400,12,(.815,.894,1)),((24,-12,5),3700,9,(1,.88,.77)),((-15,5,0),460,8,(.69,.79,1))]:
 d=bpy.data.lights.new('Softbox','AREA');d.energy=e*ratio**2;d.size=size*ratio;d.color=col
 o=obj('Softbox',d,V(p)*ratio);o.rotation_euler=(-V(p)).to_track_quat('-Z','Y').to_euler()
S.render.resolution_x=1280;S.render.resolution_y=720;S.cycles.samples=24;S.cycles.adaptive_threshold=.023;S.cycles.max_bounces=3
S.frame_start=1;S.frame_end=4;S.unit_settings.system='METRIC'
for j,(pt,dist,ortho) in enumerate([((-43,-37,24),0,0),((46,-31,19),0,0),((0,0,48),61,1),((-48,0,9),36,1)],1):
 d=bpy.data.cameras.new('Profile.%d'%j);d.lens=53 if kind!='Kestrel' else 58
 if ortho:d.type='ORTHO';d.ortho_scale=dist*ratio
 center=V(({'Tern':-2,'Atlas':-.52}.get(kind,0),0,{'Atlas':.65,'Tern':.91,'Pika':0}.get(kind,.29)))
 o=obj('View.%d'%j,d,V(pt)*ratio+center);o.rotation_euler=(-V(pt)).to_track_quat('-Z','Y').to_euler()
 S.timeline_markers.new('Study %d'%j,frame=j).camera=o
 if j==1:S.camera=o
for a in bpy.context.screen.areas:
 if a.type=='VIEW_3D':
  a.spaces.active.overlay.show_overlays=False;a.spaces.active.region_3d.view_perspective='CAMERA';a.spaces.active.region_3d.view_camera_zoom=7
S.frame_set(1);bpy.context.preferences.filepaths.save_version=0
S.render.filepath='//'+kind+'_'
bpy.ops.wm.save_as_mainfile(filepath=str(root/'outputs'/(kind+'_clay.blend')),compress=True)
for j in range(1,5):
 S.frame_set(j);S.render.filepath=str(root/'work'/kind/(str(j)+'.png'));bpy.ops.render.render(write_still=True)
