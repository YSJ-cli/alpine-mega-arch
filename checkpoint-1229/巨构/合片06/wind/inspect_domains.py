import bpy, sys, json, pathlib, math
sys.dont_write_bytecode=True
out=pathlib.Path(__file__).resolve().parent
s=bpy.context.scene
D=bpy.data
def curves(o):
    ad=o.animation_data
    if not ad:return None
    a=ad.action
    if a:
        bag=a.layers[0].strips[0].channelbag(ad.action_slot)
        if bag:return {fc.data_path+str(fc.array_index):[len(fc.keyframe_points),*[round(fc.evaluate(t),4) for t in (1,474,931,2082)]] for fc in bag.fcurves}
    return [(d.data_path,d.driver.expression) for d in ad.drivers]
def vxyz(v):return [round(float(x),5) for x in v]
def ob(o):
    m=o.matrix_world
    return dict(name=o.name,collections=[c.name for c in o.users_collection],hidden=o.hide_render,vcam=o.visible_camera,parent=o.parent and o.parent.name,mode=o.rotation_mode,loc=vxyz(m.translation),angles=vxyz([math.degrees(a) for a in m.to_euler()]),scale=vxyz(m.to_scale()),bb=[vxyz(o.bound_box[i]) for i in [0,6]],asset=o.data.name,filename=getattr(o.data,'filepath',''),mats=[mat.name for mat in o.data.materials if mat],anim=curves(o),constraints=list(o.constraints.keys()),modifiers=list(o.modifiers.keys()))
def tree(c,blocked=False):
    blocked=blocked or c.exclude or c.collection.hide_render
    if blocked:excluded.add(c.name)
    for x in c.children:tree(x,blocked)
excluded=set();tree(bpy.context.view_layer.layer_collection)
objs=[ob(o) for o in s.objects if o.type=='VOLUME' or o.name in ['R18 / B07 lip contact mist','R18 / Tower base mist']]
r=dict(objects=objs,excluded=list(excluded),sources=bpy.app.version_string,view=bpy.context.view_layer.name)
(out/'domains.json').write_text(json.dumps(r,ensure_ascii=False,indent=1),encoding='utf8')
print('DOMAINS',len(objs))
