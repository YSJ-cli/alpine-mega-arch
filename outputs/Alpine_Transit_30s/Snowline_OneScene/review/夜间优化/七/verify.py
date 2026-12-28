"""专项七的离线测试。只读工程，不载入三维应用，不生成图像或写入工程。"""
import sys
sys.dont_write_bytecode = True
from types import SimpleNamespace as Obj
from math import hypot, acos, degrees, cos, radians, sin, sqrt, isclose


def load():
    global e,p
    import 工程读取 as e
    import patch as p


class Pin:
    def __init__(self,n,value=None):
        self.node=n
        self.default_value=value
        self.links=[]
        self.control=None

    @property
    def is_linked(self):
        return bool(self.links)

    def driver_add(self,key):
        assert key=='default_value' and not self.control
        self.control=Obj(driver=Obj())
        return self.control


class Node:
    def __init__(self,kind,inputs,nout):
        self.bl_idname=kind
        self.inputs=[Pin(self,v) for v in inputs]
        self.outputs=[Pin(self) for _ in range(nout)]
        self.location=(0,0)
        self.mute=False
        self.is_active_output=True


class Links(list):
    def new(self,a,b):
        assert a in a.node.outputs and b in b.node.inputs and not b.links
        q=Obj(from_socket=a,from_node=a.node,to_socket=b,to_node=b.node)
        a.links.append(q)
        b.links.append(q)
        self.append(q)

    def remove(self,q):
        q.from_socket.links.remove(q)
        q.to_socket.links.remove(q)
        super().remove(q)


class Nodes(list):
    def new(self,kind):
        ni,no={'ShaderNodeValue':(0,1),'ShaderNodeMapRange':(6,2),
               'ShaderNodeSeparateXYZ':(1,3),'ShaderNodeMath':(3,1)}[kind]
        n=Node(kind,[None]*ni,no)
        self.append(n)
        return n


def offline_tree():
    # 只模拟补丁使用的节点和接口。所有源节点、数值及连线均由工程只读取得。
    t=Obj(nodes=Nodes(),links=Links(),animation_data=None)
    for i,q in enumerate(e.ns):
        n=Node(e.b.val(q,'idname'),[e.default(x) for x in e.ins[i]],len(e.outs[i]))
        n.mute=bool(e.b.val(q,'flag') & 512)
        n.sequence=i
        if e.out(i)=='Math':
            n.operation={0:'ADD',1:'SUBTRACT',2:'MULTIPLY',3:'DIVIDE',10:'POWER'}.get(e.op(i))
        if e.out(i)=='MixRGB':
            n.blend_type={0:'MIX',1:'ADD',2:'MULTIPLY'}.get(e.op(i))
        if e.out(i)=='VectorMath':
            n.operation={0:'ADD',1:'SUBTRACT',2:'MULTIPLY',3:'DIVIDE',7:'DOT_PRODUCT'}.get(e.op(i))
        t.nodes.append(n)
    for (i,j),(a,b) in e.links.items():
        t.links.new(t.nodes[a].outputs[b],t.nodes[i].inputs[j])
    return t


class World(dict):
    library=None
    users=0
    def __init__(self):
        super().__init__()
        self.node_tree=offline_tree()
    def copy(self):
        return World()
    def __bool__(self):
        return True
    def __eq__(self,w):
        return self is w
    def __ne__(self,w):
        return self is not w


def scene(sun):
    cam=Obj(type='CAMERA',data=Obj(type='PERSP',sensor_fit='HORIZONTAL',sensor_width=36.,
             lens=20.,shift_x=0.,shift_y=0.))
    lamp=Obj(type='LIGHT',data=Obj(type='SUN'),hide_render=False,
             matrix_world=[[0.,0.,a] for a in sun])
    return Obj(camera=cam,frame_current=640,objects=[cam,lamp],
               timeline_markers=[Obj(frame=601,camera=cam),Obj(frame=691,camera=object())],
               render=Obj(resolution_x=1024,resolution_y=576,pixel_aspect_x=1.,pixel_aspect_y=1.),
               world=World())


def before(t):
    return {(q.to_node.sequence,q.to_node.inputs.index(q.to_socket)):
            (q.from_node.sequence,q.from_node.outputs.index(q.from_socket)) for q in t.links
            if hasattr(q.from_node,'sequence') and hasattr(q.to_node,'sequence')}


def e_only_camera():
    def ancestors(k):
        s={k}
        for (dst,slot),(src,i) in e.links.items():
            if dst==k:
                s.update(ancestors(src))
        return s
    return ancestors(29)-ancestors(28)


def confirm_graph(sun):
    s=scene(sun)
    orig=s.world
    assert before(orig.node_tree)==e.links
    for f in (1,600,691,1393,1498,1578,2082):
        s.frame_current=f
        assert p.apply(s) is False and s.world is orig
    s.frame_current=640
    cam=s.camera
    s.camera=object()
    assert not p.apply(s)
    s.camera=cam
    for obj,key,bad in ((cam.data,'lens',24.),(s,'timeline_markers',[]),
                        (s.objects[1],'matrix_world',[[0,0,k] for k in (0,1,0)]),
                        (orig.node_tree.nodes[124],'operation','MULTIPLY'),
                        (orig.node_tree.nodes[39],'mute',True),
                        (orig.node_tree.nodes[34],'mute',True),
                        (s.render,'resolution_y',768)):
        old=getattr(obj,key)
        setattr(obj,key,bad)
        assert p.apply(s) is False and s.world is orig
        setattr(obj,key,old)
    assert p.apply(s) is True
    w=s.world
    assert w is not orig and w[p.BACKUP] is orig
    assert not p.apply(s) and s.world is w
    assert before(orig.node_tree)==e.links
    t=w.node_tree
    changed=set(e.links)-set(before(t))
    assert changed=={(k,0) for k in [39,59,97,103,158]}
    for key in changed:
        io=t.nodes[key[0]].inputs[key[1]]
        mod=p.source(io).node
        assert mod.operation=='MULTIPLY'
        a,b=e.links[key]
        assert p.source(mod.inputs[0]) is t.nodes[a].outputs[b]
    for dest,src in before(t).items():
        assert e.links[dest]==src
    # 改接只触及相机支路。光照、云密度和物理天空本体仍使用原线。
    assert all(i in e_only_camera() for i,j in changed)
    assert len(t.nodes)-len(e.ns)==14
    assert len(t.links)-len(e.links)==20
    w.users=1
    assert p.rollback(s) and s.world is orig and not p.rollback(s)
    assert before(s.world.node_tree)==e.links
    return t


def compile_factor(t,i):
    """只求新插入的标量权重，不求云噪声，不模拟像素或渲染器。"""
    def build(pin):
        node=pin.node
        kind=node.bl_idname
        def field(k):
            q=node.inputs[k]
            if q.links:
                return build(p.source(q))
            return lambda d,alt,f:q.default_value
        if kind=='ShaderNodeValue':
            assert pin.default_value==0.
            driver=pin.control.driver
            assert driver.type=='SCRIPTED'
            assert driver.expression=="1.0 if 600.5 <= frame < 690.5 else 0.0"
            return lambda d,alt,f: float(600.5<=f<690.5)
        if kind=='ShaderNodeSeparateXYZ':
            assert p.source(node.inputs[0]) is t.nodes[2].outputs[0]
            assert pin is node.outputs[2]
            return lambda d,alt,f:alt
        if kind=='ShaderNodeVectorMath':
            assert pin is t.nodes[124].outputs[1]
            return lambda d,alt,f:d
        if kind=='ShaderNodeMapRange':
            assert node.clamp and node.data_type=='FLOAT' and node.interpolation_type=='SMOOTHERSTEP'
            assert pin is node.outputs[0]
            read=field(0)
            lo,hi,a,b=[q.default_value for q in node.inputs[1:5]]
            assert lo<hi
            def curve(d,alt,f):
                t=min(1.,max(0.,(read(d,alt,f)-lo)/(hi-lo)))
                return a+(b-a)*t*t*t*(t*(t*6.-15.)+10.)
            return curve
        assert kind=='ShaderNodeMath' and node.operation in ('MULTIPLY','SUBTRACT')
        left,right=field(0),field(1)
        if node.operation=='MULTIPLY':
            return lambda d,alt,f:left(d,alt,f)*right(d,alt,f)
        return lambda d,alt,f:left(d,alt,f)-right(d,alt,f)
    scale=p.predecessor(t.nodes[i])
    return build(p.source(scale.inputs[1]))


def on_screen(proj):
    x,y,depth,_=proj
    return depth>0 and max(abs(x),abs(y))<=1.


def run():
    assert __debug__
    load()
    third,ninth,sun=e.inspect()
    assert [r[0] for r in third]==list(range(601,691))
    assert [r[0] for r in ninth]==list(range(1393,1579))
    assert all(r[5]==20 for r in third)
    assert p.near(sun,p.SUN)
    error=e.measured({r[0]:r for r in third+ninth})
    t=confirm_graph(sun)
    assert e.b.val(e.ns[153],'custom2')==1
    axis=e.default(e.ins[124][1])[:3]
    assert p.near(sun,axis)
    old=[compile_factor(t,i) for i in [39,59,97,103]]
    main=compile_factor(t,158)
    for d in (0.,.8,.95,.98,1.):
        for z in (-.1,0.,.01,.1,1.):
            assert all(isclose(fn(d,z,640),old[0](d,z,640)) for fn in old)
    for f in [0,600,600.49,690.5,691,1393,1498,1578,2082]:
        for fn in old+[main]:
            assert fn(.9,.3,f)==1.
    for f in [600.5,601,640,690,690.49]:
        assert old[0](.9,.3,f)==0. and isclose(main(.9,.3,f),.12)
    for fn in old+[main]:
        for angle in (0,3,7,10,13,17,20,35,70,120):
            d=cos(radians(angle))
            assert fn(d,-.2,650)==1. and fn(d,0.,650)==1.
            if angle<=7:
                assert fn(d,.2,650)==1.
            if angle>=20:
                assert isclose(fn(d,.2,650),.12 if fn is main else 0.,abs_tol=1e-12)
        profile=[fn(cos(radians(k/100)),.2,650) for k in range(4001)]
        assert all(-1e-12<=b<=a+1e-12 and a<=1+1e-12 for a,b in zip(profile,profile[1:]))
        assert max(abs(a-b) for a,b in zip(profile,profile[1:]))<.002
    hits=[r[0] for r in third if on_screen(e.project(r,sun))]
    assert hits==list(range(646,680))
    assert all(on_screen(e.project(r,sun)) for r in ninth)
    offsets=[degrees(acos(e.dot(sun,e.direction(i)))) for i in (34,41,79)]
    # 在转镜画幅中抽查世界方向，统计主宽角加色在色调映射前的红蓝差贡献。
    total=far=near=horizon=0
    before_sum=after_sum=0.
    lo=e.default(e.ins[152][1])
    slope=e.default(e.ins[153][1])
    exponent=e.default(e.ins[154][1])
    tint=e.default(e.ins[158][2])
    visible_weight=(1.-e.default(e.ins[163][0]))*(tint[0]-tint[2])
    assert (e.op(152),e.op(153),e.op(154))==(1,2,10)
    assert e.links[158,0]==(154,0) and e.links[162,1]==(158,0)
    for row in third:
        f=row[0]
        for ix in range(-12,13):
            for iy in range(-7,8):
                v=e.ray(row,ix/12,iy/7)
                d=e.dot(v,axis)
                z=v[2]
                m=main(d,z,f)
                a=old[0](d,z,f)
                total+=1
                assert -1e-10<=a<=m+1e-10<=1.000000001
                if z<=0:
                    horizon+=1
                    assert m==a==1.
                if d>=cos(radians(7)):
                    near+=1
                    assert m==a==1.
                if z>=sin(radians(4)) and d<=cos(radians(20)) and d>lo:
                    value=visible_weight*min(1,max(0,(d-lo)*slope))**exponent
                    before_sum+=value
                    after_sum+=m*value
                    far+=1
                    assert abs(a)<1e-10
    assert near>0 and far>0 and horizon>0 and before_sum>0
    assert abs(after_sum/before_sum-.12)<1e-9
    # 取偏离真太阳十五度方位角的固定世界方向，在每帧投影后再逆投影。
    v=[cos(radians(10))*cos(radians(30)),cos(radians(10))*sin(radians(30)),sin(radians(10))]
    tracked=[]
    sub_track=[]
    between=[]
    for left,right in zip(third,third[1:]):
        for a in (.25,.50,.75):
            row=[(1.-a)*x+a*y for x,y in zip(left,right)]
            assert hypot(*row[1:-1])>.9
            between.append(row)
    assert len(between)==267
    for row in third+between:
        x,y,z,angle=e.project(row,v)
        if z>0 and max(abs(x),abs(y))<=1.:
            back=e.ray(row,x,y)
            assert max(abs(a-b) for a,b in zip(v,back))<1e-9
            seq=tracked if row[0]==int(row[0]) else sub_track
            seq.append(((x+1)/2,(y+1)/2,main(e.dot(back,axis),back[2],row[0])))
    travel=max(hypot(x-a,y-b) for x,y,_ in tracked for a,b,_ in tracked)
    assert len(sub_track)>0
    values=[t[2] for t in tracked+sub_track]
    assert .12<min(values)<1. and max(values)-min(values)<1e-9 and travel>.15
    return dict(poses=len(third)+len(ninth),error=error,visible=len(hits),offsets=offsets,
                total=total,far=far,core=near,horizon=horizon,reduction=1-after_sum/before_sum,
                interpolated=len(between),subtrack=len(sub_track),track=len(tracked),travel=travel,drift=max(values)-min(values),
                original=len(e.ns),modified=len(t.nodes),links=len(t.links))


if __name__=='__main__':
    try:
        result=run()
    except Exception:
        print('离线检查未通过，请核对工程版本、解释器和输入结构。未改动原工程。')
        raise SystemExit(1) from None
    print('离线检查通过。相机采样%d帧，方向抽查%d次，固定方向可见%d帧。画面未验收。'
          %(result['poses'],result['total'],result['track']))
