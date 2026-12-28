"""纯数值几何回归，使用可控平面与确定性求交替身。不会打开三维工程或提交作业。"""
import sys,math,runpy
from types import SimpleNamespace as S
from pathlib import Path
T=Path(__file__).resolve().parent
def test():
    if 'bpy' in sys.modules:raise RuntimeError('仅限独立数值运行')
    m=runpy.run_path(str(T/'单太阳与局部光源量测.py'))
    class V:
        def __init__(self,xyz):self.x,self.y,self.z=xyz
        def __iter__(self):return iter((self.x,self.y,self.z))
        def __neg__(self):return V((-self.x,-self.y,-self.z))
        def __add__(self,q):return V(a+b for a,b in zip(self,q))
        def __sub__(self,q):return self+-q
        def __mul__(self,k):return V(k*x for x in self)
        __rmul__=__mul__
        @property
        def length(self):return math.hypot(*self)
        def copy(self):return V(self)
        def normalized(self):return self*(1/self.length)
        def normalize(self):self.x,self.y,self.z=self.normalized()
        def dot(self,q):return sum(a*b for a,b in zip(self,q))
        def lerp(self,q,u):return self*(1-u)+q*u
        def cross(self,q):return V((self.y*q.z-self.z*q.y,self.z*q.x-self.x*q.z,self.x*q.y-self.y*q.x))
        def orthogonal(self):return self.cross(V((0,1,0)))
        def reflect(self,n):return self-2*n.dot(self)*n
        def angle(self,q):return math.atan2(self.cross(q).length,self.dot(q))
    class Matrix:
        def __init__(self,v):self.translation=V(v)
        def to_quaternion(self):return self
        def normalized(self):return self
        def __matmul__(self,v):return v.copy()
    class Plane:
        type='MESH';hide_render=False;visible_shadow=True;visible_camera=True
        data=S(polygons=[S(material_index=0)])
        material_slots=[S(material=S(use_nodes=False,diffuse_color=(1,1,1,1)))]
        def evaluated_get(self,deps):return self
    class Lens:
        type='PERSP';clip_start=.1;clip_end=10
        def view_frame(self,scene):return [V(p) for p in ((1,1,-1),(1,-1,-1),(-1,-1,-1),(-1,1,-1))]
    class Camera:
        data=Lens()
        matrix_world=Matrix((0,0,1))
        def evaluated_get(self,dep):return self
    class Scene:
        camera=Camera()
        opaque=Plane()
        block=False
        def ray_cast(self,deps,origin,ray,distance):
            fail=(False,None,None,None,None,None)
            if ray.z<0 and origin.z>.1:
                t=-origin.z/ray.z
                if not 0<t<distance:return fail
                return True,origin+ray*t,V((0,0,1)),0,self.opaque,None
            if self.block and ray.z>0 and distance>.6:
                return True,origin+ray*.5,V((0,0,-1)),0,self.opaque,None
            return fail
    def light(kind,pos=(0,0,2)):
        return S(object=S(type='LIGHT',hide_render=False,data=S(type=kind,energy=1.,angle=math.radians(.53),use_shadow=True,diffuse_factor=1.,specular_factor=1.,spot_size=math.pi/4)),parent=None,matrix_world=Matrix(pos))
    sc=Scene()
    dep=S(object_instances=[light('SUN'),light('AREA'),light('POINT'),light('POINT',(0,0,-1))])
    saved={k:sys.modules.get(k) for k in ['bpy','mathutils']}
    try:
        sys.modules['bpy']=S(context=S(scene=sc,evaluated_depsgraph_get=lambda:dep))
        sys.modules['mathutils']=S(Vector=V)
        run=lambda *v:m['rays'](sc,(0,0,1),*v)
        a=run(1,1,13)
        assert a['几何探针数']==1 and a['太阳盘面积抽样']=={'中心线无阻挡':13}
        assert a['几何镜面方向']=={'中心线无阻挡':1}
        assert a['局部光源中心线']=={'中心线无阻挡':2,'中心低于切平面':1}
        sc.block=True
        b=run(9,5,13)
        assert b['太阳盘面积抽样']=={'中心线受阻':585}
        assert b['几何镜面方向']['中心线受阻']==1
        assert b['局部光源中心线']=={'中心线受阻':90,'中心低于切平面':45}
        sc.opaque.visible_shadow=False
        d=run(9,5,13)
        assert d['太阳盘面积抽样']=={'首交点待核':585}
        sc.opaque.visible_camera=False
        f=run(9,5,13)
        assert f['几何探针数']==0 and f['采样分类']=={'材质或可见性待核':45}
        dep.object_instances.append(light('SUN'))
        try:run(9,5,13)
        except ValueError:pass
        else:raise AssertionError
        dep.object_instances.pop()
        try:m['rays'](sc,(1,0,0))
        except ValueError:pass
        else:raise AssertionError
        return True
    finally:
        for k,item in saved.items():
            if item is None:sys.modules.pop(k,None)
            else:sys.modules[k]=item
if __name__=='__main__':test()
