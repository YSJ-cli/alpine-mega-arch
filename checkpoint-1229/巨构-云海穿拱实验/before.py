import bpy as b, runpy,sys
from pathlib import Path
p=Path(__file__).parent
s=b.context.scene;r=s.render;c=s.cycles
original=[]
for item,fields in [(r,'resolution_x resolution_y resolution_percentage threads_mode threads use_border use_sequencer use_compositing compositor_device use_persistent_data use_motion_blur use_simplify simplify_subdivision_render filepath'),(r.image_settings,'file_format color_mode color_depth compression'),(c,'device samples use_adaptive_sampling use_denoising denoiser denoising_use_gpu use_light_tree volume_max_steps volume_step_rate max_bounces diffuse_bounces glossy_bounces texture_limit_render'),(s.world.cycles,'sampling_method sample_map_resolution')]:
    for attr in fields.split():original.append((item,attr,getattr(item,attr)))
print('SAVED SETTINGS',[(k,v) for t,k,v in original],flush=True)
try:
    runpy.run_path(str(p/'plate.py'))['preview']('原版',1280,6,'CPU',5)
finally:
    for item,k,v in original:setattr(item,k,v)
    print('RESTORED',[(k,getattr(item,k),v) for item,k,v in original if getattr(item,k)!=v],flush=True)
