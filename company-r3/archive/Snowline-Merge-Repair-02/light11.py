"""Only T09. Rebuild the approved sky locally using the original graph's downstream nodes."""
import math
import numpy as np
import contract as c

PREFIX='R2.11 / '
SWITCH='11 · 原世界与暮光'
DOT=tuple('Vector Math.%03d'%i for i in (2,3,9,10,12))
MIX=tuple('Mix (Legacy).%03d'%i for i in (5,6,12,20,21))
LOW=(.96412418,.2583363,.06104854)
ARC=(.98383045,.11429719,.13789059)
BASE_COLORS={'透云余晖':(5.2,2.74,1.29),'冰雾散射':(1.14,.68,.36)}
CORE={'云中辉光':(5.4,3.65,1.97),'暖色光晕':(10.5,6.83,3.83),'透云光芯':(115.,81.,48.)}
# Properties affecting the working nodes in the 168-node base tree.
OPTIONS=('sky_type','sun_disc','sun_size','sun_intensity','sun_elevation','sun_rotation',
         'sun_direction','turbidity','ground_albedo','altitude','air_density','dust_density',
         'ozone_density','noise_dimensions','noise_type','normalize','operation','blend_type',
         'use_clamp','use_alpha','mute')

def drive(obj,path,expr,scene=None,params=None,index=-1):
    fc=obj.driver_add(path,index)
    d=fc.driver
    d.type='SCRIPTED'
    for name,key in (params or {}).items():
        v=d.variables.new()
        v.type='SINGLE_PROP'
        v.name=name
        t=v.targets[0]
        t.id_type='SCENE'
        t.id=scene
        t.data_path='["'+key+'"]'
    d.expression=expr
    return fc

def cut(obj,path,to):
    """Select the new value on [1393,1579) and the actual base value everywhere else."""
    old=getattr(obj,path)
    for i,target in enumerate(to):
        drive(obj,path,c.shot(repr(target),repr(float(old[i]))),index=i)

def source(sock):
    c.need(len(sock.links)==1,('unique input',sock.node.name,sock.name))
    return sock.links[0].from_socket

def option_values(n):
    out={}
    for key in OPTIONS:
        if hasattr(n,key):
            x=getattr(n,key)
            out[key]=tuple(x) if hasattr(x,'__len__') and not isinstance(x,str) else x
    return out

def fork(t):
    # Leave the original world intact. Copy only the paths downstream from the
    # affected inputs, sharing original texture coordinates and upstream masks.
    ns={n.name:n for n in t.nodes}
    output=ns['World Output'].inputs['Surface']
    orig=source(output)
    c.need(orig.node==ns['Mix Shader'] and ns['World Output'].is_active_output,'world topology')
    c.need(len(ns)==168 and not ns['Sky Texture'].inputs[0].is_linked,'unknown world')
    selected=set((*DOT,*MIX,'Sky Texture','Background','Background.001'))
    links=list(t.links)
    for _ in range(len(ns)):
        more={e.to_node.name for e in links if e.from_node.name in selected and e.to_node.type!='OUTPUT_WORLD'}
        if more<=selected:
            break
        selected.update(more)
    c.need(orig.node.name in selected and len(selected)==54 and 'Math.103' not in selected
           and not any(ns[k].type=='TEX_NOISE' for k in selected),'unexpected sky dependencies')
    branch=dict(ns)
    for name in sorted(selected):
        old=ns[name]
        c.need(old.type in ('TEX_SKY','MATH','VECT_MATH','MIX_RGB','BACKGROUND','MIX_SHADER',
                            'TEX_NOISE','SEPXYZ','COMBXYZ') and not old.mute,('node type',name))
        new=t.nodes.new(old.bl_idname)
        new.name=PREFIX+name
        c.need(new.name==PREFIX+name,'duplicate node')
        new.label=old.label
        new.location=(old.location.x,old.location.y-6800)
        new.select=False
        for key,value in option_values(old).items():
            if getattr(new,key)!=value and not new.is_property_readonly(key):
                setattr(new,key,value)
        c.need(option_values(new)==option_values(old),('node options',name))
        for a,b in zip(old.inputs,new.inputs,strict=True):
            c.need(a.identifier==b.identifier,('socket mismatch',name))
            if hasattr(a,'default_value'):
                b.default_value=a.default_value
        branch[name]=new
    for e in links:
        if e.to_node.name in selected:
            c.need(not e.is_muted,'muted link')
            i=list(e.from_node.outputs).index(e.from_socket)
            j=list(e.to_node.inputs).index(e.to_socket)
            t.links.new(branch[e.from_node.name].outputs[i],branch[e.to_node.name].inputs[j])
    return branch,orig,output

def install(scene):
    sun=scene.objects[c.SUN]
    t=scene.world.node_tree
    c.need(not sun.animation_data and not sun.data.animation_data and not t.animation_data,
           'unexpected animated light or world, keep original')
    c.need(sun.rotation_mode=='XYZ' and not sun.parent and len(sun.constraints)==0,'solar rig')
    c.close(tuple(sun.delta_rotation_euler),(0,0,0),'base delta',1e-7)
    c.close(sun.data.energy,4.8,'base energy')
    c.need(all(k not in scene for k in c.VALUES),'already installed')
    ns,original,dst=fork(t)
    for k,v in c.VALUES.items():
        scene[k]=v
    # bridge_light.install solar gain, without the inherited 09/10 fallback.
    drive(sun.data,'energy',c.energy(sun.data.energy),scene,
          {'gain':c.GAIN,'tower':c.TOWER})
    cut(sun,'rotation_euler',(math.radians(86.5),0.,math.radians(105.)))
    cut(sun.data,'color',(1.,.715,.512))
    drive(sun,'delta_rotation_euler',c.turn(sun.delta_rotation_euler.z),
          scene,{'az':c.SHIFT},2)
    link=t.links.new
    x,y=ns['Background.001'].location
    def node(kind,name,i,j):
        n=t.nodes.new('ShaderNode'+kind)
        n.label=n.name=name
        c.need(n.name==name,'node collision: '+name)
        n.location=(x-3650+i*220,y-1700-j*245)
        n.select=False
        return n
    def connect(v,sock):
        if hasattr(v,'node'):
            link(v,sock)
        else:
            sock.default_value=v
    def op(name,mode,a,b,i,j,vec=False,clamp=False):
        n=node('VectorMath' if vec else 'Math',name,i,j)
        n.operation=mode
        connect(a,n.inputs[0])
        if b is not None:
            connect(b,n.inputs[1])
        if clamp:
            n.use_clamp=True
        return n.outputs['Value'] if mode=='DOT_PRODUCT' else n.outputs[0]
    # positions.install rotates only the lighting vectors, never texture coordinates of clouds.
    xyz=ns['Texture Coordinate'].outputs['Generated']
    turn=node('VectorRotate','11 · 太阳方位',0,0)
    turn.rotation_type='Z_AXIS'
    link(xyz,turn.inputs['Vector'])
    drive(turn.inputs['Angle'],'default_value',c.SKY_TURN,scene,{'az':c.SHIFT})
    rotated=turn.outputs['Vector']
    # dusk/patch.sky on the private branch. No edit to old sky's implicit vector.
    sky=ns['Sky Texture']
    sky.sun_elevation=math.radians(3.5)
    sky.sun_rotation=math.radians(-75.)
    link(rotated,sky.inputs[0])
    for name in DOT:
        n=ns[name]
        c.need(n.operation=='DOT_PRODUCT' and source(n.inputs[0])==xyz and not n.inputs[1].is_linked,name)
        link(rotated,n.inputs[0])
        n.inputs[1].default_value=LOW
    for name,value in [('Background',.09625),('Background.001',.2652)]:
        sock=ns[name].inputs[1]
        c.need(not sock.is_linked,name)
        sock.default_value=value
    for name in MIX:
        sock=ns[name].inputs[2]
        c.need(not sock.is_linked,name)
        sock.default_value=tuple(.36*x for x in sock.default_value[:3])+(1.,)
    bg=ns['Background.001'].inputs[0]
    base=source(bg)
    center=op('迎塔 · 光心右移 12%','DOT_PRODUCT',rotated,ARC,1,0,True)
    dot=op('前半球','MAXIMUM',center,0.,2,0)
    tangent=op('低日 · 水平切线','DOT_PRODUCT',rotated,(.11539954,-.99331915,0.),1,1,True)
    squared=op('偏距平方','MULTIPLY',tangent,tangent,2,1)
    adj=op('云隙弧度','MULTIPLY',squared,.4475,3,1)
    stretch=op('云隙展宽','ADD',dot,adj,4,0,clamp=True)
    crack=op('低日 · 云隙','POWER',stretch,911.148254,5,0)
    haze=op('低日 · 冰雾','POWER',dot,109.372932,5,1)
    prev=base
    for i,(name,mask) in enumerate(zip(BASE_COLORS,(crack,haze))):
        n=node('MixRGB',name,6+i,0)
        n.blend_type='ADD'
        link(mask,n.inputs[0])
        link(prev,n.inputs[1])
        n.inputs[2].default_value=(*BASE_COLORS[name],1.)
        for j,v in enumerate(BASE_COLORS[name]):
            drive(n.inputs[2],'default_value',c.shot(f'{v}*tower',str(v)),scene,{'tower':c.TOWER},j)
        prev=n.outputs[0]
    core=op('11 · 云隙光芯','POWER',dot,11200.,5,3)
    glow=op('11 · 冰晶辉光','POWER',dot,865.,5,4)
    wide=op('11 · 光束衰减','POWER',dot,96.,5,5)
    offset=op('11 · 相对光心','SUBTRACT',rotated,ARC,1,5,True)
    tangent=op('11 · 散射方向','NORMALIZE',offset,None,2,5,True)
    noise=node('TexNoise','11 · 雾中光束',3,5)
    noise.noise_dimensions='3D'
    link(tangent,noise.inputs[0])
    for k,v in [('Scale',3.4),('Detail',2.1),('Roughness',.46)]:
        noise.inputs[k].default_value=v
    a=op('11 · 光束对比','SUBTRACT',noise.outputs['Fac'],.35,4,6)
    a=op('11 · 柔化光束','MULTIPLY',a,2.65,5,6,clamp=True)
    shafts=op('11 · 薄雾散射','MULTIPLY',wide,a,6,5)
    cover=op('11 · 薄云透光','MULTIPLY',ns['Math.103'].outputs[0],.48,4,8)
    cover=op('11 · 云影下限','ADD',cover,.52,5,8,clamp=True)
    mix=op('11 · 云隙调节','MULTIPLY',cover,0.,6,8)
    drive(mix.node.inputs[1],'default_value',c.GLOW,scene,
          {'h':c.HALO,'g':c.TOWER,'az':c.SHIFT})
    for i,(name,mask) in enumerate(zip(CORE,(shafts,glow,core))):
        fac=op('11 · '+name+'遮罩','MULTIPLY',mask,mix,8,3+i)
        n=node('MixRGB','11 · '+name,9+i,2)
        n.blend_type='ADD'
        link(fac,n.inputs[0])
        link(prev,n.inputs[1])
        n.inputs[2].default_value=(*CORE[name],1.)
        prev=n.outputs[0]
    n=node('MixRGB','11 · 迎塔逆光',12,2)
    link(base,n.inputs[1])
    link(prev,n.inputs[2])
    drive(n.inputs[0],'default_value',c.BRANCH)
    link(n.outputs[0],bg)
    gate=node('MixShader',SWITCH,16,0)
    link(original,gate.inputs[1])
    link(ns['Mix Shader'].outputs[0],gate.inputs[2])
    drive(gate.inputs[0],'default_value',c.BRANCH)
    link(gate.outputs[0],dst)
    scene.update_tag()
    t.update_tag()

def verify(scene,frame):
    active=1393<=frame<1579
    ns=scene.world.node_tree.nodes
    sun=scene.objects[c.SUN]
    gate=ns[SWITCH]
    c.need(source(ns['World Output'].inputs['Surface'])==gate.outputs[0] and
           source(gate.inputs[1])==ns['Mix Shader'].outputs[0] and
           source(gate.inputs[2])==ns[PREFIX+'Mix Shader'].outputs[0],'world branches')
    for k,v in c.VALUES.items():
        c.close(scene[k],v,k)
    for key,i in ((SWITCH,0),('11 · 迎塔逆光',0),('11 · 云隙调节',1)):
        c.close(ns[key].inputs[i].default_value,float(active),key)
    angle=math.radians(5.) if active else 0.
    c.close(ns['11 · 太阳方位'].inputs['Angle'].default_value,-angle,'inverse sky radians')
    c.close(sun.delta_rotation_euler.z,angle,'sun radians')
    c.close(sun.data.energy,4.68 if active else 4.8,'energy')
    for name,rgb in BASE_COLORS.items():
        c.close(ns[name].inputs[2].default_value[:3],np.array(rgb)*(5. if active else 1.),name)
    if active:
        c.need(scene.camera.name=='T09 | 拍摄机位','wrong camera')
        c.close(sun.data.color[:],(1.,.715,.512),'solar color')
        ray=sun.matrix_world.col[2].xyz.normalized()
        c.close(math.degrees(math.atan2(ray.y,ray.x)),20.,'azimuth',1e-3)
        c.close(math.degrees(math.asin(ray.z)),3.5,'altitude',1e-3)
        c.close(ns[PREFIX+'Background'].inputs[1].default_value,.09625,'world strength')
        c.close(ns[PREFIX+'Background.001'].inputs[1].default_value,.2652,'visible sky strength')
        for name in MIX:
            color=np.array(ns[name].inputs[2].default_value[:3])
            c.close(ns[PREFIX+name].inputs[2].default_value[:3],.36*color,name)
        for name in DOT:
            c.close(ns[PREFIX+name].inputs[1].default_value[:],LOW,name)
        c.close(ns['迎塔 · 光心右移 12%'].inputs[1].default_value[:],ARC,'core center')
        c.close(ns[PREFIX+'Sky Texture'].sun_elevation,math.radians(3.5),'sky')
        c.close(ns[PREFIX+'Sky Texture'].sun_rotation,math.radians(-75.),'sky rotation')
        for k in DOT+('Sky Texture','低日 · 水平切线','迎塔 · 光心右移 12%'):
            n=ns[PREFIX+k if k in DOT+('Sky Texture',) else k]
            c.need(source(n.inputs[0])==ns['11 · 太阳方位'].outputs['Vector'],k)
        for name,col in CORE.items():
            c.close(ns['11 · '+name].inputs[2].default_value[:3],col,name)
        c.need(source(ns['11 · 迎塔逆光'].inputs[2]).node==ns['11 · 透云光芯'],'core wiring')
    return dict(frame=frame,energy=float(sun.data.energy),gate=float(gate.inputs[0].default_value),
                delta_deg=math.degrees(sun.delta_rotation_euler.z),sky_deg=math.degrees(
                    ns['11 · 太阳方位'].inputs['Angle'].default_value),
                halo=float(ns['11 · 云隙调节'].inputs[1].default_value))
