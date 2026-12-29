import bpy as b,runpy
from pathlib import Path
p=Path(__file__).parent
s=b.context.scene
env=runpy.run_path(str(p/'cloud_arch.py'))
s.camera.name="S06 | temp"
env['create_clouds'].__globals__['soften']=lambda t:None
env['create_clouds']()
for f in (930,931,1006,1080,1081):
 s.frame_set(f);b.context.view_layer.update()
 print(f,b.data.node_groups[env['GROUP']].nodes[0].outputs[0].default_value,[o.hide_render for o in s.objects if o.name.startswith('07 雾 / ')])
print('packed',b.types.ImagePackedFile.bl_rna.properties.keys(),b.types.PackedFile.bl_rna.properties.keys())
