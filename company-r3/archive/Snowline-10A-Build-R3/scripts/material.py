"""Only modify three input sockets on each existing snowline mix. No normal rewiring."""
from common import *
import bpy, math

SPECS=dict(pack=(6.,-.262,.097,.44,'风压厚雪'),
           scree=(4.,.11,1.16,.52,'片麻岩碎屑'),
           ice=(2.,-.262,-.72,.38,'迎风薄冰'))
FADE=(-1./1270,1.16)
PREFIX='R3_'

def textures():
    imgs={}
    for key,path in PICS.items():
        check(not bpy.data.images.get(path.name),'duplicate texture')
        img=bpy.data.images.load(str(path),check_existing=False)
        img.colorspace_settings.name='sRGB'
        img.pack()
        img.filepath='//10A_packed/'+path.name
        check(img.name==path.name and tuple(img.size)==(1024,1024),'texture')
        imgs[key]=img
    return imgs

def incoming(socket):
    check(len(socket.links)==1 and socket.links[0].is_valid,'required link')
    return socket.links[0].from_socket

def join_node(mat):
    return next(n for n in mat.node_tree.nodes if n.label=='雪线' and n.type=='MIX_RGB')

def material(key,obj,imgs):
    src=obj.active_material
    check(len(obj.material_slots)==1 and obj.material_slots[0].link=='DATA','object material')
    check(src.name==read(DATA/'inspect.json')[key]['materials'][0],'different material')
    # Shared near shader must be copied. The unique low shader belongs only
    # to the low mesh in this independent project and retains its original ID.
    if key=='near':
        mat=src.copy()
        mat.name='10A R3 / 近坡 · 斜层岩壁与风积雪'
        obj.data.materials[0]=mat
    else:
        check(src.users==1,'low material shared')
        mat=src
    tree=mat.node_tree
    join=join_node(mat)
    source,rock,snow=[incoming(q) for q in join.inputs[:3]]
    check(source.node.label.startswith('留雪量') and join.blend_type=='MIX','join inputs')
    def node(kind,name,x,y,label):
        n=tree.nodes.new('ShaderNode'+kind)
        n.name=PREFIX+name
        n.label=label
        n.location=(x,y)
        return n
    def put(q,v):
        if hasattr(v,'node'): tree.links.new(v,q)
        else: q.default_value=v
    def calc(op,name,x,y,values,label,clamp=True):
        n=node('Math',name,x,y,label)
        n.operation=op
        n.use_clamp=clamp
        for i,a in enumerate(values): put(n.inputs[i],a)
        return n.outputs[0]
    def attr(name,x,y,desc):
        n=node('Attribute','attr_'+name,x,y,desc)
        n.attribute_name='10A_'+name
        return n.outputs['Fac']
    def mix(name,x,y,weight,a,b,label):
        n=node('MixRGB',name,x,y,label)
        n.blend_type='MIX'
        for i,v in enumerate([weight,a,b]):put(n.inputs[i],v)
        return n.outputs[0]
    def vmath(op,name,x,y,a,b):
        n=node('VectorMath',name,x,y,'世界比例' if op=='MULTIPLY' else '错位')
        n.operation=op
        put(n.inputs[0],a)
        put(n.inputs[1],b)
        return n.outputs[0]
    geom=node('NewGeometry','world',-4680,-6280,'固定世界坐标 · 米')
    pos=geom.outputs['Position']
    noise=node('TexNoise','drift',-4380,-6280,'弱扰动 · 贴图错位')
    put(noise.inputs['Vector'],pos)
    noise.inputs['Scale'].default_value=.17
    noise.inputs['Detail'].default_value=2.
    offset=vmath('MULTIPLY','jitter',-4120,-6570,noise.outputs['Color'],(.62,.575,.455))
    loc=vmath('ADD','position',-3880,-6230,pos,offset)
    view=node('CameraData','distance',-2800,-9140,'远处收起小纹').outputs['View Distance']
    fade=calc('MULTIPLY_ADD','fade',-2530,-9160,[view,*FADE],'随距离减弱')
    normal=node('SeparateXYZ','normal',-2390,-7070,'几何面法线')
    put(normal.inputs[0],geom.outputs['True Normal'])
    # Positive Z true normal with gradual 29..36 degree cutoff. Back faces excluded.
    a=math.cos(math.radians(36))
    b=math.cos(math.radians(29))
    gentle=calc('MULTIPLY_ADD','gentle',-2170,-7080,[normal.outputs['Z'],1/(b-a),-a/(b-a)],'缓坡 · 36° 截止')
    def mapped(k,y):
        unit,theta,twist,strength,title=SPECS[k]
        samples=[]
        for j in (0,1):
            tag=k+str(j)
            row=y-505*j
            scale=unit*(1.271 if j else 1.)
            rotate=node('VectorRotate','rotate_'+tag,-3620,row,'方向 · '+title)
            rotate.rotation_type='Z_AXIS'
            put(rotate.inputs['Vector'],loc)
            rotate.inputs['Angle'].default_value=theta+j*twist
            x=vmath('MULTIPLY','scale_'+tag,-3380,row,rotate.outputs[0],(1.02/scale,.91/scale,1/scale))
            x=vmath('ADD','phase_'+tag,-3150,row,x,(.41,.33,.72) if j else (.08,.04,.17))
            im=node('TexImage','image_'+tag,-2920,row,f'{title} · {scale:.2f} m')
            im.image=imgs[k]
            im.projection='BOX'
            im.projection_blend=.52
            im.extension='MIRROR'
            im.interpolation='Linear'
            put(im.inputs[0],x)
            samples.append(im.outputs['Color'])
        distinct=mix('dual_'+k,-2530,y,noise.outputs['Fac'],*samples,'双尺度 · '+title)
        base=attr(k,-1950,y-190,title+' · 区域')
        if k=='scree':
            base=calc('MULTIPLY','slope_scree',-1740,y-360,[base,gentle],'仅岩脚缓坡')
        weighted=calc('MULTIPLY','weight_'+k,-1510,y-240,[base,strength],title+' · 强度')
        f=calc('MULTIPLY','factor_'+k,-1290,y-130,[weighted,fade],title+' · 距离')
        return f,distinct
    for i,k in enumerate(SPECS):
        y=-5570-1180*i
        factor,tile=mapped(k,y)
        result=mix('blend_'+k,-1010+260*(k=='ice'),y,factor,rock if k=='scree' else snow,tile,SPECS[k][4]+' · 仅底色')
        if k=='scree':
            rock=result
        else:
            snow=result
    # Preserve the old snow mask on protected geometry. Use the accepted
    # cover on fully editable surfaces. Only the albedo split is changed.
    transition=attr('transition',-1720,-4950,'保护带渐变')
    cover=attr('cover',-1720,-5180,'原始 10A 岩雪分布')
    diff=calc('SUBTRACT','difference',-1430,-5150,[cover,source],'原分布差量',False)
    blend=calc('MULTIPLY_ADD','cover',-1180,-5070,[diff,transition,source],'保护范围保留原岩雪')
    if key=='near':
        original=join
        dests=[l.to_socket for l in original.outputs[0].links]
        check(len(dests)==1,'snowline destinations')
        join=node('MixRGB','snowline',-450,-5470,'10A 岩雪分布')
        join.blend_type='MIX'
        join.use_clamp=original.use_clamp
        toggle=node('Value','toggle',-440,-5150,'03、13 镜内生效')
        gate(toggle.outputs[0],'default_value',1.,0.,'近坡底色')
        combined=mix('switch',-180,-5270,toggle.outputs[0],original.outputs[0],join.outputs[0],'其他镜头保留 09B')
        put(dests[0],combined)
    for q,s in zip(join.inputs,[blend,rock,snow]): put(q,s)
    check(all(l.is_valid for l in tree.links),'material link')

def trace(mat):
    tree=mat.node_tree
    out=tree.get_output_node('CYCLES')
    check(out and out.is_active_output and out==tree.get_output_node('ALL'),'active output')
    queue=[incoming(out.inputs['Surface']).node]
    seen=set()
    while queue:
        n=queue.pop()
        if n.name in seen:continue
        seen.add(n.name)
        check(not n.mute,'muted upstream')
        for q in n.inputs:
            if q.is_linked and q.enabled:queue.append(incoming(q).node)
    return out,seen

def validate_mat(key,obj,fields,world):
    mat=obj.active_material
    tree=mat.node_tree
    out,seen=trace(mat)
    join=join_node(mat)
    original_graph=read(DATA/(key+'_tree.json'))
    for name,label,kind,attribute,operation,edges in original_graph:
        n=tree.nodes[name]
        check(n.type==kind and n.label==label,'original shader')
        if n!=join and not (key=='near' and label=='沟脊层次'):
            check([[q.name,incoming(q).node.name] for q in n.inputs if q.is_linked]==edges,'original wiring')
    check(all(l.is_valid for l in tree.links),'links')
    check(all(n.name in seen for n in tree.nodes if n.name.startswith(PREFIX)),'disconnected addition')
    bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    check(incoming(bs.inputs['Normal']).node.label.startswith('08 / 细雪粒法线'),'normal')
    color=incoming(incoming(bs.inputs['Base Color']).node.inputs[1]).node
    check(incoming(out.inputs['Surface']).node.inputs[1].links[0].from_node==bs,'active albedo')
    if key=='near':
        check(color.name==PREFIX+'switch' and incoming(color.inputs[1]).node==join and
              incoming(color.inputs[0]).node.name==PREFIX+'toggle','original albedo')
        join=incoming(color.inputs[2]).node
        check(join.name==PREFIX+'snowline','R3 albedo')
    else:check(color==join,'low albedo')
    def get(k):
        return tree.nodes[PREFIX+k]
    def check_input(n,index,tag):
        check(incoming(n.inputs[index]).node==get(tag),'routing '+tag)
    for i,k in enumerate(('cover','blend_scree','blend_ice')):
        check_input(join,i,k)
    check_input(get('blend_ice'),1,'blend_pack')
    check_input(get('cover'),1,'attr_transition')
    check_input(get('cover'),0,'difference')
    check_input(get('difference'),0,'attr_cover')
    for k in ('transition','cover',*SPECS):
        check(get('attr_'+k).attribute_name=='10A_'+k,'material attribute')
    check_input(get('fade'),0,'distance')
    check(np.allclose([get('fade').inputs[i].default_value for i in (1,2)],FADE),'fade')
    for k,(unit,theta,twist,amount,title) in SPECS.items():
        check_input(get('blend_'+k),0,'factor_'+k)
        check_input(get('blend_'+k),2,'dual_'+k)
        check_input(get('factor_'+k),1,'fade')
        check_input(get('factor_'+k),0,'weight_'+k)
        check_input(get('weight_'+k),0,'slope_scree' if k=='scree' else 'attr_'+k)
        check(abs(get('weight_'+k).inputs[1].default_value-amount)<1e-6,'strength')
        for j in [0,1]:
            tag=k+str(j)
            im=get('image_'+tag)
            check(im.image.name==TEX[k] and im.projection=='BOX' and im.extension=='MIRROR','image link')
            check_input(get('dual_'+k),j+1,'image_'+tag)
            check_input(im,0,'phase_'+tag)
            check_input(get('phase_'+tag),0,'scale_'+tag)
            check_input(get('scale_'+tag),0,'rotate_'+tag)
            check_input(get('rotate_'+tag),0,'position')
            check(abs(get('rotate_'+tag).inputs['Angle'].default_value-theta-j*twist)<1e-6,'angle')
            check(np.allclose(get('scale_'+tag).inputs[1].default_value,
                  np.array([1.02,.91,1.])/(unit*(1.271 if j else 1))),'projection')
    check_input(get('slope_scree'),0,'attr_scree')
    check_input(get('slope_scree'),1,'gentle')
    check_input(get('gentle'),0,'normal')
    check(incoming(get('normal').inputs[0]).name=='True Normal','slope gate')
    # Actual nonzero influence at grid triangle centroids. Use strict lower
    # bounds on snow/rock contribution, independent of protected old color.
    def tri(a):return (a[:-1,:-1]+a[:-1,1:]+a[1:,1:])/3.
    v=world[:-1,:-1]
    n=np.cross(world[:-1,1:]-v,world[1:,1:]-v)
    nz=n[...,2]/np.linalg.norm(n,axis=2)
    gentle=get('gentle')
    gate=np.clip(nz*gentle.inputs[1].default_value+gentle.inputs[2].default_value,0,1)
    mask=tri(fields['transition'])
    cover=tri(fields['cover'])
    zones={k:tri(fields[k])*get('weight_'+k).inputs[1].default_value for k in SPECS}
    zones['scree']*=gate
    xyz=tri(world)
    results={}
    for f in (313,420,474,1723,1812):
        camera=read(DATA/'baseline.json')['samples'][str(f)]
        mw=np.array(camera['mw'])
        rel=xyz-mw[:3,3]
        cam=rel@np.linalg.inv(mw[:3,:3]).T
        inside=(cam[...,2]<-camera['clip'][0])&(-cam[...,2]<camera['clip'][1])
        inside&=(abs(cam[...,0])<-cam[...,2]*18/camera['lens'])&(abs(cam[...,1])<-cam[...,2]*10.125/camera['lens'])
        fade=np.clip(np.linalg.norm(rel,axis=2)*FADE[0]+FADE[1],0,1)
        influence=dict(pack=mask*cover*zones['pack']*fade*(1-zones['ice']*fade),
            ice=mask*cover*zones['ice']*fade,scree=mask*(1-cover)*zones['scree']*fade)
        results[f]={k:[int(((a>.0001)&inside).sum()),float(a[inside].max(initial=0))] for k,a in influence.items()}
    check(all(results[313][k][0]>0 for k in SPECS),'no measurable zone')
    return dict(material=mat.name,reachable=len(seen),source_nodes=len(original_graph),original_normal=True,
                original_inputs_unchanged_except_snowline=True,frustum_coefficients=results)
