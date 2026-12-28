"""纯内存接口测试。测试替身不具备场景求值或渲染功能。"""
import sys,runpy,types,copy,math
from pathlib import Path
from types import SimpleNamespace as NS
P=NS(**runpy.run_path(str(Path(__file__).with_name('patch.py'))))
def check(ok):
    if not ok:raise AssertionError("接口测试失败")
class Item:
    def __init__(self,**options):
        self.props={}
        self.users=0
        self.__dict__.update(options)
    def as_pointer(self):return id(self)
    def get(self,k):return self.props.get(k)
    def __getitem__(self,k):return self.props[k]
    def __setitem__(self,k,v):self.props[k]=v
class DB(list):
    def __init__(self,f=None):super().__init__();self.f=f
    def new(self,*args):
        x=self.f(*args);self.append(x);return x
    def get(self,name):return next((x for x in self if x.name==name),None)
    def __contains__(self,v):return self.get(v) is not None if isinstance(v,str) else list.__contains__(self,v)
class Cam(Item):
    def __init__(self,name,data):
        super().__init__(name=name,data=data,parent=None,constraints=[],animation_data=None)
        self.tracks={}
    def keyframe_insert(self,data_path,frame):
        if self.animation_data is None:
            bag=NS(fcurves=[])
            self.animation_data=NS(action=api.data.actions.new())
            self.animation_data.action.layers=[NS(strips=[NS(channelbags=[bag])])]
            self.bag=bag
        values=getattr(self,data_path)
        for idx,v in enumerate(values):
            if (data_path,idx) not in self.tracks:
                c=NS(data_path=data_path,array_index=idx,keyframe_points=[],update=lambda:None)
                self.tracks[(data_path,idx)]=c
                self.bag.fcurves.append(c)
            self.tracks[(data_path,idx)].keyframe_points.append(NS(co=(frame,v),interpolation='BEZIER'))
        if fail_on_insert and frame>195:raise RuntimeError("模拟中断")
        return True
class Scene(Item):
    def copy(self):
        s=copy.copy(self)
        s.props=self.props.copy()
        s.collection=Item(objects=NS(link=lambda obj:s.objects.update({obj.name:obj})))
        s.objects=self.objects.copy()
        s.render=copy.deepcopy(self.render)
        s.timeline_markers=[copy.copy(m) for m in self.timeline_markers]
        api.data.scenes.append(s)
        return s
    def frame_set(self,frame,subframe=0.):
        self.frame_current=frame;self.frame_subframe=subframe
        self.camera=max((m for m in self.timeline_markers if m.frame<=frame and m.camera),key=lambda m:m.frame).camera
        if not isinstance(self.camera,Cam):return
        for key,n in [('location',3),('rotation_quaternion',4)]:
            values=[]
            for i in range(n):
                pts=self.camera.tracks[(key,i)].keyframe_points
                hit=min(pts,key=lambda p:abs(p.co[0]-(frame+subframe)))
                check(abs(hit.co[0]-frame-subframe)<1e-7)
                values.append(hit.co[1])
            setattr(self.camera,key,tuple(values))
def source():
    objs={k:Item(type='MESH') for k in P.ANCHORS}
    mk=[]
    for i,f in enumerate([1,181,241,601]):
        c=Item(name=(P.CAMERAS+('其余镜头',))[i],data=Item(type='PERSP',lens=48.,sensor_width=36.,shift_x=0.,shift_y=0.))
        mk.append(Item(frame=f,camera=c))
    return Scene(name='临时测试',collection=Item(),objects=objs,timeline_markers=mk,
                 camera=mk[-1].camera,frame_start=1,frame_end=2082,frame_current=1868,frame_subframe=0.,
                 render=Item(fps=30,fps_base=1,resolution_x=1024,resolution_y=576,use_sequencer=True))
def snapshot(s):
    return (s.frame_start,s.frame_end,s.frame_current,s.frame_subframe,s.camera,
            tuple((m.frame,m.camera,m.camera.data.lens) for m in s.timeline_markers),
            tuple(s.objects),s.render.resolution_x,s.render.resolution_y,s.render.use_sequencer,tuple(s.props))
def must_fail(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("缺少保护")
def test():
    global api,fail_on_insert
    check('bpy' not in sys.modules)
    fail_on_insert=False
    data=NS(scenes=DB(),objects=DB(Cam),actions=DB(Item),cameras=DB(lambda name:Item(name=name,dof=NS(use_dof=True),animation_data=None)))
    wins=[]
    api=NS(data=data,context=NS(window_manager=NS(windows=wins)))
    sys.modules['bpy']=api
    try:
        s=source();data.scenes.append(s)
        snap=snapshot(s)
        must_fail(lambda:P.seek(s,1))
        for bad in ('missing','mark','lens','anchor','fps','duplicate'):
            x=source()
            if bad=='missing':x.timeline_markers.pop(1)
            if bad=='mark':x.timeline_markers[1].frame=182
            if bad=='lens':x.timeline_markers[1].camera.data.lens=35
            if bad=='anchor':x.objects.pop(P.ANCHORS[0])
            if bad=='fps':x.render.fps=24
            if bad=='duplicate':x.timeline_markers.append(copy.copy(x.timeline_markers[1]))
            must_fail(lambda:P.apply(x))
        check(len(data.scenes)==1 and not data.objects and not data.actions and not data.cameras)
        fail_on_insert=True
        try:P.apply(s)
        except RuntimeError:pass
        else:raise AssertionError('未模拟异常')
        fail_on_insert=False
        check(len(data.scenes)==1 and not data.objects and not data.actions and not data.cameras)
        c=P.apply(s)
        check(c is P.apply(s) and c is P.apply(c) and c is not s and P.verify(s))
        check(len(data.scenes)==2 and len(data.objects)==len(data.actions)==len(data.cameras)==1)
        check(snapshot(s)==snap)
        cam=P.seek(c,1)
        check(len(cam.tracks)==7)
        for tr in cam.tracks.values():
            check(len(tr.keyframe_points)==120 and all(pt.interpolation=='LINEAR' for pt in tr.keyframe_points))
        for local in range(1,121):
            P.seek(c,local)
            check(math.dist(cam.location,P.sample(local)['location'])<1e-8)
        check(P.check_samples(s)<1e-8)
        c.frame_set(180);check(c.camera is s.timeline_markers[0].camera)
        c.frame_set(241);check(c.camera is s.timeline_markers[2].camera)
        must_fail(lambda:P.seek(c,121))
        wins.append(NS(scene=c))
        must_fail(lambda:P.revert(s))
        wins.clear()
        check(P.revert(s) and not P.revert(s))
        check(snapshot(s)==snap and len(data.scenes)==1)
        check(not data.objects and not data.cameras and not data.actions)
    finally:sys.modules.pop('bpy',None)
    return True
if __name__=='__main__':
    test()
    print('接口替身测试通过，尚未进行实机验证。')
