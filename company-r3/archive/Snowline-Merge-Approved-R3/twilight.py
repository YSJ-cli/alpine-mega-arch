from host import *
from light11 import drive,source,BASE_COLORS,CORE,DOT,ARC,LOW
import math
SELECT='R3 | 原光芯 · 第11镜'
def install(s):
    sun=s.objects[c.SUN]
    t=s.world.node_tree
    ns=t.nodes
    link=t.links.new
    orig=sun.data.animation_data.drivers.find('energy').driver
    need(orig.expression=='0.72*gain if 1180 <= frame < 1579 else 4.8' and orig.variables[0].targets[0].id==s,'energy path')
    need(sun.rotation_mode=='XYZ' and not sun.parent and not sun.constraints,'sun transforms')
    need(len(ns)==179 and s[c.GAIN]==1.3 and not sun.animation_data.drivers and not t.animation_data.drivers,'09B rig')
    for k,v in c.VALUES.items():
        if k==c.GAIN:continue
        need(k not in s,'already installed')
        s[k]=v
    var=orig.variables.new()
    var.name='tower';var.type='SINGLE_PROP'
    v=var.targets[0];v.id_type='SCENE';v.id=s;v.data_path='["'+c.TOWER+'"]'
    orig.expression=c.shot('0.72*gain*tower',orig.expression)
    drive(sun,'delta_rotation_euler',c.turn(0.),s,{'az':c.SHIFT},2)
    for k,colors in BASE_COLORS.items():
        sock=ns[k].inputs[2]
        need(not sock.is_linked and ns[k].blend_type=='ADD','glow path')
        c.close(sock.default_value[:3],colors,'glow baseline')
        for j,value in enumerate(colors):
            drive(sock,'default_value',c.shot(f'{value}*tower',repr(float(sock.default_value[j]))),s,{'tower':c.TOWER},j)
    original=ns['11 · 迎塔逆光'].inputs[2]
    prev=initial=source(original)
    need(prev.node==ns['冰雾散射'],'production base')
    bx,by=ns['11 · 迎塔逆光'].location
    def node(cls,name,i,j):
        n=ns.new('ShaderNode'+cls)
        n.label=n.name=name
        need(n.name==name,'name collision')
        n.location=(bx-3700+i*220,by-2100-j*245);n.select=False
        return n
    def plug(socket,value):
        if hasattr(value,'node'):link(value,socket)
        else:socket.default_value=value
    def op(name,mode,a,b,i,j,vec=False,clamp=False):
        n=node('VectorMath' if vec else 'Math',name,i,j)
        n.operation=mode
        plug(n.inputs[0],a)
        if b is not None:plug(n.inputs[1],b)
        if clamp:n.use_clamp=True
        return n.outputs[0]
    xyz=ns['Texture Coordinate'].outputs['Generated']
    turn=node('VectorRotate','11 · 太阳方位',0,0)
    turn.rotation_type='Z_AXIS'
    link(xyz,turn.inputs['Vector'])
    drive(turn.inputs['Angle'],'default_value',c.SKY_TURN,s,{'az':c.SHIFT})
    rotated=turn.outputs['Vector']
    for name in DOT+('迎塔 · 光心右移 12%','低日 · 水平切线'):
        n=ns[name]
        need(source(n.inputs[0])==xyz and n.operation=='DOT_PRODUCT','solar lobe')
        link(rotated,n.inputs[0])
    sky=ns['Sky Texture']
    need(not sky.inputs[0].is_linked,'09B native sky')
    link(rotated,sky.inputs[0])
    dot=ns['前半球'].outputs[0]
    # Same optical core as light11, retaining the host's animated color, sun and base sky.
    core=op('11 · 云隙光芯','POWER',dot,11200.,5,3)
    glow=op('11 · 冰晶辉光','POWER',dot,865.,5,4)
    wide=op('11 · 光束衰减','POWER',dot,96.,5,5)
    offset=op('11 · 相对光心','SUBTRACT',rotated,ARC,1,5,True)
    tangent=op('11 · 散射方向','NORMALIZE',offset,None,2,5,True)
    noise=node('TexNoise','11 · 雾中光束',3,5)
    noise.noise_dimensions='3D'
    link(tangent,noise.inputs[0])
    for k,v in [('Scale',3.4),('Detail',2.1),('Roughness',.46)]:noise.inputs[k].default_value=v
    a=op('11 · 光束对比','SUBTRACT',noise.outputs['Fac'],.35,4,6)
    a=op('11 · 柔化光束','MULTIPLY',a,2.65,5,6,clamp=True)
    shafts=op('11 · 薄雾散射','MULTIPLY',wide,a,6,5)
    cover=op('11 · 薄云透光','MULTIPLY',ns['Math.103'].outputs[0],.48,4,8)
    cover=op('11 · 云影下限','ADD',cover,.52,5,8,clamp=True)
    mix=op('11 · 云隙调节','MULTIPLY',cover,0.,6,8)
    drive(mix.node.inputs[1],'default_value',c.GLOW,s,{'h':c.HALO,'g':c.TOWER,'az':c.SHIFT})
    for i,(name,mask) in enumerate(zip(CORE,(shafts,glow,core))):
        fac=op('11 · '+name+'遮罩','MULTIPLY',mask,mix,8,3+i)
        n=node('MixRGB','11 · '+name,9+i,2)
        n.blend_type='ADD'
        link(fac,n.inputs[0]);link(prev,n.inputs[1])
        n.inputs[2].default_value=(*CORE[name],1.)
        prev=n.outputs[0]
    gate=node('MixRGB',SELECT,13,2)
    link(initial,gate.inputs[1]);link(prev,gate.inputs[2])
    drive(gate.inputs[0],'default_value',c.BRANCH)
    link(gate.outputs[0],original)
    s.update_tag();t.update_tag()
def check(s,f,prior):
    on=1393<=f<1579
    sun=s.objects[c.SUN];ns=s.world.node_tree.nodes
    gate=ns[SELECT]
    a=math.degrees(sun.delta_rotation_euler.z)
    back=math.degrees(ns['11 · 太阳方位'].inputs['Angle'].default_value)
    sky=ns['Sky Texture']
    ray=sun.matrix_world.col[2].xyz.normalized()
    az=math.degrees(math.atan2(ray.y,ray.x));height=math.degrees(math.asin(ray.z))
    h=ns['11 · 云隙调节'].inputs[1].default_value
    c.close([a,back,gate.inputs[0].default_value,h],[5,-5,1,1] if on else [0,0,0,0],'cut')
    c.close(sun.data.energy,4.68 if on else prior['energy'],'direct')
    c.close(sun.data.color[:],prior['color'],'color')
    c.close(sun.rotation_euler[:],prior['rotation'],'rotation')
    need(source(ns['11 · 迎塔逆光'].inputs[2]).node==gate and source(gate.inputs[1]).node==ns['冰雾散射'] and source(gate.inputs[2]).node==ns['11 · 透云光芯'],'gate')
    for k,rgb in BASE_COLORS.items():c.close(ns[k].inputs[2].default_value[:3],np.asarray(rgb)*(5 if on else 1),k)
    for k,rgb in CORE.items():c.close(ns['11 · '+k].inputs[2].default_value[:3],rgb,k)
    for name in DOT+('迎塔 · 光心右移 12%','低日 · 水平切线','Sky Texture'):
        need(source(ns[name].inputs[0]).node==ns['11 · 太阳方位'],'sky sync')
    if on:
        c.close([height,az,math.degrees(sky.sun_elevation),math.degrees(sky.sun_rotation)],[3.5,20,3.5,-75],'angles',1e-3)
        c.close(ns['11 · 迎塔逆光'].inputs[0].default_value,1,'legacy switch')
        c.close(ns['迎塔 · 光心右移 12%'].inputs[1].default_value[:],ARC,'core')
        for k in DOT:c.close(ns[k].inputs[1].default_value[:],LOW,k)
    else:c.close(np.array(sun.matrix_world),np.array(prior['matrix']),'non-target')
    return dict(frame=f,energy=sun.data.energy,sky_turn=back,shift=a,altitude=height,azimuth=az,halo=h,gate=gate.inputs[0].default_value)

