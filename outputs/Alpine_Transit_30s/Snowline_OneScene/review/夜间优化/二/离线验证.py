"""用只读工作场景、镜头表及动画做离线几何核验，不生成画面。"""
import json, math, struct, sys
from pathlib import Path
from types import SimpleNamespace as Obj
from 只读核验 import source,extract,mesh_data
import patch
from patch import FIRST,LAST,require,close,is_fill,panel_index,isolated

root=Path(__file__).resolve().parents[3]
def info_rows(value):
    if isinstance(value,dict):
        yield value
        for v in value.values():
            yield from info_rows(v)
    elif isinstance(value,list):
        for v in value:
            yield from info_rows(v)

def shot_camera(objects,names):
    selected=set()
    for p in root.glob('*/*.json'):
        if p.stat().st_size>100000:
            continue
        t=p.read_text('utf-8-sig',errors='ignore')
        if not all(str(n) in t for n in (FIRST,LAST,1249)):
            continue
        for row in info_rows(json.loads(t)):
            if all(n in row.values() for n in (FIRST,LAST,1249)):
                selected.update(o for o in objects if names(o) in row.values())
    require(len(selected)==1,'镜头表与场景不一致')
    return next(iter(selected))

def audit():
    file=source(root)
    stat=file.stat()
    d=extract(file,[-1,72,73,74,36,37,58,28,33,35,27,52,150,473,468,466,
                    470,475,480,103,104,477,474,673,476,503,505,522])
    require(all(d.order[i]==t for i,t in [(701,'Object'),(322,'Mesh'),(52,'FCurve'),(468,'bNode'),(150,'BezTriple'),(74,'Attribute')]),'场景结构发生变化')
    g=d.get
    obs=d.by['Object']
    lamps=[o for o in obs if g(o,'type')==10]
    cam=shot_camera([o for o in obs if g(o,'type')==11],d.name)
    sc=d.by['Scene'][0]
    def data(o):return g(o,'data')
    def size(o):return (g(data(o),'area_size'),g(data(o),'area_sizey'))
    fills=[o for o in lamps if g(o,'parent') and g(data(o),'type')==4
           and g(data(o),'area_shape')==1 and is_fill(g(o,'loc'),g(o,'rot'),size(o))]
    require(len(fills)==1,'随车面光数量不符')
    road=fills[0]
    car=g(road,'parent')
    attached=[o for o in lamps if g(o,'parent')==car]
    require(len(attached)==2 and all(g(data(o),'type')==4 for o in attached),'车辆挂灯条件改变')
    cab=next(o for o in attached if o!=road)
    require(close(g(cab,'loc'),(7.69,-1.99,4.81)),'驾驶室灯位已变更')
    require(not g(road,'light_linking') and not g(road,'restrictflag')&4,'原始灯具关联或可见性需复核')
    require(not any(g(data(o),'type')==2 for o in lamps),'场内出现聚光灯')
    def ptr(addr):
     if not addr or not addr in d.r:return []
     data=d.r[addr][2]
     return list(struct.unpack('<'+'Q'*(len(data)//8),data))
    def relate(o):
     return [a for a in ptr(g(g(o,'data'),'mat'))+ptr(g(o,'mat')) if a in d.by['Material']]
    def field(t,sub):
     return next((k for k,v in d.info[t].items() if v[1]==sub and v[-1]),'')
    def pointer_array(o,sub):
     return ptr(g(o,field(d.order[d.r[o][0]],sub)))
    def curves(o):
     ad=g(o,'adt')
     if not ad:return []
     a=g(ad,'action')
     if not a:return []
     result=[]
     for z in pointer_array(a,d.order[36]):
      for b in pointer_array(z,d.order[37]):
       if g(b,'slot_handle')!=g(ad,'slot_handle'):continue
       for f in pointer_array(b,'FCurve'):
        path=d.r[g(f,'rna_path')][2].split(b'\0')[0].decode('ascii','ignore')
        result.append((path,g(f,'array_index'),f))
     return result
    def triples(f):
     b=g(f,'bezt');n=g(f,'totvert')
     if not b or b not in d.r:return []
     sz=len(d.r[b][2])//n
     return [(g(b,'vec',at=i*sz),g(b,'ipo',at=i*sz)) for i in range(n)]
    def matnodes(a):
     return list(d.chain(g(a,'nodetree') or g(a,'compositing_node_group'),'nodes'))
    def sockets(n,k='inputs'):return list(d.chain(n,k))
    def socket(s):return g(g(s,'default_value'),'value')
    def ids(a):return [(g(n,'idname'),n) for n in matnodes(a)]
    def off(t,i):
     return next(k for k,v in d.info[t].items() if v[0]==i)
    def xyz(o):return g(o,off('Object',768))
    def attributes(m):
     p=off('Mesh',456)+'.'
     attr=g(m,p+off(d.order[75],0))
     if not attr:return
     for i in range(d.r[attr][1]):
      a=24*i
      nk=g(attr,'name',at=a)
      if nk not in d.r:continue
      nm=d.r[nk][2].split(b'\0')[0].decode('utf-8','replace')
      data=struct.unpack_from('<Q',d.r[attr][2],a+16)[0]
      if data in d.r:data=struct.unpack_from('<Q',d.r[data][2],0)[0]
      yield nm,data
    def verts(m):
     attr=dict(attributes(m))
     buf=d.r.get(attr.get('position'),(0,0,b''))[2]
     return list(struct.iter_unpack('<fff',buf))


    def values(o,path,index):
        fs=[f for k,i,f in curves(o) if k==path and i==index]
        require(len(fs)==1,'缺少运动通道')
        keyed={int(round(v[3])):v[4] for v,ipo in triples(fs[0]) if FIRST<=v[3]<=LAST and ipo==1}
        require(set(keyed)==set(range(FIRST,LAST+1)),'镜内逐帧线性键不完整')
        return keyed
    def pos(frame):
        return tuple(ch[frame] for ch in camera)
    require(len(curves(car))==1 and not g(car,'parent') and close(g(car,'rot'),(0,0,0)),'车体运动已变更')
    truck=values(car,'location',0)
    camera=[values(cam,'location',i) for i in range(3)]
    quat=[values(cam,'rotation_quaternion',i) for i in range(4)]
    lens=g(data(cam),'lens')
    require(abs(g(data(cam),'sensor_x')-36)<1e-4 and abs(g(sc,'unit.scale_length')-1)<1e-5,'镜头尺寸或单位变化')
    require(g(sc,'r.xsch')*9==g(sc,'r.ysch')*16,'画幅变化')
    for path,expected in [('lens',16.9),('shift_x',0),('shift_y',0)]:
        keys=values(data(cam),path,0)
        require(all(abs(v-expected)<1e-4 for v in keys.values()),'焦距或镜头偏移已变化')
    require(abs(lens-16.9)<0.03 and close(pos(1249),(-476.2572,-25.3487,104.5827)) and abs(truck[1249]+482.3133)<0.002,'机位基准偏离')
    require(not g(cam,'parent') and not g(cam,'constraints.first'),'机位存在新约束')
    for o in attached:
        require(not g(o,'adt') and not g(data(o),'adt') and not g(o,'constraints.first'),'随车灯被动画控制')
        require(set(t for t,n in ids(data(o)))=={'ShaderNodeEmission','ShaderNodeOutputLight'},'灯节点出现投影或额外调制')
        require(not g(g(data(o),'nodetree'),'adt'),'灯节点含动画')
        require(close(g(o,'parentinv'),(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1)) and close(xyz(o),(1,1,1)),'灯的局部变换不符')
    parts=[o for o in obs if g(o,'parent')==car and g(o,'type')==1 and g(data(o),off('Mesh',432)) in (8,16,64,880)]
    mods={g(o,'modifiers.first'):None for o in parts if g(o,'modifiers.first')}
    groups=mesh_data(file,[data(o) for o in parts],mods)
    points={}
    for o in parts:
        saved=d.r
        try:
            mesh=data(o)
            d.r=groups[mesh]
            p=verts(mesh)
        finally:
            d.r=saved
        require(len(p)==g(data(o),off('Mesh',432)),'局部顶点数不符')
        points[o]=p
    chosen=[o for o in parts if panel_index(points[o]) is not None]
    require(len(chosen)==4 and len({panel_index(points[o]) for o in chosen})==4,'未能唯一确认四块车侧几何')
    active_materials=set()
    slot_count=coated=0
    for o in chosen:
        require(not g(o,'adt') and not g(o,'constraints.first') and not g(o,'restrictflag')&4,'车侧可见性或运动需复核')
        require(close(g(o,'parentinv'),(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1)),'侧面局部坐标异常')
        q=g(o,'modifiers.first')
        visited=[]
        while q:
            require(q not in visited and mods.get(q) is not None,'修改器链不完整')
            visited.append(q)
            typ,q=mods[q]
            require(d.order[typ] in ('BevelModifierData','WeightedNormalModifierData'),'存在额外修改器')
        require(visited and visited[-1]==g(o,'modifiers.last'),'修改器尾端不符')
        # 末件混用网格材质和物体级材质，按每面索引与绑定标志核对。
        mesh=data(o)
        saved=d.r
        try:
            d.r=groups[mesh]
            ma=dict(attributes(mesh)).get('material_index')
            require(ma in d.r,'未找到面材质索引')
            slots=[v[0] for v in struct.iter_unpack('<i',d.r[ma][2])]
            require(len(slots)==g(mesh,off('Mesh',440)),'面材质索引不完整')
        finally:
            d.r=saved
        flags=d.r[g(o,'matbits')][2]
        require(set(slots)==set(range(g(o,'totcol'))),'材质槽映射已变化')
        for index in set(slots):
            a=ptr(g(o if flags[index] else mesh,'mat'))[index]
            require(a in d.by['Material'],'材质绑定为空')
            active_materials.add(a)
            slot_count+=1
            require(not g(a,'adt') and not g(g(a,'nodetree'),'adt'),'材质含动画')
            nodes=ids(a)
            require(not any(t in ('ShaderNodeEmission','ShaderNodeTexImage','ShaderNodeTexEnvironment','ShaderNodeTexIES','ShaderNodeTexGradient','ShaderNodeCameraData','ShaderNodeGroup') for t,n in nodes),'材质需要复核')
            main=[n for t,n in nodes if t=='ShaderNodeBsdfPrincipled']
            require(len(main)==1,'着色器已变化')
            ins={g(s,'name'):s for s in sockets(main[0])}
            require(socket(ins['Emission Strength'])==0 and not g(ins['Emission Strength'],'link') and not g(ins['Emission Color'],'link'),'存在自发光')
            require(g(ins['Roughness'],'link'),'粗糙度输入需复核')
            if g(ins['Coat Weight'],'link'):coated+=1
            links=list(d.chain(g(a,'nodetree'),'links'))
            for kind,n in nodes:
                if kind=='ShaderNodeTexCoord':
                    require(all(j==3 for j,s in enumerate(sockets(n,'outputs')) if any(g(l,'fromsock')==s for l in links)),'非物体坐标输入需核实')
    require(len(active_materials)==3 and slot_count==5 and coated==4,'材质网络数量改变')
    comp=matnodes(sc)
    require(len(comp)==32 and 'EllipseMask' in g(comp[18],'idname'),'合成网络已变更')
    mask=sockets(comp[18])
    require(close(socket(mask[3])[:2],(0.5,0.5)) and close(socket(mask[4])[:2],(1.16,0.6525)),'合成遮罩已变')
    require(not any(g(s,'link') for s in mask) and close([socket(s) for s in sockets(comp[20])[1:3]],(.072,.928)),'遮罩衰减已变')
    require(g(g(comp[21],'storage'),'blend_type')==2,'遮罩非乘法混合')
    print('已核实车侧四件、随车面光两盏、无聚光灯、车侧无自发光和投影贴图')
    print('合成椭圆为全幅边缘衰减，保留辉光、合成和冷色材质')
    require(file.stat().st_size==stat.st_size and file.stat().st_mtime_ns==stat.st_mtime_ns,'读取期间工作场景发生变化')
    # 所有量都先转换到车体局部空间。矩形灯取样，不预测像素亮度。
    def dot(a,b):return sum(x*y for x,y in zip(a,b))
    def sub(a,b):return tuple(x-y for x,y in zip(a,b))
    def beam(o):
        x,y,z=g(o,'rot')
        require(abs(y)<1e-5,'需重算灯坐标系')
        cx,sx,cz,sz=math.cos(x),math.sin(x),math.cos(z),math.sin(z)
        u=(cz,sz,0)
        v=(-sz*cx,cz*cx,sx)
        n=(-sz*sx,cz*sx,-cx)
        center=g(o,'loc')
        w,h=size(o)
        return n,[tuple(c+xx*w*(i/32-.5)+yy*h*(j/8-.5)
                        for c,xx,yy in zip(center,u,v)) for i in range(33) for j in range(9)]
    panel=next(o for o in chosen if panel_index(points[o])==0)
    lo=tuple(map(min,zip(*points[panel])))
    hi=tuple(map(max,zip(*points[panel])))
    side=lo[1]
    def in_panel(p):
        return lo[0]<=p[0]<=hi[0] and lo[2]<=p[2]<=hi[2]
    def bounce(eye,lamp):
        # 以侧板平面镜像灯具，视点到虚像的交点即理想镜面落点。
        t=(side-eye[1])/(2*side-lamp[1]-eye[1])
        return (eye[0]+t*(lamp[0]-eye[0]),side,eye[2]+t*(lamp[2]-eye[2]))
    def illumination(o):
        normal,samples=beam(o)
        dataid=data(o)
        e=g(dataid,'energy_new')
        rgb=[g(dataid,c) for c in 'rgb']
        intensity=e*dot(rgb,(.2126,.7152,.0722))
        def at(p):
            total=0.
            for lamp in samples:
                ray=sub(p,lamp)
                total+=max(0,dot(ray,normal))*max(0,ray[1])/dot(ray,ray)**2
            return intensity*total/len(samples)
        # 同一侧面上的均匀网格，仅比较无阴影直照几何权重。
        return [at((lo[0]+(hi[0]-lo[0])*i/24,side,lo[2]+(hi[2]-lo[2])*j/8))
                for i in range(25) for j in range(9)]
    light_a=illumination(road)
    light_b=illumination(cab)
    ratio=sum(light_a)/(sum(light_a)+sum(light_b))
    require(ratio>.5,'随车补光主因需复核')
    eye_by_frame={}
    for f in range(FIRST,LAST+1):
        eye_by_frame[f]=sub(pos(f),(truck[f],*g(car,'loc')[1:]))
    def visible(p,eye,f):
        w,x,y,z=[a[f] for a in quat]
        right=(1-2*(y*y+z*z),2*(x*y+w*z),2*(x*z-w*y))
        up=(2*(x*y-w*z),1-2*(x*x+z*z),2*(y*z+w*x))
        back=(2*(x*z+w*y),2*(y*z-w*x),1-2*(x*x+y*y))
        delta=sub(p,eye)
        depth=-dot(back,delta)
        return depth>0 and abs(dot(right,delta))*lens<18*depth and abs(dot(up,delta))*lens<18*depth*9/16
    def analyze(o):
        normal,samples=beam(o)
        center=g(o,'loc')
        track=[]
        hits=[]
        for f,eye in eye_by_frame.items():
            require(eye[1]<side,'镜头越过侧板')
            track.append(bounce(eye,center))
            used=0
            for q in samples:
                if q[1]>=side:continue
                p=bounce(eye,q)
                if dot(sub(p,q),normal)>0 and in_panel(p) and visible(p,eye,f):used+=1
            hits.append(used)
        return track,hits
    track,hits=analyze(road)
    _,others=analyze(cab)
    steps=[math.dist(a,b) for a,b in zip(track,track[1:])]
    q=1249-FIRST
    require(hits[q]>0 and max(steps)<.2,'反射交点或邻帧运动需复核')
    print('实际面绑定核验通过，四件侧板使用五个材质槽及三种材质')
    print('随车双灯中路面补光在侧板上的无阴影直照估算占比约',round(100*ratio),'％')
    print('侧板平面反射与视锥相交帧数，路面补光',sum(i>0 for i in hits),'驾驶室灯',sum(i>0 for i in others))
    print('参考帧前中后三帧反射采样命中数',*hits[q-1:q+2],'每帧采样数',297)
    print('全段相邻帧对数',len(steps),'镜面中心最大步长毫米',round(max(steps)*1000),'参考帧两侧毫米',*[round(v*1000) for v in steps[q-1:q+1]])
    print('车体与灯相对位置固定，镜面交点随观察角平滑移动，未做像素闪烁验收')
    # 使用实际工程读出的结构及几何建立最小接口替身，检验选择、隔离和回退。
    class LinkList(list):
        def __init__(self,entries):
            super().__init__()
            self.entries=entries
        def link(self,obj):
            self.append(obj)
            self.entries.append(Obj(object=obj,light_linking=Obj(link_state='INCLUDE')))
    class LocalCollections(list):
        def new(self,title):
            rows=[]
            group=Obj(collection_objects=rows,objects=LinkList(rows))
            self.append(group)
            return group
    parent=Obj(parent=None,location=(truck[1249],*g(car,'loc')[1:]))
    def fixture(o):
        obj=Obj(parent=parent,location=g(o,'loc'),rotation_euler=g(o,'rot'),scale=xyz(o),
                hide_render=bool(g(o,'restrictflag')&4),library=None)
        if o in attached:
            obj.type='LIGHT'
            obj.data=Obj(type='AREA',shape='RECTANGLE',size=size(o)[0],size_y=size(o)[1])
            obj.light_linking=Obj(receiver_collection=None)
        else:
            obj.type='MESH'
            obj.active_material=relate(o)[-1] if relate(o) else None
            obj.data=Obj(vertices=[Obj(co=x) for x in points[o]])
        return obj
    fixtures={o:fixture(o) for o in parts+attached}
    model=Obj(frame_current=1249,camera=Obj(type='CAMERA',data=Obj(lens=lens)),objects=list(fixtures.values()))
    store=LocalCollections()
    target=fixtures[road]
    link=target.light_linking
    def clean():
        require(link.receiver_collection is None and not store,'回退不完整')
        require(fixtures[cab].light_linking.receiver_collection is None,'误动驾驶室灯')
    def fail():
        try:
            with isolated(model,_collections=store):pass
        except RuntimeError:return
        raise RuntimeError('边界保护未触发')
    for f in range(FIRST,LAST+1):
        model.frame_current=f
        parent.location=(truck[f],*g(car,'loc')[1:])
        with isolated(model,_collections=store) as count:
            group=link.receiver_collection
            require(count==4 and all(a.light_linking.link_state=='EXCLUDE' for a in group.collection_objects),'排除列表异常')
            require({id(o) for o in group.objects}=={id(fixtures[o]) for o in chosen},'选区发生漂移')
        clean()
    for f in (FIRST-1,LAST+1):
        model.frame_current=f
        fail()
        clean()
    model.frame_current=1249
    try:
        with isolated(model,_collections=store):
            raise ArithmeticError
    except ArithmeticError:pass
    clean()
    sentinel=object()
    link.receiver_collection=sentinel
    fail()
    require(link.receiver_collection is sentinel,'覆盖了已有受光设置')
    link.receiver_collection=None
    old=patch._environment
    handlers=[]
    patch._environment=lambda:(store,handlers)
    try:
        require(patch.apply(model) and patch.verify(model) and patch.apply(model),'统一入口复核失败')
        require(len(store)==1 and len(handlers)==1,'重复应用未隔离')
        model.frame_current=LAST+1
        for callback in handlers.copy():callback(model,None)
        require(patch.verify(model) and not handlers and not patch.apply(model),'镜外恢复失败')
        clean()
        model.frame_current=1249
        require(patch.apply(model) and patch.restore(model) and not patch.restore(model),'重复恢复异常')
        clean()
    finally:
        patch.restore(model)
        patch._environment=old
    print('统一入口模拟通过，重复调用、跨镜撤回和显式还原均已验证')
    model.objects.remove(fixtures[panel])
    fail()
    clean()
    print('离线接口模拟通过，镜内一百三十九帧选区固定，镜外拒绝，已有绑定受保护，异常退出可恢复')
    print('未启动三维应用，未验证实际接口和画面')
if __name__=='__main__':
    try:
        audit()
    except Exception as err:
        print('离线核验未通过')
        if type(err) is RuntimeError and all('一'<=c<='龥' or c in '、，' for c in str(err)) and len(str(err))<=38:
            print(str(err))
        sys.exit(1)
