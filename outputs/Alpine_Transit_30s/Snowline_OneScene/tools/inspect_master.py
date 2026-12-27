import bpy, json
out = {
  'version': bpy.app.version_string,
  'scenes': [],
  'cameras': [],
  'objects': [],
  'materials': [],
}
for s in bpy.data.scenes:
    out['scenes'].append({'name': s.name, 'camera': s.camera.name if s.camera else None,
                          'frame_start': s.frame_start, 'frame_end': s.frame_end,
                          'res': [s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage],
                          'engine': s.render.engine})
for o in bpy.data.objects:
    if o.type == 'CAMERA':
        out['cameras'].append({'name':o.name,'loc':list(o.location),'lens':o.data.lens,'action':o.animation_data.action.name if o.animation_data and o.animation_data.action else None})
    elif any(x in o.name.lower() for x in ('camera','pelting','snow','blizzard','truck','explorer','s01','s02','s03','s04','s05','s06','m02','m06')):
        out['objects'].append({'name':o.name,'type':o.type,'hide':o.hide_render,'loc':list(o.location)})
for m in bpy.data.materials:
    out['materials'].append({'name':m.name,'nodes':len(m.node_tree.nodes) if m.use_nodes else 0})
print(json.dumps(out,ensure_ascii=False,indent=2))
