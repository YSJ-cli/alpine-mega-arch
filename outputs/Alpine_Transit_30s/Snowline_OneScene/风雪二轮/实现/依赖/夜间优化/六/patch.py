"""专项六。只对传入的独立候选场景生效，不保存、不切帧、不访问生产队列。"""
import math

# 世界坐标从受光点指向太阳。来自货车第九镜锚帧的实体日光及两路天空点积。
AZ = math.radians(15.0)
EL = math.radians(10.0)
SUN = (math.cos(EL)*math.cos(AZ), math.cos(EL)*math.sin(AZ), math.sin(EL))
SOURCE = ((.784,-.468,.407),(.976,.174,.113),(.982,.064,.197),
          (.984478,.048875,.168568))
# 仅命中特定无父级、无动画、无照明器具依据的外景补灯。坐标、尺寸和颜色共同限定。
FILL = (
    ((217,-332,348),85,(.6,.7,.85)),
    ((-371,205,330),62,(.443,.776,1.0)),
    ((-405,184,690),394,(.62,.72,.86)),
    ((-130,-352,109),13,(.55,.803,1.0)),
    ((-320,-520,330),260,(1.,.42,.18)),
)
def unit(v):
    size=math.sqrt(sum(x*x for x in v))
    if size<1e-12:raise ValueError("零方向")
    return tuple(x/size for x in v)
def near(v,w,tol=2e-5):
    return len(v)==len(w) and math.dist(v,w)<tol
def to_sun(light):
    return unit(tuple(float(light.matrix_world[i][2]) for i in range(3)))
def solar_sky():
    # 天空纹理采用其自身经度约定。角度以本机着色器实现核对。
    return AZ-math.pi/2
def sky_direction(sky):
    e=sky.sun_elevation
    a=sky.sun_rotation+math.pi/2
    return (math.cos(e)*math.cos(a),math.cos(e)*math.sin(a),math.sin(e))
def fake_index(o):
    if o.type!='LIGHT' or o.data.type!='AREA' or o.parent is not None:return None
    if o.constraints or o.animation_data or o.data.animation_data:return None
    for i,(loc,size,color) in enumerate(FILL):
        if near(tuple(o.matrix_world.translation),loc,.03) and abs(o.data.size-size)<.03 and near(tuple(o.data.color),color,.004):
            return i
    return None
def reachable(socket):
    stack=[l.from_node for l in socket.links]
    seen=set()
    while stack:
        n=stack.pop()
        if n in seen:continue
        seen.add(n)
        for inp in n.inputs:
            stack.extend(l.from_node for l in inp.links)
    return seen
def directions(nodes):
    found=[]
    for n in nodes:
        if n.bl_idname!='ShaderNodeVectorMath' or n.operation!='DOT_PRODUCT':continue
        a,b=n.inputs[:2]
        if b.is_linked or len(a.links)!=1:continue
        src=a.links[0]
        if src.from_node.bl_idname!='ShaderNodeTexCoord' or src.from_socket.identifier!='Generated':continue
        v=tuple(b.default_value)[:3]
        if near(v,SUN) or any(near(v,p) for p in SOURCE):found.append(b)
    return found
def binding(scene,strict):
    world=scene.world
    if not world or not world.node_tree:raise ValueError("缺少生产世界节点")
    tree=world.node_tree
    outputs=[n for n in tree.nodes if n.bl_idname=='ShaderNodeOutputWorld' and n.is_active_output]
    if len(outputs)!=1:raise ValueError("世界出口不可唯一确定")
    path=outputs[0].inputs[0]
    nodes=reachable(path)
    skies=[n for n in nodes if n.bl_idname=='ShaderNodeTexSky']
    if len(skies)!=1:raise ValueError("天空模型数量不符")
    sockets=directions(nodes)
    suns=[o for o in scene.objects if o.type=='LIGHT' and o.data.type=='SUN' and not o.hide_render and o.data.energy>0]
    if len(suns)!=1:raise ValueError("活动日光数异常，未自动选取或删除未知光源")
    sun=suns[0]
    if sun.parent or sun.constraints or sun.animation_data or sun.data.animation_data:
        raise ValueError("日光存在时变依赖")
    if not near(to_sun(sun),SUN):raise ValueError("世界方向已变，请重新量取货车锚帧")
    if not sun.data.use_shadow:raise ValueError("实体日光未启用阴影")
    areas=[o for o in scene.objects if fake_index(o) is not None]
    if strict:
        if len(sockets)!=6:raise ValueError("原有日照遮罩结构不完整")
        if sum(near(tuple(x.default_value)[:3],SUN) for x in sockets)<2:raise ValueError("双路主亮斑不吻合")
        if len({fake_index(o) for o in areas})!=len(areas):raise ValueError("补光对象重名或重复")
        if tree.animation_data:raise ValueError("接入顺序有误，请先接入全局太阳，再接过境")
        if not any(n.bl_idname=='ShaderNodeMixShader' and len(directions(reachable(n.inputs[1])))>=1 and len(directions(reachable(n.inputs[2])))>=1 for n in nodes):
            raise ValueError("未找到原有相机和环境分支")
    return sun,skies[0],sockets,areas

def verify(scene):
    """只读。适合在过境分支接入后复核。未调用任何渲染或存盘接口。"""
    sun,sky,sockets,areas=binding(scene,False)
    if len(sockets)<6 or any(not near(tuple(s.default_value)[:3],SUN) for s in sockets):
        raise ValueError("天空方向仍有偏差")
    if sky.sun_disc or not near(sky_direction(sky),SUN):
        raise ValueError("大气太阳不一致或重复生成了日盘")
    if any(not x.hide_render and x.data.energy>0 for x in areas):
        raise ValueError("独立补光仍生效")
    if not getattr(sun,'visible_shadow',True) or getattr(sun.data,'specular_factor',1.)<=0:
        raise ValueError("直射阴影或镜面响应异常")
    return {"实体日光数":1,"统一方向数":len(sockets),"已屏蔽模拟光":len(areas),
            "日光方向":tuple(round(x,8) for x in to_sun(sun)),
            "太阳角直径":round(math.degrees(sun.data.angle),6),
            "大气日盘":False,"画面验收":False}

def apply(scene):
    """先在完整着色的候选场景接入，再由过境专项在原拓扑上接线。可重复执行。"""
    sun,sky,sockets,areas=binding(scene,True)
    # 主灯本身就是测量基准，不重建、不加驱动，不重算每帧的太阳。
    # 方向值原地改写，不碰原暖色支路的混合关系、颜色、云层、曝光和合成。
    changes=[]
    def assign(o,k,v):
        a=getattr(o,k)
        if isinstance(v,tuple):a=tuple(a)
        if a==v:return
        changes.append((o,k,a))
        setattr(o,k,v)
    try:
        for s in sockets:
            if not near(tuple(s.default_value)[:3],SUN):assign(s,'default_value',SUN)
        assign(sky,'sun_disc',False)
        assign(sky,'sun_elevation',EL)
        assign(sky,'sun_rotation',solar_sky())
        for light in areas:assign(light,'hide_render',True)
        result=verify(scene)
        result['改动项数']=len(changes)
        return result
    except Exception:
        for obj,k,old in reversed(changes):setattr(obj,k,old)
        raise


def inspect_evaluated(scene,depsgraph):
    """可选的求值场景证据。只读当前帧，不换帧，不出图，不修改灯光和任何物体。
    由集成端在其已有的相机采样时调用。几何相交仍需与透明度、体积和光线可见性分开验收。
    """
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    camera=scene.camera.evaluated_get(depsgraph)
    eye=camera.matrix_world.translation.copy()
    s=Vector(SUN)
    def project(d):
        p=world_to_camera_view(scene,camera,eye+d*100.)
        return (p.x,1.-p.y) if p.z>0 else None
    def trace(o,d):
        return scene.ray_cast(depsgraph,o,d.normalized(),distance=100000.)
    frame=camera.data.view_frame(scene=scene)
    rays=[]
    for row in (.18,.4,.62,.84):
        for col in (.1,.3,.5,.7,.9):
            a=frame[1].lerp(frame[2],col)
            b=frame[0].lerp(frame[3],col)
            d=(camera.matrix_world.to_quaternion()@a.lerp(b,row)).normalized()
            hit,x,n,_,_,_=trace(eye,d)
            if not hit:continue
            if n.dot(d)>0:n=-n
            n.normalize()
            # 看向镜面的视线绕法线反射，应指向太阳。反射太阳视方向为入射到镜面的反向观察线。
            off=math.degrees(math.acos(max(-1.,min(1.,d.reflect(n).dot(s)))))
            facing=n.dot(s)
            blocked=trace(x+n*.002,s)[0] if facing>0 else None
            rays.append({'表面投影':project(x-eye),'世界位置':tuple(x),'世界法向':tuple(n),
                         '入射余弦':facing,'朝太阳交面':blocked,'镜向误差度':off})
    return {'帧':scene.frame_current,'日照投影':project(s),'水平镜像':project(Vector((s.x,s.y,-s.z))),
            '太阳方向交面':bool(trace(eye,s)[0]),'采样':rays}
