"""Read the serialized daylight setup without submitting a render."""
from pathlib import Path
import bpy,json,sys
root=Path(__file__).resolve().parent
s=bpy.context.scene;r=s.render;c=s.cycles
report={"file":Path(bpy.data.filepath).name,"version":bpy.app.version_string,
"engine":r.engine,"resolution":[r.resolution_x,r.resolution_y],"bits":r.image_settings.color_depth,
"view":[s.view_settings.view_transform,s.view_settings.look,round(s.view_settings.exposure,3)],
"lights":{k:len([o for o in s.objects if o.type=='LIGHT' and o.data.type==k]) for k in ('POINT','SUN','AREA')},
"markers":[[m.frame,m.camera.name,m.camera.data.lens] for m in sorted(s.timeline_markers,key=lambda m:m.frame)],
"cycles":{k:getattr(c,k) for k in ('device','samples','adaptive_min_samples','adaptive_threshold','use_denoising','denoiser','use_light_tree','max_bounces','min_light_bounces','diffuse_bounces','glossy_bounces','transmission_bounces','volume_bounces','volume_biased','ao_bounces_render','transparent_max_bounces','caustics_reflective','caustics_refractive')}}
vols=[o for o in s.objects if o.type=='VOLUME']
assert len(vols)==1
v=vols[0];v.data.grids.load()
report['cloud']={'packed':bool(v.data.packed_file),'grids':v.data.grids.keys(),'loaded':v.data.grids.is_loaded,**{x:getattr(v,'visible_'+x) for x in ['camera','shadow','diffuse','glossy','transmission','volume_scatter']}}
assert report['cloud']['packed'] and report['cloud']['loaded'] and 'density' in report['cloud']['grids'] and all(report['cloud'].values())
report['instances']=sum(len(o.data.vertices) for o in s.objects if o.type=='MESH' and any(mod.type=='NODES' for mod in o.modifiers))
assert not any(o.type=='FONT' for o in s.objects)
assert r.engine=='CYCLES' and c.max_bounces==14 and c.volume_bounces==6 and not c.volume_biased and c.diffuse_bounces==6 and c.glossy_bounces==6
assert (r.resolution_x,r.resolution_y,c.samples)==(1920,1080,256)
assert len(report['markers'])==6
for name in ['rock','skin','steel','glass','Mixed-phase droplets']:
 m=bpy.data.materials[name];assert m.node_tree and any(n.type=='OUTPUT_MATERIAL' and any(s.is_linked for s in n.inputs) for n in m.node_tree.nodes)
assert all(k in s.objects for k in ['Kestrel.0','Kestrel.1','Kestrel.2','Pika','Atlas','Tern'])
print('SETTINGS',json.dumps(report,ensure_ascii=False))
(root/'work'/'daylight_settings.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
