"""仅用于过境第三镜的世界天空补丁。导入无副作用，无需外部包。"""
from math import cos, radians, sin, sqrt, isfinite

FIRST, LAST = 601, 690
SUN = (cos(radians(10))*cos(radians(15)), cos(radians(10))*sin(radians(15)), sin(radians(10)))
INNER, OUTER = 7., 20.
HORIZON = sin(radians(4.))
KEEP = .12
BACKUP = "_passage_sky_original_v1"
FLAG = "_passage_sky_revision"
SCOPE = "1.0 if 600.5 <= frame < 690.5 else 0.0"


class Incompatible(ValueError):
    pass


def require(ok):
    if not ok:
        raise Incompatible("镜头或天空结构未通过检查")


def only(values):
    items = list(values)
    require(len(items) == 1)
    return items[0]


def near(a, b, eps=2e-5):
    return len(a) == len(b) and all(abs(x-y) < eps for x,y in zip(a,b))


def matches(scene):
    # 镜头绑定依据是实际剪切点、对象引用和投影，不猜物体名称。
    f = scene.frame_current
    if not FIRST <= f <= LAST or not scene.camera:
        return False
    marks = sorted(((m.frame,m.camera) for m in scene.timeline_markers if m.camera
                    and FIRST <= m.frame <= LAST+1),key=lambda item:item[0])
    if [i for i,_ in marks] != [FIRST,LAST+1]:
        return False
    cam = scene.camera
    if cam != marks[0][1] or cam == marks[1][1] or cam.type != 'CAMERA':
        return False
    cd = cam.data
    r = scene.render
    if (cd.type != 'PERSP' or cd.sensor_fit != 'HORIZONTAL'
        or not near((cd.lens,cd.sensor_width,cd.shift_x,cd.shift_y),(20.,36.,0.,0.))
        or not near((r.resolution_x*r.pixel_aspect_x/(r.resolution_y*r.pixel_aspect_y),),(16/9,),.001)):
        return False
    lamp = only(o for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN'
                and not o.hide_render)
    # 日光沿局部负高轴发射，从环境看向太阳取世界矩阵正高轴。
    v = tuple(float(lamp.matrix_world[i][2]) for i in range(3))
    length = sqrt(sum(t*t for t in v))
    return isfinite(length) and length > 1e-8 and near(tuple(t/length for t in v),SUN,.0002)


def source(socket):
    link = only(socket.links)
    require(not getattr(link, "is_muted", False) and getattr(link,"is_valid",True))
    require(not link.from_node.mute)
    return link.from_socket


def predecessor(node, index=0):
    return source(node.inputs[index]).node


def ancestry(node):
    found, stack = set(), [node]
    while stack:
        n = stack.pop()
        if n in found:
            continue
        found.add(n)
        for sock in n.inputs:
            for link in sock.links:
                stack.append(link.from_node)
    return found


def locate(tree):
    require(tree is not None and not tree.animation_data)
    out = only(n for n in tree.nodes if n.bl_idname=='ShaderNodeOutputWorld' and n.is_active_output)
    split = predecessor(out)
    require(split.bl_idname=='ShaderNodeMixShader')
    path = source(split.inputs[0])
    require(path.node.bl_idname=='ShaderNodeLightPath' and path == path.node.outputs[0])
    camera = predecessor(split,2)
    require(camera.bl_idname=='ShaderNodeBackground')
    cam = ancestry(predecessor(camera))
    lit = ancestry(predecessor(split,1))
    exclusive = cam - lit
    for s in tuple(out.inputs)[1:]:
        if s.is_linked:
            exclusive -= ancestry(predecessor(out, list(out.inputs).index(s)))
    def tint(blend, color):
        return only(n for n in exclusive if not n.mute and n.bl_idname=='ShaderNodeMixRGB'
                    and n.blend_type==blend and not n.inputs[2].is_linked
                    and near(tuple(n.inputs[2].default_value)[:3],color))
    old_halo = tint('ADD',(2.44,1.58,.829))
    old_bank = tint('MIX',(2.06,1.48,.851))
    old_rim = tint('ADD',(2.96,1.461,.624))
    streak = tint('MIX',(.483,.467,.561))
    require(not streak.inputs[1].is_linked and near(tuple(streak.inputs[1].default_value)[:3],(3.39,2.177,1.22)))
    old_streak = only(n for n in exclusive if n.bl_idname=='ShaderNodeMixRGB'
                      and n.blend_type=='MIX' and n.inputs[2].is_linked and predecessor(n,2)==streak)
    broad = tint('ADD',(1.25,.723,.342))
    core = tint('ADD',(7.1,3.46,1.14))
    require(predecessor(core,1)==broad)
    stages = (old_halo,old_bank,old_streak,old_rim,broad)
    require(len(set(stages))==5)
    for n in stages:
        require(not n.mute and n.inputs[0].is_linked and predecessor(n).bl_idname=='ShaderNodeMath')
    # 顺着主暖光权重追溯，复用真实世界坐标点积，拒绝窗口或相机坐标。
    n = predecessor(broad)
    for operation, k in [('POWER',5.4),('MULTIPLY',1/.258),('SUBTRACT',.742)]:
        require(n.bl_idname=='ShaderNodeMath' and n.operation==operation
                and not n.inputs[1].is_linked and abs(n.inputs[1].default_value-k)<2e-5)
        n = predecessor(n)
    require(n.bl_idname=='ShaderNodeVectorMath' and n.operation=='DOT_PRODUCT')
    require(not n.inputs[1].is_linked and near(tuple(n.inputs[1].default_value)[:3],SUN))
    require(source(predecessor(predecessor(predecessor(broad))).inputs[0])==n.outputs[1])
    xyz = source(n.inputs[0])
    require(xyz.node.bl_idname=='ShaderNodeTexCoord' and xyz==xyz.node.outputs[0])
    # 旧暖光只允许来自已核实的三个偏轴波瓣。复用同一世界坐标，绝不动其云量因子。
    for tint_node,steps,axis in ((old_halo,4,(.976,.174,.113)),
                                 (old_bank,3,(.982,.064,.197)),
                                 (old_streak,3,(.98448,.04887,.16857))):
        q = predecessor(tint_node)
        for _ in range(steps):
            require(q.bl_idname=='ShaderNodeMath')
            q = predecessor(q)
        require(q.bl_idname=='ShaderNodeVectorMath' and q.operation=='DOT_PRODUCT')
        require(source(q.inputs[0])==xyz and not q.inputs[1].is_linked
                and near(tuple(q.inputs[1].default_value)[:3],axis))
    require(source(predecessor(old_rim).inputs[1])==source(old_streak.inputs[0]))
    return xyz,n.outputs[1],tuple(q.inputs[0] for q in stages)


def wire(tree):
    xyz,dot,targets = locate(tree)
    base = min(n.location[1] for n in tree.nodes)-600
    def make(kind,label,col,row):
        n = tree.nodes.new('ShaderNode'+kind)
        n.label = label
        n.location = (col*245,base-row*330)
        return n
    def plug(value,socket):
        if isinstance(value,(float,int)):
            socket.default_value = value
        else:
            tree.links.new(value,socket)
    def calc(op,a,b,label,col,row):
        n = make('Math',label,col,row)
        n.operation = op
        plug(a,n.inputs[0])
        plug(b,n.inputs[1])
        return n.outputs[0]
    def fade(v,lo,hi,start,end,label,row):
        n = make('MapRange',label,1,row)
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHERSTEP'
        n.clamp = True
        for i,value in enumerate((v,lo,hi,start,end)):
            plug(value,n.inputs[i])
        return n.outputs[0]
    sep = make('SeparateXYZ','天空世界高度',0,1)
    plug(xyz,sep.inputs[0])
    away = fade(dot,cos(radians(OUTER)),cos(radians(INNER)),1.,0.,'离日角平滑过渡',0)
    above = fade(sep.outputs[2],0.,HORIZON,0.,1.,'保留地平线与下半球',1)
    cut = make('Value','只在过境镜头启用',1,2).outputs[0]
    cut.default_value = 0.
    driver = cut.driver_add('default_value').driver
    driver.type = 'SCRIPTED'
    driver.expression = SCOPE
    offaxis = calc('MULTIPLY',away,above,'只修正离日天空',2,0)
    weight = calc('MULTIPLY',offaxis,cut,'镜头内修正权重',3,0)
    old = calc('SUBTRACT',1.,weight,'保留近太阳暖色',4,0)
    residual = calc('MULTIPLY',weight,1.-KEEP,'保留宽角散射余量',4,1)
    main = calc('SUBTRACT',1.,residual,'宽角暖光权重',5,1)
    # 只在混色输入前分叉。原始因子还驱动云的密度和遮挡，绝不覆写上游。
    for i,socket in enumerate(targets):
        incoming = source(socket)
        mod = calc('MULTIPLY',incoming,main if i==4 else old,'天空色权重',6,i)
        tree.links.remove(only(socket.links))
        tree.links.new(mod,socket)
        require(only(socket.links).from_socket==mod)
    return targets


def dispose(w):
    if w is None or w.users != 0:
        return
    import bpy
    bpy.data.worlds.remove(w,do_unlink=False)


def apply(scene):
    """相机已经切到过境镜头后调用。仅成功挂接时返回真，重复调用不叠加。"""
    try:
        if not matches(scene):
            return False
        original = scene.world
        if original is None or original.library or BACKUP in original or FLAG in original:
            return False
        locate(original.node_tree)
    except (AttributeError,TypeError,IndexError,KeyError,ValueError,ReferenceError,ZeroDivisionError):
        return False
    private = None
    try:
        private = original.copy()
        require(private != original and private.node_tree != original.node_tree)
        private.use_fake_user = False
        wire(private.node_tree)
        # 保存指向原世界的数据块引用，保证保存副本后仍可回退。
        private[BACKUP] = original
        private[FLAG] = 1
        scene.world = private
        return True
    except Exception:
        if private is not None and private != original:
            if scene.world == private:
                scene.world = original
            dispose(private)
        raise


def rollback(scene):
    """只还原本项创建的私有世界。已被别处复用的副本由使用者保留。"""
    private = scene.world
    if not private or private.get(FLAG)!=1 or BACKUP not in private:
        return False
    original = private[BACKUP]
    if original is None or original==private:
        return False
    scene.world = original
    dispose(private)
    return True
