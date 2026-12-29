"""Five world-space solar azimuths for shot T09. Set 0 to restore the reference."""
from pathlib import Path
import bpy, math, time, json, sys, runpy, hashlib
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
R=Path(__file__).resolve().parent
stops={'O':0.,'A':3.,'B':5.5,'C':6.5,'D':8.,'E':11.8}
rig=runpy.run_path(str(R.parent/'bridge_light.py'))
P='11 · 太阳左移角度'
H='11 · 云隙辉光'
G=rig['CONTROL']
objfile=R/'雪线巨拱_联合08_11镜太阳左移.blend'

def drive(data,path,s,expr,props,index=-1):
    curve=data.driver_add(path,index)
    dr=curve.driver
    for var,name in props.items():
        v=dr.variables.new();v.type='SINGLE_PROP';v.name=var
        a=v.targets[0];a.id_type='SCENE';a.id=s;a.data_path='["'+name+'"]'
    dr.expression='('+expr+') if 1393 <= frame < 1579 else 0.0'
    return curve

def install(s):
    sun=rig['install'](s)
    if P in s:return sun
    assert sun.rotation_mode=='XYZ' and sun.parent is None and abs(sun.delta_rotation_euler.z)<1e-6
    s[P]=6.5;s.id_properties_ui(P).update(min=0.,max=16.,soft_max=12.,description='仅第 11 镜。原位 0°，A 3°，B 5.5°，C 6.5°，D 8°，E 11.8°。')
    s[H]=1.;s.id_properties_ui(H).update(min=0.,max=2.,description='云隙局部暖光和光芯强度。0 关闭，1 为试灯值。太阳回到原位时自动关闭。')
    drive(sun,'delta_rotation_euler',s,'az*0.0174532925199433',{'az':P},2)
    tree=s.world.node_tree;ns=tree.nodes;link=tree.links.new
    xyz=ns['Texture Coordinate'].outputs['Generated']
    center=ns['迎塔 · 光心右移 12%']
    arc=tuple(center.inputs[1].default_value)
    bx,by=ns['11 · 迎塔逆光'].location;by-=1280
    def node(cls,name,i,j):
        o=ns.new('ShaderNode'+cls);o.label=o.name='11 · '+name
        o.location=(bx-2620+i*212,by-j*216);o.select=False;return o
    def connect(dst,v):
        if hasattr(v,'node'):link(v,dst)
        else:dst.default_value=v
    def op(name,mode,a,b,i,j,vec=False,clamp=False):
        n=node('VectorMath' if vec else 'Math',name,i,j);n.operation=mode
        connect(n.inputs[0],a)
        if b is not None:connect(n.inputs[1],b)
        if clamp:n.use_clamp=True
        return n.outputs[0]
    # Inverse rotation of the view vector shifts the solar lobes but leaves cloud coordinates fixed.
    turn=node('VectorRotate','太阳方位',0,0);turn.rotation_type='Z_AXIS';link(xyz,turn.inputs['Vector'])
    drive(turn.inputs['Angle'],'default_value',s,'-az*0.0174532925199433',{'az':P})
    rotated=turn.outputs['Vector']
    for n in [center,ns['低日 · 水平切线']]+[ns['Vector Math.%03d'%i] for i in (2,3,9,10,12)]:
        assert n.inputs[0].links[0].from_socket==xyz
        link(rotated,n.inputs[0])
    sky=ns['Sky Texture'];assert not sky.inputs[0].is_linked
    link(rotated,sky.inputs[0])
    dot=ns['前半球'].outputs[0]
    # Two angular scales for the bright core and forward scattering. Keep existing fog glow.
    core=op('云隙光芯','POWER',dot,11200.,5,0)
    glow=op('冰晶辉光','POWER',dot,865.,5,1)
    wide=op('光束衰减','POWER',dot,96.,5,2)
    offset=op('相对光心','SUBTRACT',rotated,arc,1,2,True)
    tangent=op('散射方向','NORMALIZE',offset,None,2,2,True)
    noise=node('TexNoise','雾中光束',3,2);noise.noise_dimensions='3D';link(tangent,noise.inputs[0])
    for k,val in [('Scale',3.4),('Detail',2.1),('Roughness',.46)]:noise.inputs[k].default_value=val
    n=op('光束对比','SUBTRACT',noise.outputs['Fac'],.35,4,3)
    n=op('柔化光束','MULTIPLY',n,2.65,5,3,clamp=True)
    shafts=op('薄雾散射','MULTIPLY',wide,n,6,2)
    # Use the production storm-cloud mask to break up the local glow.
    cover=op('薄云透光','MULTIPLY',ns['Math.103'].outputs[0],.48,4,5)
    cover=op('云影下限','ADD',cover,.52,5,5,clamp=True)
    mix=op('云隙调节','MULTIPLY',cover,0.,6,5)
    drive(mix.node.inputs[1],'default_value',s,'h*g*min(1.0,az)/5.0',{'h':H,'az':P,'g':G})
    slot=ns['11 · 迎塔逆光'].inputs[2];prev=slot.links[0].from_socket
    for i,(title,mask,rgb) in enumerate([('云中辉光',shafts,(5.4,3.65,1.97)),('暖色光晕',glow,(10.5,6.83,3.83)),('透云光芯',core,(115.,81.,48.))]):
        val=op(title+'遮罩','MULTIPLY',mask,mix,7,i)
        rgbnode=node('MixRGB',title,8+i,0);rgbnode.blend_type='ADD'
        link(val,rgbnode.inputs[0]);link(prev,rgbnode.inputs[1])
        rgbnode.inputs[2].default_value=(*rgb,1.);prev=rgbnode.outputs[0]
    link(prev,slot)
    return sun

def choose(s,sun,key,frame=1486):
    s[P]=stops[key];rig['select_gain'](s,5,frame)
    nodes=s.world.node_tree.nodes
    angle=nodes['11 · 太阳方位'].inputs['Angle'].default_value
    expected=math.radians(stops[key]) if 1393<=frame<=1578 else 0.
    assert abs(angle+expected)<1e-5 and abs(sun.delta_rotation_euler.z-expected)<1e-5
    offset=Vector(nodes['迎塔 · 光心右移 12%'].inputs[1].default_value)
    from mathutils import Matrix
    halo=Matrix.Rotation(-angle,3,'Z')@offset;actual=sun.matrix_world.col[2].xyz.normalized()
    if 1393<=frame<=1578:
        assert abs(math.atan2(actual.y,actual.x)-math.radians(15)-expected)<1e-5
        assert abs(sun.data.energy-4.68)<1e-4
    def screen(ray):
        uv=world_to_camera_view(s,s.camera,s.camera.matrix_world.translation+ray*10000)
        return [round(uv.x*1280,2),round((1-uv.y)*720,2)]
    strength=nodes['11 · 云隙调节'].inputs[1].default_value
    assert abs(strength-(1. if expected else 0.))<.001
    return dict(id=key,frame=frame,shift_deg=round(math.degrees(-angle),3),sun=list(actual),sky=list(halo),
       energy=sun.data.energy,halo_xy=screen(halo),sun_xy=screen(actual),local_glow=strength,
       camera=s.camera.name,matrix=list(map(list,s.camera.matrix_world)),lens=s.camera.data.lens,
       exposure=s.view_settings.exposure,shutter=s.render.motion_blur_shutter)

def render(s,sun,order):
    cfg=s.render;c=s.cycles
    cfg.engine='CYCLES';c.device='CPU';cfg.resolution_percentage=100;cfg.resolution_x=1280;cfg.resolution_y=720
    cfg.use_border=False;cfg.use_sequencer=False;cfg.use_persistent_data=True;cfg.compositor_device='CPU'
    cfg.threads_mode='FIXED';cfg.threads=6
    c.samples=4;c.use_adaptive_sampling=False;c.use_light_tree=False;c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_use_gpu=False
    c.use_auto_tile=False
    cfg.image_settings.file_format='PNG';cfg.image_settings.color_mode='RGB';cfg.image_settings.color_depth='8';cfg.image_settings.compression=25
    assert cfg.use_motion_blur and cfg.use_compositing and abs(s.view_settings.exposure-.08)<.001
    for key in order:
        out=R/f'T09-1486-{key}.png'
        if out.exists() and out.with_suffix('.json').exists():continue
        rec=choose(s,sun,key)
        rec.update(source=bpy.data.filepath,spp=c.samples,seed=c.seed,volume_biased=c.volume_biased,device=c.device,threads=cfg.threads)
        cfg.filepath=str(out);start=time.monotonic()
        print('START',key,rec,flush=True)
        assert 'FINISHED' in bpy.ops.render.render(write_still=True)
        rec.update(seconds=time.monotonic()-start,sha256=hashlib.sha256(out.read_bytes()).hexdigest())
        out.with_suffix('.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding='utf8')
        print('SAVED',key,rec['seconds'],flush=True)

if __name__=='__main__':
    mode=sys.argv[-1];s=bpy.context.scene
    assert not bpy.data.libraries and s.camera.name.startswith('T09')
    sun=install(s)
    if mode=='build':
        assert not objfile.exists()
        print('READY',choose(s,sun,'C'),flush=True)
        note=bpy.data.texts.new('11 / 太阳位置与云隙辉光')
        note.write('联合 08，第 1486 帧，5 倍暮光。场景自定义属性 → '+P+'。单位为度。0 原位，A 3，B 5.5，C 6.5，D 8，E 11.8。仅 1393 至 1578 帧生效。通过「'+H+'」调整云隙高光，0 关闭。调回原位会自动关闭新增光晕。')
        bpy.context.preferences.filepaths.save_version=0
        assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(objfile),compress=True,copy=True,relative_remap=True)
        print('BUILT',objfile,flush=True)
    elif mode.startswith('verify'):
        assert Path(bpy.data.filepath).resolve()==objfile.resolve() and s[P]==6.5 and s[G]==5
        data=[choose(s,sun,k) for k in stops]+[choose(s,sun,'E',f) for f in (1392,1393,1578,1579)]
        assert all(a['halo_xy'][0]>b['halo_xy'][0] and a['sun_xy'][0]>b['sun_xy'][0] for a,b in zip(data[:5],data[1:6]))
        (R/'重开验证.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
        print('VERIFIED',[(r['id'],r['frame'],r['halo_xy'],r['sun_xy']) for r in data],flush=True)
        if mode[6:]:render(s,sun,mode[6:])
    else:render(s,sun,mode)
