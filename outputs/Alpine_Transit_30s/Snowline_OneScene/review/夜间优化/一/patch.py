"""独立二镜。导入无副作用。只在同源场景的临时副本上绑定新机位。"""
import math

FPS=30
COUNT=120
START=181
END=240
SHIFT=COUNT-(END-START+1)
RADIUS=238.0
LENS=17.8
AIM=298.0
EYE=104.215
HALF=0.96
WIDTH=36.0
NEAR=0.08
FAR=68000.0
SIZE=(1280,720)
ANCHORS=('Axial fluted core', 'dark · box × 38.003')
CAMERAS=('S01 | 拍摄机位', 'S02 | 拍摄机位', 'S02B | 舱内参考 · 停渲')
TAG="_s2_arc_preview_v1"
CAM_TAG="_s2_own_camera_v1"
PITCH=math.atan2(AIM-EYE,RADIUS)

def phase(local):
    v=float(local)
    if not math.isfinite(v) or not 1.0<=v<=COUNT:
        raise ValueError("局部帧超出第二镜范围")
    return (v-1.0)/(COUNT-1)

def source_at(local):
    return START+(END-START)*phase(local)

def edit_at(local):
    phase(local)
    return START+float(local)-1

def source_for_edit(frame):
    if int(frame)!=frame or not 1<=frame<=2082+SHIFT: raise ValueError("剪辑范围无效")
    if frame<START: return frame
    if frame<START+COUNT: return source_at(frame-START+1)
    return frame-SHIFT

def sample(local):
    t=phase(local)
    ease=t**3*(10+t*(-15+6*t))
    degrees=HALF*(2*ease-1)
    a=math.radians(degrees)
    angle_speed=2*HALF*30*t*t*(1-t)**2*FPS/(COUNT-1)
    pos=(RADIUS*math.sin(a),-RADIUS*math.cos(a),EYE)
    # 绕世界竖轴后绕相机横轴。相机视线为局部负纵深，局部上轴始终位于竖直面。
    h=(math.pi/2+PITCH)*.5
    c,s=math.cos(a/2),math.sin(a/2)
    q=(c*math.cos(h),c*math.sin(h),s*math.sin(h),s*math.cos(h))
    return dict(local=local,source=source_at(local),edit=edit_at(local),
                angle=degrees,omega=angle_speed,speed=RADIUS*math.radians(angle_speed),
                location=pos,quaternion=q,aim=(0.,0.,AIM),lens=LENS)

def _require(ok):
    if not ok: raise ValueError("场景、标记或相机依据不完整，已停止应用")

def _markers(scene):
    out={}
    for m in scene.timeline_markers:
        if m.camera is None: continue
        _require(m.frame not in out)
        out[m.frame]=m
    _require(all(f in out for f in (1,START,END+1)))
    _require(not any(START<f<=END or 1<f<START for f in out))
    return out

def _check_source(s):
    _require(s is not None and not s.get(TAG))
    _require(s.frame_start==1 and s.frame_end==2082 and abs(s.render.fps/s.render.fps_base-FPS)<1e-7)
    _require(all(s.objects.get(k) is not None and s.objects.get(k).type=='MESH' for k in ANCHORS))
    marks=_markers(s)
    _require(tuple(marks[k].camera.name for k in (1,START,END+1))==CAMERAS)
    d=marks[START].camera.data
    _require(d.type=='PERSP' and abs(d.sensor_width-WIDTH)<1e-4 and abs(d.lens-48)<1e-3)
    _require(abs(d.shift_x)+abs(d.shift_y)<1e-5)
    return marks

def _existing(scene,bpy):
    if scene.get(TAG):
        _require(scene.get(TAG) in bpy.data.scenes)
        return scene
    copies=[s for s in bpy.data.scenes if s.get(TAG)==scene.name]
    _require(len(copies)<2)
    return copies[0] if copies else None

def _owned(copy):
    cam=_markers(copy)[START].camera
    _require(bool(cam.get(CAM_TAG)) and bool(cam.data.get(CAM_TAG)))
    return cam

def _discard(bpy,copy,cam,data,act):
    if copy is not None:bpy.data.scenes.remove(copy)
    if cam is not None and cam.users==0:bpy.data.objects.remove(cam)
    if data is not None and data.users==0:bpy.data.cameras.remove(data)
    if act is not None and act.users==0 and act.get(CAM_TAG):bpy.data.actions.remove(act)

def _linear(action):
    bags=[b for l in action.layers for s in l.strips for b in getattr(s,"channelbags",())]
    curves=[c for b in bags for c in b.fcurves] if bags else list(getattr(action,"fcurves",()))
    _require(len(curves)==7)
    for c in curves:
        _require(len(c.keyframe_points)==COUNT)
        for p in c.keyframe_points:p.interpolation='LINEAR'
        c.update()

def apply(scene):
    """返回临时场景，重复应用返回同一个副本。原场景和磁盘工程均不改写。"""
    import bpy
    _require(scene is not None)
    copy=_existing(scene,bpy)
    if copy is not None:
        verify(copy)
        return copy
    original=_check_source(scene)
    copy=cam=data=act=None
    try:
        tmp=scene.copy()
        _require(tmp is not None and tmp.as_pointer()!=scene.as_pointer())
        copy=tmp
        _require(copy.collection.as_pointer()!=scene.collection.as_pointer())
        _require(copy.render.as_pointer()!=scene.render.as_pointer())
        marks=_markers(copy)
        _require(marks[START].as_pointer()!=original[START].as_pointer())
        copy.name="仰拍慢环绕·试装"
        copy[TAG]=scene.name
        copy.render.resolution_x,copy.render.resolution_y=SIZE
        copy.render.resolution_percentage=100
        copy.render.pixel_aspect_x=copy.render.pixel_aspect_y=1
        copy.render.use_border=False
        if hasattr(copy.render,'use_sequencer'):copy.render.use_sequencer=False
        data=bpy.data.cameras.new("仰拍慢环绕·定焦")
        data[CAM_TAG]=True
        data.type='PERSP'
        data.sensor_fit='HORIZONTAL'
        data.sensor_width=WIDTH
        data.clip_start=NEAR
        data.clip_end=FAR
        data.lens=LENS
        data.shift_x=data.shift_y=0
        data.dof.use_dof=False
        cam=bpy.data.objects.new("仰拍慢环绕·机位",data)
        cam[CAM_TAG]=True
        copy.collection.objects.link(cam)
        cam.rotation_mode='QUATERNION'
        for f in range(1,COUNT+1):
            item=sample(f)
            cam.location=item['location']
            cam.rotation_quaternion=item['quaternion']
            for prop in ('location','rotation_quaternion'):
                _require(cam.keyframe_insert(data_path=prop,frame=item['source']))
                if act is None:
                    act=cam.animation_data.action
                    act[CAM_TAG]=True
        _linear(act)
        marks[START].camera=cam
        seek(copy,1)
        verify(copy)
        return copy
    except Exception:
        _discard(bpy,copy,cam,data,act)
        raise

def seek(copy,local):
    """仅在返回的副本上按映射采样。局部帧从一计数，可用分数帧。"""
    frame=source_at(local)
    _require(copy.get(TAG))
    cam=_owned(copy)
    base=math.floor(frame)
    copy.frame_set(base,subframe=frame-base)
    if copy.camera!=cam:copy.camera=cam
    return cam

def verify(scene):
    """只检查绑定、参数与轨道，无渲染、无文件写入。"""
    import bpy
    copy=_existing(scene,bpy)
    _require(copy is not None)
    src=bpy.data.scenes.get(copy[TAG])
    ref=_check_source(src)
    marks=_markers(copy)
    _require(set(ref)==set(marks))
    _require(all(marks[f].camera==m.camera for f,m in ref.items() if f!=START))
    cam=_owned(copy)
    _require(cam!=ref[START].camera and cam.data!=ref[START].camera.data)
    _require(cam.parent is None and not cam.constraints)
    _require(cam.animation_data and cam.animation_data.action and cam.animation_data.action.get(CAM_TAG))
    _require(cam.data.animation_data is None and abs(cam.data.lens-LENS)<1e-4)
    _require(abs(cam.data.sensor_width-WIDTH)<1e-4 and cam.data.sensor_fit=='HORIZONTAL')
    _require(abs(cam.data.clip_start-NEAR)<1e-6 and abs(cam.data.clip_end-FAR)<.01)
    _require(cam.data.shift_x==0 and cam.data.shift_y==0 and not cam.data.dof.use_dof)
    _require((copy.frame_start,copy.frame_end)==(1,2082))
    _require((copy.render.resolution_x,copy.render.resolution_y)==SIZE)
    return True

def check_samples(scene):
    """供后续实机验收。只在副本求值，前后恢复副本时间。"""
    import bpy
    verify(scene)
    copy=_existing(scene,bpy)
    before=(copy.frame_current,copy.frame_subframe,copy.camera)
    error=0.
    try:
        for f in (1,2,30,60,61,90,119,120):
            cam=seek(copy,f)
            v=sample(f)
            diff=math.dist(tuple(cam.location),v['location'])
            dp=abs(sum(a*b for a,b in zip(cam.rotation_quaternion,v['quaternion'])))
            _require(diff<0.001 and abs(dp-1)<0.00001)
            error=max(diff,error)
    finally:
        copy.frame_set(before[0],subframe=before[1])
        copy.camera=before[2]
    return error

def revert(scene):
    """只删除本项临时副本与其专有的无引用对象。"""
    import bpy
    copy=_existing(scene,bpy)
    if copy is None:return False
    cam=_owned(copy)
    _require(not any(w.scene==copy for w in bpy.context.window_manager.windows))
    _discard(bpy,copy,cam,cam.data,cam.animation_data.action)
    return True
