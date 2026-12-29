"""雪线巨拱 · 07  云海穿拱 | Run on a read-only source with Blender 5.3.1 -b --disable-autoexec."""
import bpy as b, math, json, time, hashlib, sys
from pathlib import Path
P = Path(__file__).resolve().parent
S = b.context.scene
D = b.data
NAME='雪线巨拱_联合08_云海穿拱_07.blend'
CTRL='07 云海 | 总控'
CORE='Stratocumulus · opaque multiple scatter core'
GROUP='07 云海 | 镜头区间和浓度'
CLOUD='07 云海 | 凝结、风切与透光'
ROOT='07 云海穿拱 | 931–1080'
# label, centre in world metres at 1006, full envelope axes, Z yaw, local optical scale
BANKS=[
 ('远岸 · 东跨背后', (818,362,-104), (1120,545,256),-59,.45),
 ('东山 · 背风脊', (680,-90,-86), (785,392,236),-69,.48),
 ('东山 · 断开的云顶', (800,-310,-69), (495,375,170),-82,.58),
 ('东山 · 低空回流', (352,-314,-159), (840,444,218),-43,.55),
 ('后峡 · 左部',(-344,235,-85),(847,452,232),-48,.52),
 ('后峡 · 塔后抬头',(14,224,-53),(720,310,212),-74,.53),
 ('后峡 · 过渡',(-590,77,-22),(525,300,175),-85,.49),
 ('西拱 · 迎风底层',(-846,22,44),(458,324,199),-60,.68),
 ('西拱 · 翻肩',(-954,-84,148),(316,190,148),-64,.86),
 ('西拱 · 薄尾',(-871,-107,147),(343,115,69),-76,.54),
 ('西拱 · 岩前',(-795,-142,73),(447,260,134),-61,.72),
 ('西拱 · 雪线下',(-666,-177,58),(345,193,141),-34,.49),
 ('塔前 · 出露',(-135,-123,41),(421,119,89),-68,.55),
 ('塔前 · 剪切丝',(-190,-110,66),(256,78,51),-58,.37),
 ('塔前 · 下沉',(-238,-200,-46),(636,310,175),-78,.69),
 ('谷底 · 厚层',(-358,-215,-92),(673,444,217),-50,.79),
 ('谷底 · 近处碎涌',(-392,-321,32),(437,185,116),-72,.63),
 ('谷底 · 冷灰前缘',(-27,-307,-147),(633,505,260),-53,.58),
]
def metering():
    sun=S.objects['Stormlight · 10°']
    def matrix(o):return [[round(v,5) for v in row] for row in o.matrix_world]
    packed={i.name:[int(p.packed_file.size) for p in i.packed_files] for i in D.images if i.source=='FILE'}
    return dict(frame=S.frame_current,camera=S.camera.name,matrix=matrix(S.camera),lens=S.camera.data.lens,
       sun=matrix(sun),energy=sun.data.energy,color=list(sun.data.color),world=S.world.name,
       view=[S.view_settings.view_transform,S.view_settings.look,S.view_settings.exposure,S.view_settings.gamma],
       cameras=sorted([o.name for o in S.objects if o.type=='CAMERA']),
       markers=sorted([[m.frame,m.camera.name] for m in S.timeline_markers if m.camera]),
       meshes={o.name:[o.data.name,len(o.data.vertices),len(o.data.polygons)] for o in S.objects if o.type=='MESH' and not o.name.startswith('07 雾 / ')},
       render=[S.render.resolution_x,S.render.resolution_y,S.cycles.samples,S.cycles.volume_step_rate,S.render.use_motion_blur,S.render.motion_blur_shutter],
       packed=packed)

def nodes(tree):
    def make(typ,name,x,y):
        n=tree.nodes.new(typ);n.name=n.label=name;n.location=(x,y);n.width=165
        return n
    def assign(socket,v):
        if isinstance(v,b.types.NodeSocket):tree.links.new(v,socket)
        else:socket.default_value=v
    def calc(name,op,x,y,*vals,bound=False):
        n=make('ShaderNodeMath',name,x,y);n.operation=op;n.use_clamp=bound
        for i,v in enumerate(vals):assign(n.inputs[i],v)
        return n.outputs[0]
    return make,assign,calc

def variable(owner,attr,ctrl,key,expr=None):
    dr=owner.driver_add(attr).driver
    var=dr.variables.new();var.name='v';var.type='SINGLE_PROP'
    var.targets[0].id=ctrl;var.targets[0].data_path='["'+key+'"]'
    if expr is None:dr.type='AVERAGE'
    else:dr.type='SCRIPTED';dr.expression=expr
    return dr

def control(parent):
    ctrl=D.objects.new(CTRL,None);parent.objects.link(ctrl);ctrl.empty_display_size=85;ctrl.empty_display_type='PLAIN_AXES'
    ctrl['启用']=True;ctrl.id_properties_ui('启用').update(description='开关体积云雾和云底柔化，自动限于 07 镜')
    ctrl['云雾密度']=1.;ctrl.id_properties_ui('云雾密度').update(min=0.,max=3.,soft_max=1.8,description='全部新增云团的消光倍数')
    ctrl['高度说明']='总控物体沿 Z 轴移动即可升降云带，建议先试 ±20 米。'
    ctrl['风向']='与主风一致，+X、−Y，沿桥轴向下风 75°，各层速度见物体。'
    t=D.node_groups.new(GROUP,'ShaderNodeTree')
    t.interface.new_socket(name='启用',in_out='OUTPUT',socket_type='NodeSocketFloat')
    t.interface.new_socket(name='浓度',in_out='OUTPUT',socket_type='NodeSocketFloat')
    make,setv,mathn=nodes(t)
    gate=make('ShaderNodeValue','07 镜 · 总开关',-320,220).outputs[0]
    variable(gate,'default_value',ctrl,'启用','v if 930.5 <= frame < 1080.5 else 0')
    density=make('ShaderNodeValue','总控 · 云雾密度',-320,45).outputs[0]
    variable(density,'default_value',ctrl,'云雾密度')
    out=make('NodeGroupOutput','控制输出',130,220)
    setv(out.inputs[0],gate);setv(out.inputs[1],mathn('浓度 × 启用','MULTIPLY',-90,80,gate,density))
    return ctrl,t

def soften(t):
    # Protect the original values with a single shot gate. No world or light change.
    core=S.objects[CORE].active_material.node_tree
    mk,wire,f=nodes(core)
    g=mk('ShaderNodeGroup','07 · 云底开关',-1230,-800);g.node_tree=t
    for i,(target,input_name,new_val) in enumerate([('Bump','Strength',.123),('Math.008',0,.146)]):
        inp=core.nodes[target].inputs[input_name];old=inp.default_value
        assert not inp.is_linked
        wire(inp,f(['07 · 起伏','07 · 冷灰回光'][i],'MULTIPLY_ADD',-930+250*i,-830,g.outputs[0],new_val-old,old))
    inp=core.nodes['Mix (Legacy).001'].inputs[1]
    assert not inp.is_linked
    mix=mk('ShaderNodeMixRGB','07 · 深部冷灰',-420,-820)
    wire(mix.inputs[0],g.outputs[0]);wire(mix.inputs[1],inp.default_value[:]);wire(mix.inputs[2],(.192,.234,.282,1.))
    wire(inp,mix.outputs[0])

def medium(t):
    mat=D.materials.new(CLOUD);mat.use_nodes=True
    a=mat.node_tree;a.nodes.clear();mk,wire,f=nodes(a)
    co=mk('ShaderNodeTexCoord','随体坐标',-1860,620).outputs['Generated']
    obj=mk('ShaderNodeObjectInfo','单团浓度和种子',-1860,100)
    center=mk('ShaderNodeVectorMath','云团中心',-1620,620);center.operation='SUBTRACT'
    wire(center.inputs[0],co);wire(center.inputs[1],(.5,.5,.5))
    radius=mk('ShaderNodeVectorMath','体积边界',-1400,620);radius.operation='LENGTH';wire(radius.inputs[0],center.outputs[0])
    r=radius.outputs['Value']
    mask=f('软边界','MULTIPLY_ADD',-1130,650,r,-12.5,6.21,bound=True)
    r2=f('向内增厚','MULTIPLY_ADD',-1120,400,r,-2.,.685)
    shear=mk('ShaderNodeVectorMath','横风拉伸',-1630,330);shear.operation='MULTIPLY'
    wire(shear.inputs[0],co);wire(shear.inputs[1],(1.72,2.85,2.10))
    offset=f('团簇差异','MULTIPLY',-1630,-75,obj.outputs['Random'],23.77)
    v=mk('ShaderNodeVectorMath','湍流坐标',-1400,90);v.operation='ADD';wire(v.inputs[0],shear.outputs[0]);wire(v.inputs[1],offset)
    def noise(name,y,scale,detail,rough,dist):
        n=mk('ShaderNodeTexNoise',name,-1130,y)
        for k,i in [('Vector',v.outputs[0]),('Scale',scale),('Detail',detail),('Roughness',rough),('Distortion',dist)]:wire(n.inputs[k],i)
        return n.outputs[0]
    n1=noise('碎涌 · 大形',130,1.,4.,.58,.24)
    n2=noise('剥蚀 · 风丝',-330,3.9,2.8,.57,.13)
    x=f('云冠','MULTIPLY_ADD',-880,140,n1,2.22,-1.11)
    y=f('细雾','MULTIPLY_ADD',-880,-180,n2,.92,-.46)
    z=f('错落','ADD',-640,50,x,y)
    shape=f('云团场','ADD',-430,340,r2,z)
    cond=f('水汽凝结','MULTIPLY_ADD',-210,350,shape,3.05,.21,bound=True)
    fade=f('边缘衰减','MULTIPLY',20,480,cond,mask)
    ctrl=mk('ShaderNodeGroup','07 · 调节',-400,740);ctrl.node_tree=t
    k=f('单团消光','MULTIPLY',-180,770,obj.outputs['Alpha'],.0148)
    gain=f('总消光','MULTIPLY',40,770,k,ctrl.outputs[1])
    d=f('体积密度','MULTIPLY',275,580,fade,gain)
    up=mk('ShaderNodeSeparateXYZ','团内高度',-625,-275);wire(up.inputs[0],co)
    h=f('天光薄边','MULTIPLY_ADD',-390,-210,up.outputs['Z'],2.4,-.88,bound=True)
    lit=f('漫射回填','MULTIPLY_ADD',-130,-175,h,.117,.052)
    fill=f('回光 × 密度','MULTIPLY',475,45,lit,d)
    vol=mk('ShaderNodeVolumePrincipled','冰晶散射',715,570);vol.width=230
    for k,i in [('Density Attribute',''),('Color',(.61,.697,.77,1.)),('Density',d),('Anisotropy',.23),
            ('Emission Color',(.73,.86,1.,1.)),('Emission Strength',fill)]:
        wire(vol.inputs[k],i)
    out=mk('ShaderNodeOutputMaterial','局部体积',1030,550);wire(out.inputs['Volume'],vol.outputs['Volume'])
    return mat

def create_clouds():
    assert CTRL not in S.objects and S.camera.name.startswith('S06')
    col=D.collections.new(ROOT);S.collection.children.link(col);col.color_tag='COLOR_05'
    main,group=control(col)
    mat=medium(group);soften(group)
    for j,(label,center,dims,angle,density) in enumerate(BANKS):
        mesh=D.meshes.new('07 气团 / '+label)
        mesh.from_pydata([(x*dims[0]/2,y*dims[1]/2,z*dims[2]/2) for z in (-1,1) for y in (-1,1) for x in (-1,1)],[],
                         [(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)])
        mesh.update();mesh.materials.append(mat)
        o=D.objects.new('07 雾 / %02d '%(j+1)+label,mesh);col.objects.link(o)
        o.display_type='WIRE';o.parent=main;o.rotation_euler.z=math.radians(angle);o.location=center
        o.color=(.60,.75,.85,density)
        speed=[3.5,5.5,7.8,4.7][j%4]
        o['风速 m_s']=speed
        for frame in (930,1006,1081):
            distance=(frame-1006)/S.render.fps*speed
            o.delta_location=(distance*.2588190451,-distance*.9659258263,0)
            for ax in [0,1]:o.keyframe_insert(data_path='delta_location',index=ax,frame=frame)
        for layer in o.animation_data.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for k in fc.keyframe_points:k.interpolation='LINEAR'
        for key in ('hide_render','hide_viewport'):
            variable(o,key,main,'启用','v < 0.5 or frame < 930.5 or frame >= 1080.5')
    S.frame_set(1006);b.context.view_layer.update()
    print('INSTALLED',len(BANKS),group.nodes[0].outputs[0].default_value,group.nodes[1].outputs[0].default_value,flush=True)
    assert group.nodes[0].outputs[0].default_value>.99 and group.nodes[1].outputs[0].default_value>.99
    assert not o.hide_render
    return main

def save():
    assert D.filepath and Path(D.filepath).resolve()!=(P/NAME).resolve()
    S.frame_set(1006);b.context.view_layer.update()
    b.context.preferences.filepaths.save_version=0
    print('SAVING',P/NAME,flush=True)
    assert 'FINISHED' in b.ops.wm.save_as_mainfile(filepath=str(P/NAME),copy=True,compress=True,relative_remap=False)
    print('SAVED', (P/NAME).stat().st_size,flush=True)

def build():
    assert b.app.version[:3]==(5,3,1)
    assert Path(D.filepath).name=='雪线巨拱_联合08_雪山.blend'
    if S.frame_current!=1006:S.frame_set(1006)
    b.context.view_layer.update()
    before=metering()
    (P/'基底核对.json').write_text(json.dumps(before,ensure_ascii=False),encoding='utf8')
    print('METERS',len(before['meshes']),len(before['packed']),flush=True)
    create_clouds()
    assert before==metering()
    save()

if __name__=='__main__':build()
