"""专项九独立入口。第五项就位后调用 apply(scene)，回滚只需 remove(scene)。"""
import importlib.util
import json
import math
from pathlib import Path
from functools import lru_cache
import numpy as np

HERE=Path(__file__).resolve().parent
TAG='_nine_windscreen_ice'
NAME='九·风挡瞬态冰屑'
def module(path):
    spec=importlib.util.spec_from_file_location('_local_'+path.stem,path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
ice=module(HERE/'impact.py')

@lru_cache(maxsize=1)
def environment():
    # 通过只读数值接口接入第五项，不调用其应用、移除或刷新。
    path,=HERE.parent.glob('五*/patch.py')
    w=module(path)
    if not np.allclose(w.AXIS,[.733590,-.663205,-.148340],atol=.000002):
        raise ValueError('开场来流不匹配')
    bands,=[x for x in vars(w).values() if isinstance(x,np.ndarray) and x.shape==(8,) and np.allclose(x,np.arange(24,40,2))]
    return w,bands.copy()

@lru_cache(maxsize=16384)
def speed(frame,band):
    w,bands=environment()
    return float(w.weather(frame,float(bands[band]))[3])

def wind(frames,bands):
    w,_=environment()
    return np.fromiter((speed(float(t),int(k)) for t,k in zip(frames,bands)),float,len(frames))[:,None]*w.AXIS

@lru_cache(maxsize=2)
def field(short=False):return ice.Field(ice.load(short))

@lru_cache(maxsize=1)
def binding(short=False):
    # 正式机位由制作清单交叉定位，不按相似名称猜测。
    docs=[json.loads(p.read_text(encoding='utf-8-sig')) for p in HERE.parents[1].glob('*scene*.json') if 11500<p.stat().st_size<54000]
    row,=[list(v.values()) for d in docs if isinstance(d,dict) for sub in d.values()
          if isinstance(sub,dict) and len(sub)==1 for v in sub.values() if isinstance(v,dict)
          and len(v)==17 and [*v.values()][3:5]==[1633,2082] and list(v.values())[15]==1993]
    if row[7]!=30 or row[16]!=1632:raise ValueError('清单不符')
    if short:
        primary,=[list(v.values()) for d in docs for sub in d.values() if isinstance(sub,dict) and len(sub)==12
          for v in sub.values() if isinstance(v,dict) and list(v.values())[1:3]==[241,600]]
        if primary[3]!=474 or primary[7]!=.255 or primary[10]:raise ValueError('正式分镜清单不符')
        return row[11],row[11],None,primary[13]
    return tuple(row[10:14])

def pose(scene):
    f=float(scene.frame_current)+float(getattr(scene,'frame_subframe',0))
    short=241<=f<=600
    if not short and not ice.START<=f<=ice.END:return None
    root,body,pivot,camera=binding(short)
    cam=scene.camera
    if not cam or cam.name!=camera or not cam.parent:return None
    if not short and cam.parent.name!=pivot:return None
    rig=cam.parent if short else cam.parent.parent
    if not rig or rig.name!=root:return None
    lens=cam.data
    render=scene.render
    if (lens.type!='PERSP' or lens.dof.use_dof or abs(lens.lens-17.8)>.0002 or
        abs(lens.sensor_width-36.)>.0002 or abs(lens.shift_x)+abs(lens.shift_y)>.0001 or
        not (np.allclose([lens.clip_start,lens.clip_end],[.012,68000]) or
             (short and np.allclose([lens.clip_start,lens.clip_end],[.009,18000]))) or
        abs(render.fps/render.fps_base-30.)>1.e-5 or
        abs(render.resolution_x*render.pixel_aspect_x/(render.resolution_y*render.pixel_aspect_y)-16/9)>.003):
        raise ValueError('相机参数不同')
    active=field(short)
    b=active.b
    idx=f-active.start
    mat=np.asarray(rig.matrix_world,dtype=float)
    cam_mat=np.asarray(cam.matrix_world,dtype=float)
    expected=ice.rot(ice.interp(active.q,idx))
    eye,view,_=active.camera(idx)
    if (not np.allclose(mat[:3,:3],expected,atol=.002) or
        np.linalg.norm(mat[:3,3]-ice.interp(b['pos'],idx))>.035 or
        np.linalg.norm(cam_mat[:3,3]-(mat[:3,3]+mat[:3,:3]@eye))>.005 or
        not np.allclose(cam_mat[:3,:3],mat[:3,:3]@view,atol=.002)):
        raise ValueError('实际姿态偏离轨迹')
    return f,rig,body,active

def geometry_guard(scene,body):
    expected=field().b['glass']
    found=set()
    for inst in scene.objects:
        coll=getattr(inst,'instance_collection',None)
        if not coll or inst.hide_render:continue
        for o in coll.all_objects:
            if o.type!='MESH' or not o.parent or o.parent.name!=body or o.hide_render:continue
            if len(o.data.vertices)!=3551 or len(o.data.polygons)!=3432:continue
            a=np.empty(3551*3,dtype=np.float32)
            o.data.vertices.foreach_get('co',a)
            if np.max(np.abs(a.reshape(-1,3)-expected))<.00002:
                if not np.allclose(np.asarray(o.matrix_local),np.eye(4),atol=.00002):
                    raise ValueError('风挡局部变换不符')
                if np.linalg.norm(np.asarray(coll.instance_offset))>.0002:raise ValueError('实例偏移不符')
                found.add(o.as_pointer())
    if len(found)!=1:raise ValueError('实际外罩不唯一')

def overlap_mask(verts,global_xyz):
    """全局粒子中心已在同一条迎雪掠入段时，只保留一次来迹，接触响应独立保留。"""
    p=verts.reshape(-1,6,2,3).mean(axis=2)
    if len(p)==0:return np.zeros(0,bool)
    lo=p.min((0,1))-.045;hi=p.max((0,1))+.045
    pts=global_xyz[np.all((global_xyz>=lo)&(global_xyz<=hi),axis=1)]
    out=np.zeros(len(p),bool)
    a=p[:,:-1];v=p[:,1:]-a
    for start in range(0,len(pts),24):
        d=pts[None,None,start:start+24,:]-a[:,:,None,:]
        t=np.clip(ice.dot(d,v[:,:,None,:])/np.maximum(ice.dot(v,v)[:,:,None],1.e-12),0,1)
        delta=d-t[...,None]*v[:,:,None,:]
        out|=np.any(ice.dot(delta,delta)<.032**2,axis=(1,2))
    return out

def dedup(result,global_xyz):
    incoming=np.flatnonzero(result['mode']==0)
    overlap=overlap_mask(result['verts'].reshape(-1,12,3)[incoming],global_xyz)
    keep=np.ones(len(result['mode']),bool)
    keep[incoming[overlap]]=False
    v=result['verts'].reshape(-1,12,3)[keep].reshape(-1,3)
    a=result['alpha'].reshape(-1,12)[keep].reshape(-1)
    return v,result['faces'][:int(keep.sum())*10],a,int(overlap.sum())

def upstream_points(scene,rig,frame):
    w,_=environment()
    info=w.verify(scene)
    if not info or not any(isinstance(v,(int,float)) and abs(v-frame)<.0001 for v in info.values()):
        raise ValueError('全局风雪未同步')
    candidates=[scene.objects.get(v) for v in set(x for x in vars(w).values() if isinstance(x,str) and len(x)<90)]
    ob,=[o for o in candidates if o and o.type=='MESH' and not o.hide_render and len(o.data.materials)==5]
    count=len(ob.data.vertices)
    if not count or count%8 or count>400000:raise ValueError('上游粒子拓扑不同')
    arr=np.empty(count*3,np.float32)
    ob.data.vertices.foreach_get('co',arr)
    sections=arr.reshape(-1,4,2,3)
    c=(sections[:,0].mean(1)+sections[:,3].mean(1))*.5
    local=np.linalg.inv(np.asarray(rig.matrix_world))@np.asarray(ob.matrix_world)
    return c@local[:3,:3].T+local[:3,3]

def material(bpy):
    mat=bpy.data.materials.new(NAME)
    mat[TAG]=True
    try:
        mat.use_nodes=True
        nodes=mat.node_tree.nodes
        nodes.clear()
        links=mat.node_tree.links
        trans=nodes.new('ShaderNodeBsdfTransparent')
        light=nodes.new('ShaderNodeEmission')
        light.inputs[0].default_value=(.69,.805,.90,1.)
        light.inputs[1].default_value=.94
        attr=nodes.new('ShaderNodeAttribute')
        attr.attribute_name=TAG
        mix=nodes.new('ShaderNodeMixShader')
        out=nodes.new('ShaderNodeOutputMaterial')
        links.new(attr.outputs['Fac'],mix.inputs[0])
        links.new(trans.outputs[0],mix.inputs[1])
        links.new(light.outputs[0],mix.inputs[2])
        links.new(mix.outputs[0],out.inputs[0])
        return mat
    except Exception:
        bpy.data.materials.remove(mat)
        raise

def own(scene):
    item=scene.objects.get(NAME)
    if item and (not item.get(TAG) or item.type!='MESH' or not item.data.get(TAG) or item.data.users!=1 or len(item.users_scene)!=1):
        raise ValueError('命名冲突或共享数据')
    return item

def create(scene,bpy):
    if bpy.data.objects.get(NAME):raise ValueError('已有同名对象')
    mesh=bpy.data.meshes.new(NAME)
    obj=None
    mat=None
    try:
        mesh[TAG]=True
        obj=bpy.data.objects.new(NAME,mesh)
        obj[TAG]=True
        obj.hide_render=True
        for prop in ('visible_diffuse','visible_glossy','visible_volume_scatter','visible_shadow'):
            if hasattr(obj,prop):setattr(obj,prop,False)
        for settings in (obj,getattr(obj,'cycles',None)):
            if hasattr(settings,'use_motion_blur'):settings.use_motion_blur=False
        mat=material(bpy)
        mesh.materials.append(mat)
        scene.collection.objects.link(obj)
        return obj
    except Exception:
        if obj:bpy.data.objects.remove(obj,do_unlink=True)
        if not mesh.users:bpy.data.meshes.remove(mesh)
        if mat and not mat.users:bpy.data.materials.remove(mat)
        raise

def hide(scene):
    o=own(scene)
    if o:o.hide_render=o.hide_viewport=True

def refresh(scene,check=True):
    import bpy
    try:
        state=pose(scene)
        if state is None:
            hide(scene)
            return False
        frame,rig,body,active=state
        prev=own(scene)
        if check or not prev or prev.get('ice_cut')!=active.start:geometry_guard(scene,body)
        points=upstream_points(scene,rig,frame)
        result=active.frame(frame,wind,active.shutter)
        v,f,a,removed=dedup(result,points)
        obj=own(scene) or create(scene,bpy)
        obj.hide_render=True
        mesh=obj.data
        if mesh.attributes.get(TAG):mesh.attributes.remove(mesh.attributes[TAG])
        mesh.clear_geometry()
        mesh.from_pydata(v.tolist(),[],f.tolist())
        opacity=mesh.attributes.new(name=TAG,type='FLOAT',domain='POINT')
        opacity.data.foreach_set('value',np.ascontiguousarray(a,np.float32))
        mesh.update()
        obj.matrix_world=rig.matrix_world.copy()
        obj['ice_frame']=frame
        obj['ice_cut']=active.start
        obj['ice_removed']=removed
        obj.hide_viewport=obj.hide_render=False
        return True
    except Exception:
        hide(scene)
        raise

def handlers(scene):
    import bpy
    return [h for h in bpy.app.handlers.frame_change_post if getattr(h,TAG,None)==scene.as_pointer()]

def apply(scene):
    """在正式乙镜已激活、第五项完成刷新后调用。重复应用只刷新当前几何。"""
    import bpy
    if not refresh(scene):return False
    old=handlers(scene)
    if len(old)>1:raise ValueError('重复回调')
    if not old:
        def sync(s,*args):
            if s.as_pointer()!=getattr(sync,TAG) or sync.busy:return
            sync.busy=True
            try:
                refresh(s,False)
            except Exception:
                hide(s)
                sync.failed=True
            else:sync.failed=False
            finally:sync.busy=False
        setattr(sync,TAG,scene.as_pointer())
        sync.busy=sync.failed=False
        bpy.app.handlers.frame_change_post.append(sync)
    else:old[0].failed=False
    return verify(scene)

def verify(scene):
    o=own(scene)
    state=pose(scene)
    if state is None:
        if o and not o.hide_render:raise ValueError('镜外残留')
        return False
    h=handlers(scene)
    if len(h)!=1 or h[0].failed or not o or o.hide_render or abs(o.get('ice_frame',-1)-state[0])>.0001:
        raise ValueError('更新不同步')
    if not 0<len(o.data.vertices)<=ice.MAX_VERTS or len(o.data.polygons)>ice.MAX_FACES:
        raise ValueError('几何预算异常')
    if len(o.data.materials)!=1 or not o.data.materials[0].get(TAG) or not o.data.attributes.get(TAG):
        raise ValueError('透明度通道异常')
    return dict(strokes=len(o.data.vertices)//12,duplicates=o['ice_removed'],verified=True)

def remove(scene):
    import bpy
    obj=own(scene)
    for h in handlers(scene):bpy.app.handlers.frame_change_post.remove(h)
    if obj:
        mesh=obj.data
        mats=[m for m in mesh.materials if m and m.get(TAG)]
        bpy.data.objects.remove(obj,do_unlink=True)
        if not mesh.users:bpy.data.meshes.remove(mesh)
        for m in mats:
            if not m.users:bpy.data.materials.remove(m)
    return True
