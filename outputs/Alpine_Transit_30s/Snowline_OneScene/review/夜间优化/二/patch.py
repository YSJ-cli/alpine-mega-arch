"""第六镜车侧局部修正。仅在独立验收场景内按帧调用，不保存工程。"""
from contextlib import contextmanager
from math import isclose

FIRST, LAST = 1180, 1318
# 各部件的网格顶点数及局部包围盒。车顶和后门单独建模，均不在此列。
PANELS = (
    (8,   (-5.6295, -1.2030, 1.4440), (2.3195, 1.2030, 3.9540)),
    (880, (-5.4995, -1.2425, 1.5570), (2.1365, 1.2425, 3.8535)),
    (16,  (-2.7975, -1.2505, 2.2900), (2.1155, 1.2505, 3.4240)),
    (64,  (-5.5525, -1.2680, 1.6930), (2.2785, 1.2680, 3.2621)),
)
def require(value, message):
    if not value:
        raise RuntimeError(message)

def close(a,b,tol=0.002):
    return len(a)==len(b) and all(isclose(x,y,abs_tol=tol) for x,y in zip(a,b))

def panel_index(points):
    n=len(points)
    if n not in {x[0] for x in PANELS}:
        return None
    low=tuple(map(min,zip(*points)))
    high=tuple(map(max,zip(*points)))
    return next((i for i,(count,lo,hi) in enumerate(PANELS)
                 if count==n and close(low,lo) and close(high,hi)),None)

def is_fill(location,rotation,dimensions):
    return (close(location,(1.78,-5.14,1.674))
            and close(rotation,(1.459,0.0,0.1544))
            and close(dimensions,(9.2,1.52)))

def select(scene):
    require(FIRST <= scene.frame_current <= LAST, '非本镜帧，未修改')
    camera=scene.camera
    require(camera and camera.type=='CAMERA' and abs(camera.data.lens-16.9)<0.03,
            '机位不符合第六镜')
    lamps=[o for o in scene.objects if o.type=='LIGHT' and o.parent is not None
           and o.data.type=='AREA' and o.data.shape=='RECTANGLE'
           and is_fill(o.location,o.rotation_euler,(o.data.size,o.data.size_y))]
    require(len(lamps)==1,'随车面光不唯一')
    light=lamps[0]
    require(not light.hide_render and light.library is None and light.parent.parent is None,
            '随车面光不可用')
    require(close(tuple(light.parent.location)[1:],(-17.453,102.565),0.01),
            '车体基准不符')
    require(light.light_linking.receiver_collection is None,'保留已有关联，未修改')
    found={}
    for obj in scene.objects:
        if obj.type!='MESH' or obj.parent!=light.parent:
            continue
        if len(obj.data.vertices) not in {x[0] for x in PANELS}:
            continue
        i=panel_index([tuple(v.co) for v in obj.data.vertices])
        if i is None:
            continue
        require(i not in found and close(obj.location,(0,0,0))
                and close(obj.rotation_euler,(0,0,0)) and close(obj.scale,(1,1,1)),
                '车侧几何重复或变换不符')
        require(not obj.hide_render and obj.active_material is not None,
                '车侧材质或可见性异常')
        found[i]=obj
    require(len(found)==len(PANELS),'车侧部件不完整')
    return light, tuple(found[i] for i in range(len(PANELS)))

def exclude_members(collection,targets):
    for obj in targets:
        collection.objects.link(obj)
    members=list(collection.collection_objects)
    require(len(members)==len(targets) and len(collection.objects)==len(targets),
            '隔离集合成员数不一致')
    for entry in members:
        entry.light_linking.link_state='EXCLUDE'
    require(all(entry.light_linking.link_state=='EXCLUDE' for entry in members),
            '排除状态未生效')

@contextmanager
def isolated(scene, *, _collections=None):
    """由外部在设定机位和帧后进入，退出时还原。每次作用于一个静帧。"""
    light,targets=select(scene)
    if _collections is None:
        import bpy
        _collections=bpy.data.collections
    group=_collections.new('车侧局部排除')
    linking=light.light_linking
    try:
        # 集合脱离场景层级。只由指定灯引用，排除名单外的接收关系不变。
        exclude_members(group,targets)
        require(linking.receiver_collection is None,'关联已被外部改变')
        linking.receiver_collection=group
        require(linking.receiver_collection==group,'受光排除未绑定')
        yield len(targets)
    finally:
        if linking.receiver_collection==group:
            linking.receiver_collection=None
        _collections.remove(group)

def run_frame(scene, operation):
    """外部传入当前帧的同步操作。异步排队不可用于此接口。"""
    with isolated(scene):
        return operation()

# 总控入口使用同一作用域。跨出镜头即撤回，禁止将临时关联写入工程。
_active=None

def _environment():
    import bpy
    return bpy.data.collections,bpy.app.handlers.frame_change_pre

def _leave(scene,*unused):
    state=_active
    if state is not None and scene==state[0] and not FIRST<=scene.frame_current<=LAST:
        restore(scene)

def verify(scene):
    """当前场景的激活状态或镜外无改动状态。"""
    if not FIRST<=scene.frame_current<=LAST:
        return _active is None
    if _active is None or scene!=_active[0]:
        return False
    _,_,light,targets,group,handlers,camera=_active
    if (scene.camera!=camera or light.light_linking.receiver_collection!=group
            or _leave not in handlers or len(group.objects)!=len(targets)):
        return False
    return (all(any(o==target for o in group.objects) for target in targets)
            and len(group.collection_objects)==len(targets)
            and all(row.light_linking.link_state=='EXCLUDE' for row in group.collection_objects))

def restore(scene):
    """只撤回本次应用持有的临时关联。"""
    global _active
    if _active is None:
        return False
    owner,ctx,_,_,_,handlers,_=_active
    require(owner==scene,'场景归属不符')
    if _leave in handlers:
        handlers.remove(_leave)
    try:
        ctx.__exit__(None,None,None)
    finally:
        _active=None
    return True

def apply(scene):
    """设好第六镜机位和时间后调用。只在内存中生效，同一镜头可重复调用。"""
    global _active
    if not FIRST<=scene.frame_current<=LAST:
        if _active is not None and scene==_active[0]:
            restore(scene)
        return False
    if _active is not None:
        require(verify(scene),'已有状态不一致，拒绝叠加')
        return True
    collections,handlers=_environment()
    light,targets=select(scene)
    ctx=isolated(scene,_collections=collections)
    ctx.__enter__()
    try:
        group=light.light_linking.receiver_collection
        _active=(scene,ctx,light,targets,group,handlers,scene.camera)
        handlers.append(_leave)
        require(verify(scene),'局部排除复核失败')
        return True
    except BaseException:
        if _active is None:
            ctx.__exit__(None,None,None)
        else:
            restore(scene)
        raise
