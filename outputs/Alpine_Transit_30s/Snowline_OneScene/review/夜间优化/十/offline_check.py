"""离线接口和材质数值回归。使用独立的最小接口替身，不加载三维应用。"""
import sys
sys.dont_write_bytecode=True
import math
import copy
from types import SimpleNamespace as Box
import patch as m

class Socket:
    def __init__(self,node,name):
        self.node,self.name=node,name
        self.default_value=0.
        self.links=[]
        self.keys=[]
    def keyframe_insert(self,data_path,frame):
        assert data_path=="default_value"
        self.keys.append((frame,self.default_value))
        return True
    @property
    def is_linked(self):
        return bool(self.links)


class Sockets(list):
    def __init__(self,node,names):
        super().__init__(Socket(node,key) for key in names)
    def get(self,name):
        return next((x for x in self if x.name==name),None)
    def __getitem__(self,key):
        if isinstance(key,int):
            return super().__getitem__(key)
        x=self.get(key)
        if x is None:
            raise KeyError(key)
        return x


class Links:
    def new(self,src,dst):
        assert src.node!=None and src in src.node.outputs and dst in dst.node.inputs
        dst.links[:]=[Box(from_node=src.node,from_socket=src)]


class Node:
    def __init__(self,tree,kind):
        self.custom={}
        self.location=(0,0)
        self.type=kind
        self.use_clamp=False
        self.is_active_output=True
        a,b=tree.ins,tree.outs
        input_names,output_names={
            "ShaderNodeMath":("abc",["Value"]),
            "ShaderNodeVectorMath":("abc",["Vector","Value"]),
            "ShaderNodeSeparateXYZ":(["Vector"],"XYZ"),
            "ShaderNodeCombineXYZ":("XYZ",["Vector"]),
            "ShaderNodeTexNoise":(["Vector","Scale","W","Detail","Roughness","Distortion"],["Fac"]),
            "ShaderNodeMixRGB":(["Fac","A","B"],["Color"]),
            "ShaderNodeTexCoord":([],["Object"]),
            "ShaderNodeValue":([],["Value"]),
            "NodeGroupInput":([],a),
            "NodeGroupOutput":(b,[]),
            "ShaderNodeGroup":([k for k,_ in m._INS],[k for k,_ in m._OUTS]),
            "ShaderNodeBump":(["Distance","Strength","Height","Normal"],["Normal"]),
            "BSDF_PRINCIPLED":(["Base Color","Roughness","Metallic","Specular IOR Level","Normal",
                                 "Alpha","Transmission Weight","Emission Strength","Emission Color"],["BSDF"]),
            "OUTPUT_MATERIAL":(["Surface"],[])
        }[kind]
        self.inputs=Sockets(self,input_names)
        self.outputs=Sockets(self,output_names)
        self.type={"ShaderNodeGroup":"GROUP","ShaderNodeBump":"BUMP"}.get(kind,kind)
    def __setitem__(self,k,v):
        self.custom[k]=v
    def get(self,k):
        return self.custom.get(k)


class Nodes(list):
    def new(self,kind):
        q=Node(self.tree,kind)
        self.append(q)
        return q


class Tree:
    def __init__(self):
        self.nodes=Nodes()
        self.nodes.tree=self
        self.links=Links()
        self.ins=[]
        self.outs=[]
        self.interface=self
        self.animation_data=None
        self.users=0
    def new_socket(self,name,in_out,socket_type):
        assert socket_type in ("NodeSocketVector","NodeSocketFloat","NodeSocketColor")
        (self.ins if in_out=="INPUT" else self.outs).append(name)


class Pool(list):
    def new(self,name,kind):
        assert kind=="ShaderNodeTree"
        tree=Tree()
        self.append(tree)
        return tree


class Material:
    def __init__(self,name,profile,normal,pool):
        self.name=name
        self.pool=pool
        self.custom={}
        self.users=0
        self.library=None
        self.animation_data=None
        tree=self.node_tree=Tree()
        n=tree.nodes.new("BSDF_PRINCIPLED")
        n.inputs["Base Color"].default_value=profile[0]
        n.inputs["Roughness"].default_value=profile[1]
        n.inputs["Metallic"].default_value=profile[2]
        n.inputs["Specular IOR Level"].default_value=.5
        n.inputs["Alpha"].default_value=1.
        tree.links.new(n.outputs[0],tree.nodes.new("OUTPUT_MATERIAL").inputs[0])
        if normal:
            tree.links.new(tree.nodes.new("ShaderNodeBump").outputs[0],n.inputs["Normal"])
    def __setitem__(self,k,v):
        self.custom[k]=v
    def get(self,k):
        return self.custom.get(k)
    def copy(self):
        cp=copy.copy(self)
        cp.custom={}
        cp.node_tree=copy.deepcopy(self.node_tree)
        cp.users=0
        self.pool.append(cp)
        return cp


class Slot:
    def __init__(self,mat):
        self.link="DATA"
        self.data=mat
        self._material=None
        self.fail=False
    @property
    def material(self):
        return self.data if self.link=="DATA" else self._material
    @material.setter
    def material(self,x):
        assert self.link=="OBJECT"
        if self.fail and x is not None:
            self.fail=False
            raise RuntimeError()
        if self._material:self._material.users-=1
        self._material=x
        if x:x.users+=1


def fixtures():
    pool=Pool()
    api=Box(data=Box(materials=pool,node_groups=Pool()))
    models={}
    scene=Box(objects=[],unit_settings=Box(scale_length=1.),frame_current=474)
    cameras=[Box(name=t,type="CAMERA",data=Box(type="PERSP",lens=17.8,sensor_width=36.)) for t in m._CAMERAS]
    scene.camera=cameras[1]
    scene.timeline_markers=[Box(frame=241,camera=cameras[1]),Box(frame=1633,camera=cameras[0])]
    for key,(kind,matkey,n,faces,a,b,loc,seed,use) in m._TARGETS.items():
        if matkey not in models:
            color,rough,metal,normal=PROFILES[matkey]
            models[matkey]=Material(matkey,(color,rough,metal),normal,pool)
        slot=Slot(models[matkey])
        obj=Box(type="MESH",hide_render=False,name=key,library=None,override_library=None,
                parent=Box(name=m._ROOT),users_scene=(scene,),material_slots=[slot],
                data=Box(library=None,shape_keys=None,vertices=range(n),polygons=range(faces)),
                animation_data=None,constraints=[],scale=(1.,1.,1.),location=loc,bound_box=[a,b])
        scene.objects.append(obj)
    return scene,api,cameras


def crosscheck():
    scene,api,cams=fixtures()
    for cam,frame,ok in ((1,240,False),(1,241,True),(1,474,True),(1,600,True),(1,601,False),
                         (0,1632,False),(0,1633,True),(0,1868,True),(0,2082,True),(0,2083,False),
                         (0,474,False),(1,1868,False),(1,1,False)):
        scene.camera=cams[cam]
        scene.frame_current=frame
        assert m._active(scene)==ok
        if not ok:assert m.apply(scene)==0 and not m.verify(scene)["匹配"]
    scene.frame_current=474
    scene.camera=Box(name="外景",type="CAMERA",data=cams[1].data)
    assert not m.apply(scene)
    scene.camera=cams[1]
    assert m.verify(scene)["匹配"]==94
    assert m._windows(scene)==((241,600),(1633,2082))
    # 模拟机身、玻璃、字样与原件共用数据材质的情况。
    protected=[]
    for i,o in enumerate(scene.objects[:9]):
        clone=copy.copy(o)
        clone.material_slots=[Slot(o.material_slots[0].data)]
        if i<3:clone.name=("机外","玻璃","字样")[i]
        if i==3:clone.parent=Box(name="外部机体")
        if i==4:clone.users_scene=(scene,object())
        if i==5:clone.hide_render=True
        if i==6:clone.location=(20.,20.,20.)
        if i==7:clone.bound_box=[(1.,2.,3.),(2.,3.,4.)]
        if i==8:clone.material_slots[0].data=scene.objects[-1].material_slots[0].data
        protected.append(clone)
    scene.objects.extend(protected)
    assert m.verify(scene)["匹配"]==94
    orig={id(s.data):(s.data,len(s.data.node_tree.nodes)) for o in scene.objects for s in o.material_slots}
    # 模拟对象槽赋值中断。
    scene.objects[9].material_slots[0].fail=True
    try:
        m._install(scene,api)
    except RuntimeError:
        pass
    else:
        raise AssertionError()
    assert not api.data.materials and not api.data.node_groups
    assert all(o.material_slots[0].link=="DATA" for o in scene.objects)
    assert m._install(scene,api)==94
    assert m.verify(scene)["全部通过"]
    assert m._install(scene,api)==0 and m.apply(scene)==0
    assert len(api.data.materials)==94 and len(api.data.node_groups)==9
    assert all(o.material_slots[0].link=="DATA" for o in protected)
    assert all(len(mat.node_tree.nodes)==n and not mat.custom for mat,n in orig.values())
    for obj in scene.objects[:94]:
        slot=obj.material_slots[0]
        mat=slot.material
        assert mat!=slot.data and mat.node_tree!=slot.data.node_tree
        bump=m._surface(mat).inputs["Normal"].links[0].from_node
        assert bump.inputs["Normal"].is_linked==m._surface(slot.data).inputs["Normal"].is_linked
    scene.camera=cams[0]
    scene.frame_current=1868
    assert m.verify(scene)["独立长版"] and m.verify(scene)["全部通过"]
    assert m._install(scene,api)==0
    for name in ("Alpha","Transmission Weight","Emission Strength"):
        v=next(iter(orig.values()))[0].copy()
        v.node_tree.nodes[0].inputs[name].default_value=.6
        assert m._safe_base(v) is None
    return scene

PROFILES = {'0416bc4d6aa7e8909cf3': ((0.4749999940395355, 0.48069998621940613, 0.4897249937057495, 1.0), 0.49000000953674316, 0.0, True), '05406ba44519af2d470e': ((0.8600000143051147, 0.8529999852180481, 0.8109999895095825, 1.0), 0.4000000059604645, 0.0, False), '6addc7a57503c826561c': ((0.7400000095367432, 0.7480000257492065, 0.7390000224113464, 1.0), 0.38999998569488525, 0.0, False), '906e4db384688e2242dc': ((0.14000000059604645, 0.14168000221252441, 0.14433999359607697, 1.0), 0.7200000286102295, 0.0, True), '05b248117dcecb37e44c': ((0.289000004529953, 0.29246801137924194, 0.29795899987220764, 1.0), 0.49000000953674316, 0.0, True), '25e460c395bedb6f0e47': ((0.23600000143051147, 0.2388319969177246, 0.24331599473953247, 1.0), 0.3499999940395355, 0.27000001072883606, False), 'e096d9aec33617e8a73d': ((0.07800000160932541, 0.07893600314855576, 0.08041799813508987, 1.0), 0.6200000047683716, 0.0, False)}

def evaluate(obj,point,frame):
    """固定的平滑替代噪声只检查接线、量级和局部坐标不变性。"""
    mat=obj.material_slots[0].material
    node=next(n for n in mat.node_tree.nodes if n.type=="GROUP")
    tree=node.node_tree
    output=next(n for n in tree.nodes if n.type=="NodeGroupOutput")
    memo={}
    def read(sock):
        if not sock.links:return sock.default_value
        port=sock.links[0].from_socket
        if port in memo:return memo[port]
        n=port.node
        args=[read(s) for s in n.inputs]
        if n.type=="NodeGroupInput":
            v=node.inputs[port.name].default_value
        elif n.type=="ShaderNodeValue":
            v=0.
            for t,z in port.keys:
                if t<=frame:v=z
        elif n.type=="ShaderNodeTexCoord":
            assert port.name=="Object"
            v=point
        elif n.type=="ShaderNodeCombineXYZ":
            v=tuple(args)
        elif n.type=="ShaderNodeSeparateXYZ":
            v=args[0]["XYZ".index(port.name)]
        elif n.type=="ShaderNodeVectorMath":
            assert n.operation in ("SUBTRACT","MULTIPLY")
            v=tuple((a-b if n.operation=="SUBTRACT" else a*b) for a,b in zip(*args[:2]))
        elif n.type=="ShaderNodeMath":
            a,b=args[:2]
            fun={"ADD":lambda:a+b,"SUBTRACT":lambda:a-b,"MULTIPLY":lambda:a*b,"DIVIDE":lambda:a/b,
                 "MINIMUM":lambda:min(a,b),"MAXIMUM":lambda:max(a,b),"ABSOLUTE":lambda:abs(a),
                 "COSINE":lambda:math.cos(a),"SINE":lambda:math.sin(a),"GREATER_THAN":lambda:float(a>b)}
            v=fun[n.operation]()
            if n.use_clamp:v=max(0.,min(1.,v))
        elif n.type=="ShaderNodeTexNoise":
            xyz,scale,w=args[:3]
            v=.5+.14*math.sin(w+scale*sum(xyz))+.12*math.sin(1.75*w+scale*(xyz[1]*.72-xyz[2]*1.24))
        elif n.type=="ShaderNodeMixRGB":
            t,a,b=args
            v=tuple((1-t)*u+t*z for u,z in zip(a,b))
        else:
            raise AssertionError()
        memo[port]=v
        return v
    return tuple(read(sock) for sock in output.inputs)


def values(scene):
    changed=set()
    spans=[]
    for obj in scene.objects[:94]:
        role,tag,_,_,lo,hi,*_=m._TARGETS[obj.name]
        color,rough,metal,normal=PROFILES[tag]
        neutral=(color,rough,metal,.5,0.)
        zc=tuple((a+b)*.5 for a,b in zip(lo,hi))
        front=(lo[0],zc[1],zc[2])
        for f in (1,240,601,1632,2083):
            assert evaluate(obj,front,f)==neutral
        assert evaluate(obj,front,241)==evaluate(obj,front,474)==evaluate(obj,front,600)
        assert evaluate(obj,front,1633)==evaluate(obj,front,2082)==evaluate(obj,front,474)
        if role=="key":spans.append(evaluate(obj,front,474)[1]-rough)
        positions=[front,(lo[0],hi[1],zc[2]),(lo[0],zc[1],hi[2]),lo,hi]
        if role=="curve":positions.append(tuple(q+d for q,d in zip(zc,(-.026,.04,.091))))
        if role=="liner":positions.append(tuple(q+d for q,d in zip(zc,(-.047,.403,-.163))))
        for pos in positions:
            result=evaluate(obj,pos,474)
            c,r,mt,sp,h=result
            assert all(0.<=u<=1. for u in c) and .22<=r<=.87 and 0.<=mt<.86 and 0.<=sp<=1.
            assert max(abs(u-v) for u,v in zip(c,color))<.09 and abs(h)<1.
            if role not in ("metal","rim","plate","curve"):assert mt==metal
            if result!=neutral:changed.add(role)
    assert max(spans)-min(spans)>.025 and max(spans)<0
    assert changed=={r[0] for r in m._TARGETS.values()}


def run():
    old=m._token
    try:
        # 替身只使用摘要作名称，实物名称由工程复核另行检查。
        m._token=lambda x:x
        scene=crosscheck()
        values(scene)
    finally:
        m._token=old

if __name__=="__main__":
    try:
        run()
        print("离线接口、材质、时段与隔离检查通过")
    except Exception:
        print("离线检查未通过")
        sys.exit(1)
