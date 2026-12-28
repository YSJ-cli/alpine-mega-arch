"""新增只读世界空间日照检查。只在已加载并组合完成的活动场景调用。"""
from math import acos,degrees,isfinite
from collections import Counter
def assert_field(x):
    if not x:raise ValueError('真实日照校验异常')
def inspect_sun(scene,report,cols=9,rows=5):
    import bpy
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    assert_field(scene==bpy.context.scene and scene.camera is not None and scene.camera.data.type=='PERSP')
    assert_field(report['实体日光数']==1 and report['大气日盘'] is False)
    dg=bpy.context.evaluated_depsgraph_get()
    dg.update()
    camera=scene.camera.evaluated_get(dg)
    view=camera.matrix_world.normalized()
    source=view.translation.copy()
    corners=camera.data.view_frame(scene=scene)
    active=[];other=0;materials={};mesh_count=0
    for inst in dg.object_instances:
        ob=inst.object
        if ob.hide_render or (inst.is_instance and inst.parent and inst.parent.hide_render):continue
        if ob.type=='LIGHT' and ob.data.energy>0:
            if ob.data.type=='SUN':
                active.append(((inst.matrix_world.to_3x3()@Vector((0.,0.,1.))).normalized(),bool(ob.data.use_shadow),float(ob.data.energy)))
            else:other+=1
        if ob.type=='MESH':
            mesh_count+=1
            for ms in ob.material_slots:
                if ms.material:materials[ms.material.as_pointer()]=ms.material
    assert_field(len(active)==1)
    direction,casts,strength=active[0]
    ref=Vector(report['日光方向']).normalized()
    angle=degrees(acos(max(-1.,min(1.,direction.dot(ref)))))
    assert_field(casts and angle<.05 and isfinite(strength))
    sun_uv=world_to_camera_view(scene,camera,source+direction*1000)
    normal,bump,texture_bad,normal_unknown=set(),set(),set(),set()
    visited=set()
    def visit(tree):
        if tree is None or tree.as_pointer() in visited:return
        visited.add(tree.as_pointer())
        for node in tree.nodes:
            if node.mute:continue
            if node.type=='GROUP':visit(node.node_tree)
            if node.type=='BUMP':bump.add(node.as_pointer())
            if node.type!='NORMAL_MAP':continue
            normal.add(node.as_pointer())
            pin=node.inputs.get('Color')
            if not pin or not pin.is_linked:continue
            src=pin.links[0].from_node
            if src.type!='TEX_IMAGE':normal_unknown.add(node.as_pointer());continue
            if not src.image or src.image.colorspace_settings.name not in ('Non-Color','Raw'):
                texture_bad.add(node.as_pointer())
    for m in materials.values():visit(m.node_tree)
    # 射线只给出几何遮挡证据。透明材质、体积、阴影光路和微表面必须另查实际成图。
    counts=Counter();measurements=[]
    for j in range(rows):
        for i in range(cols):
            a=(i+.5)/cols;b=(j+.5)/rows
            point=corners[2].lerp(corners[1],a).lerp(corners[3].lerp(corners[0],a),b)
            ray=(view.to_3x3()@point).normalized()
            hit,p,n,face,obj,_=scene.ray_cast(dg,source+ray*camera.data.clip_start,ray,distance=camera.data.clip_end)
            if not hit:counts['未命中']+=1;continue
            if not obj or obj.hide_render or n.length<.5:counts['需复核']+=1;continue
            cosine=float(direction.dot(n.normalized()))
            if cosine<=0:counts['背向']+=1;continue
            eps=max(.0002,max(abs(v) for v in p)*3e-7)
            h,q,_,_,occluder,_=scene.ray_cast(dg,p+n.normalized()*eps,direction,distance=max(20000.,camera.data.clip_end))
            if h and (not occluder or occluder.hide_render or not getattr(occluder,'visible_shadow',True)):
                counts['需复核']+=1;continue
            counts['有几何阻挡' if h else '朝向且无遮挡']+=1
            measurements.append([i,j,round(cosine,4),round((q-p).length,4) if h else None])
    assert_field(sum(counts.values())==cols*rows and mesh_count>0)
    return dict(有效太阳=len(active),其他光源待查=other,太阳方向角差度=round(angle,6),
        日盘投影=[round(v,5) for v in sun_uv[:2]],位于镜前=bool(sun_uv.z>0),
        可见候选网格=mesh_count,材质数=len(materials),法线节点=len(normal),微凹凸节点=len(bump),
        法线色彩待查=len(texture_bad),间接接线待查=len(normal_unknown),表面计数=dict(counts),
        采样=measurements,视觉通过=False)
