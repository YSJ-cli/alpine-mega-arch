"""第五项候选。只生成瞬时世界雪场，不写场景文件或生产队列。"""
import ast
import hashlib
import inspect
import json
import math
from pathlib import Path
import textwrap
import numpy as np

_HOME = Path(__file__).resolve().parent
_CFG = json.loads((_HOME / '标定数据.json').read_text(encoding='utf-8'))
RANGES = tuple(map(tuple, _CFG['bounds']))
AXIS = np.asarray(_CFG['direction'], dtype=float)
AXIS /= np.linalg.norm(AXIS)
SEED = _CFG['seed']
_GUSTS = tuple(_CFG['gust'])
_RADIUS = .116
_PERIOD = 6.
_WHOLE = 4.*_RADIUS/3.
_BINS = 8
_NAME = '第五项连续风雪'
_OWNER = '第五项候选'
_TAG = '第五项风雪回调'
_OLD = frozenset(_CFG['legacy'])
_SHAPE = np.asarray(_CFG['shape'])
_BASE = np.linspace(24., 38., _BINS)
# 每个速度分组沿同一方向运动，按世界格点取样。深度区间只决定细节可见度。
_ZONES = ((20., 55.), (8.5, 24.), (3.5, 10.2), (1.55, 4.25), (.80, 1.98))
__all__ = ['apply','verify','remove','bind_post','adapt_post','refresh','weather','world_field']

def _digest(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()

def _shot(frame):
    if not math.isfinite(frame) or not .5 <= frame < 2082.5:
        raise ValueError('超出全片有效采样区间')
    return next(i for i,(_,b) in enumerate(RANGES) if frame < b+.5)

def _phase(t):
    """开场四次阵风的平滑积分。跨周期只更新余时，位移保留完整累计量。"""
    cycles=math.floor(t/_PERIOD)
    local=t-cycles*_PERIOD
    area=cycles*len(_GUSTS)*_WHOLE
    gust=0.
    for c in _GUSTS:
        u=max(0.,min(1.,(local-c+_RADIUS)/(2.*_RADIUS)))
        area+=_WHOLE*u*u*(3.-2.*u)
        gust+=4.*u*(1.-u)
    return area,gust

def weather(frame, base=31.):
    """传入连续全局帧（允许快门子帧）。输出秒、风速增益、累计路程、速度。"""
    t=(float(frame)-1.)/30.
    area,gust=_phase(t)
    return t,gust,base*t+(46.-base)*area,base+(46.-base)*gust

def velocity(frame,base=31.):
    """开场实测合成方向，包含横漂和竖直沉降，不再重复加一次重力。"""
    return AXIS*weather(frame,base)[3]

def coordinate(origin,frame,base=31.):
    return np.asarray(origin,float)+weather(frame,base)[2]*AXIS

def _saturate(x):
    t=np.clip(x,0.,1.)
    return t*t*(3.-2.*t)

def _mix(z):
    z=np.asarray(z,dtype=np.uint32)
    z=(z^(z>>16))*np.uint32(0x7feb352d)
    z=(z^(z>>15))*np.uint32(0x846ca68b)
    return z^(z>>16)

def _random(h,k):
    return (_mix(h ^ np.uint32((k*0x9e3779b9)&0xffffffff)).astype(float)+.5)/4294967296.

def _grid(shape):
    if any(x<=0 for x in shape) or math.prod(shape)>1500000:
        raise ValueError('镜头参数超出标定视锥')
    return np.indices(shape,dtype=np.int32).reshape(3,-1).T

def _origin(cells,step,j,b):
    """只由世界格坐标、固定种子、细节级和速度组决定，不读取帧号或镜号。"""
    k=cells.astype(np.uint32,copy=False)
    h=_mix((k[:,0]*np.uint32(73856093)) ^ (k[:,1]*np.uint32(19349663)) ^
           (k[:,2]*np.uint32(83492791)) ^ np.uint32(SEED+3571*j+7919*b))
    p=(cells+np.column_stack([_random(h,r) for r in (1,2,3)]))*step
    return p,h

def _intrinsics(cam):
    # 世界位置，右上后为列的相机旋转，水平焦距（像素），主点。
    p,R,f,c=cam
    if not (np.isfinite(f) and f>0 and np.isfinite(R).all() and np.isfinite(p).all()):
        raise ValueError('无效相机参数')
    return np.asarray(p,float),np.asarray(R,float),float(f),np.asarray(c,float)

def project(points,cam):
    p,R,f,c=_intrinsics(cam)
    q=(np.asarray(points,float)-p)@R
    z=-q[...,2]
    return q[...,:2]*np.array([f,-f])/z[...,None]+c,z

def _corners(R,f,c,lo,hi):
    return np.asarray([((x-c[0])*z/f,(c[1]-y)*z/f,-z)
                       for z in (lo,hi) for x in (-96.,1120.) for y in (-96.,672.)])@R.T

def world_field(frame,cam,detail=False):
    """无状态逆平流查询，无逐帧重播、按镜换种、相机挂载或屏幕边缘回卷。"""
    _shot(frame)
    p,R,f,c=_intrinsics(cam)
    _,_,distance,speed=weather(frame,_BASE)
    # 使用首镜参考焦距固定每立方场景单位的密度，转动或变焦只改变可见范围。
    f0=1024.*43.923683166503906/51.5
    if abs(np.linalg.det(R)-1.)>1.e-4 or np.max(abs(R.T@R-np.eye(3)))>1.e-4:
        raise ValueError('相机基非正交')
    for j,(lo,hi) in enumerate(_ZONES):
        count,dep,_,length,width=_SHAPE[j]
        corners=_corners(R,f,c,lo,hi)
        vol=(hi**3-lo**3)*1024.*576./(3.*f0*f0)
        step=(vol*_BINS*.84/count)**(1./3.)
        vmin=corners.min(axis=0)+p
        vmax=corners.max(axis=0)+p
        spans=tuple(np.ceil((vmax-vmin)/step).astype(int)+2)
        grid=_grid(spans)
        for b in range(_BINS):
            delta=distance[b]*AXIS
            low=np.floor((vmin-delta)/step).astype(np.int32)
            cells=grid+low
            # 提前排除整个格子都在视锥之外的区域，保留跨边界粒子。
            rel=(cells+.5)*step+delta-p
            eye=rel@R
            margin=.867*step
            z=-eye[:,2]
            keep=((z>lo-margin)&(z<hi+margin)&
                  (np.abs(eye[:,0])<(z+margin)*(max(c[0],1024.-c[0])+96.)/f+margin)&
                  (np.abs(eye[:,1])<(z+margin)*(max(c[1],576.-c[1])+96.)/f+margin))
            cells=cells[keep]
            if not len(cells):continue
            origin,h=_origin(cells,step,j,b)
            pts=origin+delta
            uv,z=project(pts,cam)
            keep=((z>lo)&(z<hi)&(uv[:,0]>-96.)&(uv[:,0]<1120.)&
                  (uv[:,1]>-96.)&(uv[:,1]<672.))
            if not keep.any():continue
            pts,h,z=pts[keep],h[keep],z[keep]
            fade=_saturate((z-lo)/(.16*(hi-lo)))*_saturate((hi-z)/(.16*(hi-lo)))
            # 开场真实雪芯半径。远景以同一参考焦平面的雪条宽度表示亚像素散射。
            radius=.00075+.00155*_random(h,4)
            halo=.5*width*dep/f0*(.57+.81*_random(h,5))/.975
            halfwidth=np.maximum(radius,halo)*np.sqrt(fade)
            # 长轴平行世界速度，固定开场等效曝光，保留速度增益，不叠加源镜头变速。
            extent=length*dep/f0*(.5+1.08*_random(h,6))/1.04
            length3=extent*speed[b]/31.
            along=AXIS[None,:]*(length3*.5*fade)[:,None]
            side=np.cross(pts-p,AXIS)
            norm=np.linalg.norm(side,axis=1)
            bad=norm<1.e-9
            if bad.any():
                side[bad]=np.cross(AXIS,[0.,0.,1.])
                norm[bad]=np.linalg.norm(side[bad],axis=1)
            side*= (halfwidth/norm)[:,None]
            # 避免正对吹雪方向时雪条退化成零面积，保留可见雪芯。
            up=np.cross(side,pts-p)
            up/=np.maximum(np.linalg.norm(up,axis=1)[:,None],1.e-12)
            along+=up*(np.maximum(0.,halfwidth-np.linalg.norm(
                np.cross(along,pts-p),axis=1)/np.linalg.norm(pts-p,axis=1)))[:,None]
            if detail:
                yield j,b,cells[keep],origin[keep],pts,along,side,fade,radius
            else:
                yield j,pts,along,side

def geometry(frame,cam):
    chunks=[];mat=[]
    for j,p,a,w in world_field(frame,cam):
        # 每条带三段，首尾收窄。禁用变拓扑物体的变形模糊，避免跨粒子插值。
        v=np.stack([p+a*t+w*s*u for t,s in ((-1.,.2),(-.36,.8),(.5,1.),(1.,.2))
                    for u in (-1.,1.)],axis=1)
        chunks.append(v.reshape(-1,3))
        mat.extend([j]*len(p)*3)
    if not chunks:raise ValueError('当前视锥未取得雪样')
    verts=np.concatenate(chunks)
    ix=(np.arange(len(mat)//3)*8)[:,None,None]+np.array(
        [[0,1,3,2],[2,3,5,4],[4,5,7,6]])[None,:,:]
    return verts,ix.reshape(-1,4),np.asarray(mat,dtype=np.int32)

def _cam(scene):
    camera=scene.camera
    if camera is None or camera.data.type!='PERSP':
        raise ValueError('要求透视相机')
    mw=camera.matrix_world
    p=np.asarray(mw.translation,dtype=float)
    R=np.asarray(mw.to_quaternion().normalized().to_matrix(),dtype=float)
    corners=np.array([tuple(v) for v in camera.data.view_frame(scene=scene)])
    s=corners[:,:2]/-corners[:,2:3]
    l,b=s.min(axis=0);r,t=s.max(axis=0)
    f=1024./(r-l)
    if abs(576./(t-b)/f-1.)>.003:raise ValueError('画幅偏离工程标定')
    return p,R,f,np.array([-l*f,t*f])

def _mat(bpy,j):
    name=_NAME+'光度'+str(j+1)
    m=bpy.data.materials.get(name)
    if m is not None:
        if not m.get(_OWNER):raise ValueError('候选材质名已占用')
        return m
    m=bpy.data.materials.new(name);m[_OWNER]=True;m.use_nodes=True
    tree=m.node_tree;tree.nodes.clear()
    output=tree.nodes.new('ShaderNodeOutputMaterial')
    mix=tree.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=(.32,.23,.165,.11,.055)[j]
    clear=tree.nodes.new('ShaderNodeBsdfTransparent')
    emit=tree.nodes.new('ShaderNodeEmission')
    emit.inputs[0].default_value=(.64,.8,1.,1.)
    emit.inputs[1].default_value=1.6
    for src,dst in ((clear.outputs[0],mix.inputs[1]),(emit.outputs[0],mix.inputs[2]),
                    (mix.outputs[0],output.inputs[0])):tree.links.new(src,dst)
    return m

def _old(scene):
    for ob in scene.objects:
        if ob.type=='MESH' and _digest(ob.name) in _OLD:yield ob

def _state(scene):
    return next((h for h in _handlers() if getattr(h,'_wind_tag',None)==_TAG
                 and h._scene_ptr==scene.as_pointer()),None)

def _handlers():
    import bpy
    return bpy.app.handlers.frame_change_post

def _absolute(scene,offset):
    # 使用输出帧与快门子帧。忽略重映射后的帧号及局部动画源位置。
    return float(scene.frame_current)+float(getattr(scene,'frame_subframe',0.))+offset

def _update(scene,state):
    frame=_absolute(scene,state.offset)
    verts,faces,levels=geometry(frame,_cam(scene))
    ob=state.cloud;mesh=ob.data
    mesh.clear_geometry()
    mesh.from_pydata(verts.tolist(),[],faces.tolist())
    mesh.polygons.foreach_set('material_index',levels)
    mesh.update()
    for old,_,_ in state.saved:
        old.hide_render=True
        old.hide_viewport=True
    ob.hide_render=False;ob.hide_viewport=False
    ob['环境帧']=frame
    ob['环境秒']=weather(frame)[0]
    ob['世界风雪单位方向']=AXIS.tolist()
    ob['世界风雪速度']=velocity(frame).tolist()
    state.last=frame
    return len(levels)//3

def refresh(scene):
    state=_state(scene)
    if state is None:raise ValueError('尚未挂接风雪')
    return _update(scene,state)

def apply(scene, *, offset=0):
    """整片传场景即可。只有一至四百五十帧的独立工程显式传偏移一千六百三十二。"""
    import bpy
    if offset not in (0,1632):raise ValueError('无效时间偏移')
    if abs(scene.render.fps/scene.render.fps_base-30.)>1.e-7:raise ValueError('场景帧率不符')
    if offset and (not 1<=scene.frame_current<=450 or scene.frame_end>450):raise ValueError('偏移只适用于局部独立段')
    _shot(_absolute(scene,offset))
    old=_state(scene)
    if old is not None:
        if old.offset!=offset:raise ValueError('重复挂接的时间基不同')
        refresh(scene);return verify(scene)
    if scene.objects.get(_NAME) is not None:raise ValueError('场景中有未卸载的候选，请从干净副本装载')
    saved=[(ob,ob.hide_render,ob.hide_viewport) for ob in _old(scene)]
    if int(scene.frame_end)>=1632 and len(saved)!=len(_OLD):
        raise ValueError('原风雪对象集合与标定不符，已保留原场景')
    def on_frame(s,*_):
        if s.as_pointer()!=on_frame._scene_ptr or on_frame.busy:return
        on_frame.busy=True
        try:_update(s,on_frame)
        except Exception:
            on_frame.last=None
            on_frame.cloud.hide_render=True
            raise
        finally:on_frame.busy=False
    on_frame._wind_tag=_TAG;on_frame._scene_ptr=scene.as_pointer()
    on_frame.offset=offset;on_frame.busy=False;on_frame.saved=saved;on_frame.last=None
    mesh=bpy.data.meshes.new(_NAME);ob=bpy.data.objects.new(_NAME,mesh)
    on_frame.cloud=ob;ob[_OWNER]=True;mesh[_OWNER]=True
    try:
        scene.collection.objects.link(ob)
        for j in range(5):mesh.materials.append(_mat(bpy,j))
        for prop in ('visible_shadow','visible_diffuse','visible_glossy','visible_transmission','visible_volume_scatter'):
            if hasattr(ob,prop):setattr(ob,prop,False)
        if hasattr(ob,'cycles') and hasattr(ob.cycles,'use_deform_motion'):
            ob.cycles.use_deform_motion=False
        if hasattr(ob,'cycles') and hasattr(ob.cycles,'use_motion_blur'):
            ob.cycles.use_motion_blur=False
        _handlers().append(on_frame)
        refresh(scene);return verify(scene)
    except Exception:
        _release(on_frame)
        raise

def verify(scene):
    s=_state(scene)
    if s is None:raise ValueError('未安装独立候选')
    f=_absolute(scene,s.offset)
    if s.last!=f or s.cloud.parent is not None or s.cloud.hide_render:
        raise ValueError('雪场时刻或挂载状态不符')
    if any(not o.hide_render for o,_,_ in s.saved):raise ValueError('旧雪层仍在生效')
    if not len(s.cloud.data.vertices):raise ValueError('当前雪场为空')
    return {'镜序':_shot(f)+1,'全局帧':f,'粒子数':len(s.cloud.data.vertices)//8,
            '替换层数':len(s.saved),'环境秒':weather(f)[0],'已画面验收':False}

def _release(state):
    import bpy
    if state in _handlers():_handlers().remove(state)
    for ob,r,v in state.saved:
        ob.hide_render=r;ob.hide_viewport=v
    cloud=state.cloud;mesh=cloud.data;mats=list(mesh.materials)
    bpy.data.objects.remove(cloud,do_unlink=True)
    if not mesh.users:bpy.data.meshes.remove(mesh)
    for m in mats:
        if m and m.get(_OWNER) and not m.users:bpy.data.materials.remove(m)

def remove(scene):
    state=_state(scene)
    if state:_release(state)
    return state is not None

def adapt_post(source,global_frame):
    """只改第三镜候选后期函数的阵风、雾的方向来源和旧雪层贡献。
    原料完整性检查照常运行。调用方提供原始函数文本，返回脱离生产文件的语法树。
    """
    if _shot(global_frame)!=2:raise ValueError('只适用第三镜后期')
    fn=ast.parse(textwrap.dedent(source)).body[0]
    text_digest=_digest('\n'.join(l.rstrip() for l in textwrap.dedent(source).splitlines()).rstrip())
    if not isinstance(fn,ast.FunctionDef) or (text_digest!=_CFG['pre'] and _digest(ast.dump(fn,include_attributes=False))!=_CFG['post']):
        raise ValueError('后期版本与标定不符')
    def statement(line):
        return next(q for q in fn.body if q.lineno-fn.lineno==line-211)
    g=statement(243);base=statement(245);fog=statement(246);snow=statement(268)
    g.value=ast.copy_location(ast.Constant(float(weather(global_frame)[1])),g.value)
    # 使用原片遮罩、雾基底和全局阵风浓度，去掉另一个局部时钟的方向平移。
    fog.value=ast.copy_location(ast.Name(base.targets[0].id,ast.Load()),fog.value)
    # 初始世界层已包含雪，原合成函数不再把二维屏幕雪叠加第二次。
    snow.value=ast.copy_location(ast.BinOp(snow.value,ast.Mult(),ast.Constant(0.)),snow.value)
    return ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[]))

def bind_post(module,global_frame):
    """仅在第三镜的独立候选后期进程内使用，返回撤销函数。"""
    if _shot(global_frame)!=2:raise ValueError('非第三镜')
    key=next((k for k,f in vars(module).items() if inspect.isfunction(f)
              and f.__module__==module.__name__ and f.__code__.co_firstlineno==211),None)
    if not key:raise ValueError('未找到匹配的后期函数')
    prior=getattr(module,key)
    tree=adapt_post(inspect.getsource(prior),global_frame)
    space={}
    exec(compile(tree,'<第五项后期>','exec'),vars(module),space)
    patched=space[key]
    setattr(module,key,patched)
    def restore():
        if getattr(module,key) is patched:setattr(module,key,prior)
    return restore
