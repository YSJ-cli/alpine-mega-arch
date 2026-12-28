"""Blender 5.2. 追加 S03 车辆集合后运行一次。选中的风力场优先，未选时使用场景中唯一的 Wind。
没有 Wind 时创建 3 项可打关键帧的场景属性。仅改动当前场景中 S03 车辆的风驱动，不开关插件，不保存文件。
设 USE_SCENE_PROPERTIES = True 并重跑，恢复巨构四阵风模式。
"""
import bpy, math
USE_SCENE_PROPERTIES = False
scene=bpy.context.scene
hubs=[o for o in scene.objects if '.Weather' in o.name and o.parent and 'SL_Wind' in o.parent and 'Squall' in o and 'East' in o and o.library is None]
if not hubs:raise RuntimeError('需要先追加至少一辆 S03 的完整 Collection。单独关联的集合实例需要先改用追加。')
fields=[o for o in scene.objects if o.field and o.field.type=='WIND']
wind=bpy.context.view_layer.objects.active
if USE_SCENE_PROPERTIES:wind=None
elif wind not in fields:
    if len(fields)>1:raise RuntimeError('有多个 Wind，请先选中要跟随的那一个。')
    wind=fields[0] if fields else None
settings=[('Heading','SL_WindDeg',math.degrees(math.atan2(-.670625,.741797)),-360.,360.,'水平吹向角，+X 为零，+Y 为 90 度'),('Speed','SL_WindMS',31.,0.,70.,'风速 m/s，0 关闭'),('Gust','SL_Gust',1.,0.,2.,'项目阵风倍率')]
for k,name,fallback,a,b,hint in settings:
    if not wind and name not in scene:
        scene[name]=fallback;scene.id_properties_ui(name).update(default=fallback,min=a,max=b,description=hint)
    for hub in hubs:
        path='["'+k+'"]';hub.driver_remove(path);driver=hub.driver_add(path).driver;driver.type='SCRIPTED'
        if not wind:
            var=driver.variables.new();var.name='p';var.type='CONTEXT_PROP';target=var.targets[0];target.context_property='ACTIVE_SCENE';target.data_path='["'+name+'"]';target.use_fallback_value=True;target.fallback_value=fallback
            driver.expression='p'
        elif k=='Gust':driver.expression='0.0'
        else:
            for ax in ('XYZ' if k=='Heading' else 'XY'):
                var=driver.variables.new();var.name=ax.lower();var.type='TRANSFORMS';t=var.targets[0];t.id=wind;t.transform_type='ROT_'+ax;t.rotation_mode='XYZ';t.transform_space='WORLD_SPACE'
            var=driver.variables.new();var.name='s';var.type='SINGLE_PROP';var.targets[0].id=wind;var.targets[0].data_path='field.strength'
            # Blender Wind points along object-local +Z. Project it onto the ground plane.
            if k=='Heading':driver.expression='57.295779513*atan2(s*(sin(z)*sin(y)*cos(x)-cos(z)*sin(x)),s*(cos(z)*sin(y)*cos(x)+sin(z)*sin(x)))'
            else:driver.expression='sqrt(max(0,s*s*(1-cos(x)*cos(x)*cos(y)*cos(y))))'
        hub.update_tag()
scene.update_tag();bpy.context.view_layer.update()
print('S03 绑定完成',len(hubs),wind.name if wind else '场景自定义属性')
