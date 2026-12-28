"""共享队列内的只读观察函数。仅供后续独立抽样显式调用，不创建场景或渲染作业。
局部光源只核实几何关系，不把能量或距离当作实测照度，不跳过透明或无阴影物。
"""
import math
from collections import Counter
def finite(x):
    return isinstance(x,(int,float)) and math.isfinite(x)
def classify(data):
    kind={'AREA':'面光','POINT':'点光','SPOT':'聚光','SUN':'太阳'}.get(data.type,'其他')
    e=float(data.energy)
    if not math.isfinite(e):raise ValueError('非有限能量')
    if e<=0:return '停用',()
    factors=[]
    for tag,attr in [('漫射','diffuse_factor'),('高光','specular_factor'),('透射','transmission_factor'),('体积','volume_factor')]:
        q=getattr(data,attr,None)
        if q is not None and float(q)>0:factors.append(tag)
    return kind,tuple(factors)
def from_front(cos,angular_radius):
    s=math.sin(angular_radius)
    if cos>s:return '向阳'
    if cos<-s:return '背向'
    return '擦边'
def rim(diameter,spec):
    if not finite(diameter) or not 0<=diameter<math.pi/2:raise ValueError('角径异常')
    if spec<1 or spec>128:raise ValueError('抽样数异常')
    if diameter==0:return [(0.,0.,1.)]
    f=2*math.sin(diameter*.25)**2
    out=[]
    for i in range(spec):
        z=1.-(i+.5)*f/spec
        r=math.sqrt(max(0.,1-z*z))
        a=math.pi*(3-math.sqrt(5))*i
        out.append((r*math.cos(a),r*math.sin(a),z))
    return out
def original(o):return getattr(o,'original',o)
def solid(ob,poly,shadow):
    if not ob or getattr(ob,'hide_render',True) or getattr(ob,'type','')!='MESH':return False
    if not getattr(ob,'visible_shadow' if shadow else 'visible_camera',True):return False
    if not 0<=poly<len(ob.data.polygons):return False
    slot=ob.data.polygons[poly].material_index
    if slot>=len(ob.material_slots):return False
    mat=ob.material_slots[slot].material
    if mat is None:return False
    if not getattr(mat,'use_nodes',False):return getattr(mat,'diffuse_color',(0,0,0,0))[3]>=1
    tree=mat.node_tree
    outputs=[n for n in tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output]
    if len(outputs)!=1:return False
    sock=outputs[0].inputs.get('Surface')
    if not sock or len(sock.links)!=1:return False
    n=sock.links[0].from_node
    if n.type!='BSDF_PRINCIPLED' or n.mute:return False
    for key,ref in (('Alpha',1.),('Transmission Weight',0.)):
        s=n.inputs.get(key)
        if not s or s.is_linked or abs(s.default_value-ref)>1e-6:return False
    return True
def rays(scene,reference,columns=9,rows=5,spec=13,maxlights=256):
    import bpy
    from mathutils import Vector
    if bpy.context.scene!=scene or not scene.camera:raise ValueError('场景上下文不符')
    if not 0<columns*rows<=225:raise ValueError('取样超额')
    deps=bpy.context.evaluated_depsgraph_get()
    cam=scene.camera.evaluated_get(deps)
    if cam.data.type!='PERSP':raise ValueError('需透视相机')
    corners=cam.data.view_frame(scene=scene)
    origin=cam.matrix_world.translation.copy()
    rotation=cam.matrix_world.to_quaternion().normalized()
    kinds=Counter();factors=Counter();aux=[];sun=[];uncertain=Counter()
    for inst in deps.object_instances:
        o=inst.object
        if o.type!='LIGHT' or o.hide_render or (inst.parent and inst.parent.hide_render):continue
        k,fs=classify(o.data)
        if k=='停用':continue
        kinds[k]+=1
        zm=inst.matrix_world.to_quaternion()@Vector((0.,0.,1.))
        if k=='太阳':
            sun.append((zm.normalized(),float(o.data.angle)));continue
        if not getattr(o.data,'use_shadow',False):uncertain['关闭投影']+=1
        if getattr(o.data,'use_nodes',False):uncertain['使用节点']+=1
        if getattr(o,'light_linking',None) and any(getattr(o.light_linking,t,None) for t in ('receiver_collection','blocker_collection')):uncertain['链接需核']+=1
        for flag in fs:factors[flag]+=1
        aux.append((k,inst.matrix_world.translation.copy(),-zm.normalized(),getattr(o.data,'spot_size',None),getattr(o.data,'cutoff_distance',None) if getattr(o.data,'use_custom_distance',False) else None))
    if len(sun)!=1 or len(aux)>maxlights:raise ValueError('场景光源需专门核实')
    sol,diam=sun[0]
    gap=math.degrees(sol.angle(Vector(reference).normalized()))
    if gap>.05:raise ValueError('太阳方向未对齐')
    ex=sol.orthogonal().normalized();ey=sol.cross(ex).normalized()
    rays0=[x*ex+y*ey+z*sol for x,y,z in rim(diam,spec)]
    counts=Counter(); solar=Counter(); local=Counter();reflection=Counter()
    points=0
    def trace(origin,ray,dmax):
        hit,p,n,ix,obj,_=scene.ray_cast(deps,origin,ray,distance=dmax)
        if not hit:return '中心线无阻挡'
        try:e=obj.evaluated_get(deps)
        except (ValueError,ReferenceError):return '首交点待核'
        return '中心线受阻' if solid(e,ix,True) else '首交点待核'
    for j in range(rows):
        for i in range(columns):
            u,v=(i+.5)/columns,(j+.5)/rows
            vec=corners[2].lerp(corners[1],u).lerp(corners[3].lerp(corners[0],u),v).normalized()
            ray=rotation@vec
            clip=-vec.z
            if clip<=0:raise ValueError('相机朝向异常')
            ok,p,n,ix,owner,_=scene.ray_cast(deps,origin+ray*(cam.data.clip_start/clip),ray,distance=(cam.data.clip_end-cam.data.clip_start)/clip)
            if not ok:counts['未命中']+=1;continue
            if not owner or n.length<.5:counts['首交点待核']+=1;continue
            ee=owner.evaluated_get(deps)
            if not solid(ee,ix,False):counts['材质或可见性待核']+=1;continue
            n=n.normalized()
            if n.dot(ray)>=0:counts['反向几何面待核']+=1;continue
            points+=1
            c=n.dot(sol)
            counts[from_front(c,diam/2)]+=1
            # 偏移量按世界坐标的单精度分辨率确定，不以相机距离放大。
            eps=max(1e-5,4*max(abs(v) for v in p)*2**-23)
            start=p+n*eps
            for direction in rays0:
                if n.dot(direction)<=0:solar['低于切平面']+=1
                else:solar[trace(start,direction,1e7)]+=1
            # 只验证几何镜面方向，不能代替微表面反射或凹凸法线。
            half=(-ray+sol)
            if half.length>1e-8 and c>0:
                out=ray.reflect(n).normalized()
                if out.angle(sol)<=diam/2:
                    reflection[trace(start,out,1e7)]+=1
                else:reflection['太阳盘外']+=1
            else:reflection['非直射']+=1
            for k,position,axis,angle,cut in aux:
                d=position-p
                dist=d.length
                if dist<4*eps:local['近距离待核']+=1;continue
                d.normalize()
                if n.dot(d)<=0:local['中心低于切平面']+=1;continue
                if k=='面光' and (-d).dot(axis)<=0:local['面光背面']+=1;continue
                if k=='聚光' and angle is not None and (-d).dot(axis)<math.cos(.5*angle):local['中心在光锥外']+=1;continue
                if cut is not None and dist>cut:local['截断设置待核']+=1;continue
                local[trace(start,d,dist-2*eps)]+=1
    assert sum(counts.values())==columns*rows
    assert sum(local.values())==len(aux)*points and sum(solar.values())==len(rays0)*points
    assert sum(reflection.values())==points
    return {'光源类别':dict(kinds),'通道开关':dict(factors),'附加光源设置待核':dict(uncertain),'采样分类':dict(counts),'几何探针数':points,'太阳角径度':math.degrees(diam),'太阳方向误差度':gap,'太阳盘面积抽样':dict(solar),'局部光源中心线':dict(local),'几何镜面方向':dict(reflection),'验收通过':False,'说明':'视口依赖图的几何诊断，不替代渲染、材质和照度验收。灯具中心线无阻挡不等同有照度。透明、链接、光源面积、渲染专属可见性及凹凸仍须核查。'}
def test():
    from types import SimpleNamespace
    n=0
    for kind in ('AREA','SUN','POINT','SPOT'):
        a=SimpleNamespace(type=kind,energy=0)
        assert classify(a)==('停用',());n+=1
        a.energy=1;a.diffuse_factor=1.;a.specular_factor=0.
        assert classify(a)[1]==('漫射',);n+=1
    for diam in (0,.01,.53,1,5):
        for ct in (1,2,13,32,64,128):
            r=math.radians(diam)
            pts=rim(r,ct)
            assert len(pts)==(1 if diam==0 else ct)
            assert max(abs(math.hypot(*p)-1) for p in pts)<1e-12
            assert min(p[2] for p in pts)>=math.cos(.5*r)-1e-12
            assert abs(sum(p[2] for p in pts)/len(pts)-.5*(1+math.cos(.5*r)))<1e-12
            n+=4
        assert from_front(1,r/2)=='向阳' and from_front(-1,r/2)=='背向' and from_front(0,r/2)=='擦边';n+=3
    for val in (-1.,math.pi,float('nan')):
        try:rim(val,3)
        except ValueError:n+=1
        else:raise AssertionError
    return n
