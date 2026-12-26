"""R20.2 read-only scout. python -B work/scout_storyboard_angles.py probe inspect 01 02 03 04 05 06 finish
Set TEMP and TMP to D:/alpine-mega-arch/.tmp. One background process per camera.
"""
import datetime, json, math, os, sys, time, hashlib, subprocess, shutil
from pathlib import Path
ROOT=Path('D:/alpine-mega-arch')
BASE=ROOT/'outputs/Alpine_Transit_30s'
OUT=BASE/'angles_r20_scout'
SOURCE=BASE/'MX_assets_r20_blizzard.blend'
TMP=ROOT/'.tmp'
WORK=ROOT/'work'
BLENDER=Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
GUARD=TMP/'before.json'
assert __debug__ and all(Path(os.environ[k]).resolve()==TMP for k in ('TEMP','TMP'))
assert all(p.resolve()==p for p in (ROOT,OUT,SOURCE,TMP,WORK))

def write(p,data):
    assert p.resolve().parent in (OUT,TMP) and p.suffix=='.json'
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')

def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))

def snapshot():
    paths=sorted(BASE.glob('MX_assets_r*.blend'))
    assert len(paths)==9 and SOURCE in paths
    paths += [WORK/('render_angles_r%d.py'%i) for i in (17,19)]
    result={}
    for p in paths:
        assert p.resolve()==p
        st=p.stat()
        s,ns=divmod(st.st_mtime_ns,10**9)
        stamp=datetime.datetime.fromtimestamp(s,datetime.timezone.utc)
        result[str(p)]=dict(bytes=st.st_size,utc=f'{stamp:%Y-%m-%dT%H:%M:%S}.{ns//100:07}Z',mtime_ns=st.st_mtime_ns)
    return result

def launch():
    TMP.mkdir(exist_ok=True)
    assert not TMP.is_junction() and not TMP.is_symlink()
    if not GUARD.exists():
        assert not any(TMP.iterdir()), 'Existing temporary workspace'
        write(GUARD,snapshot())
    before=read(GUARD)
    assert before==snapshot()
    OUT.mkdir(exist_ok=True)
    for key in ('TEMP','TMP','TMPDIR','USERPROFILE','APPDATA','LOCALAPPDATA','HOME','XDG_CACHE_HOME',
                'BLENDER_USER_RESOURCES','BLENDER_USER_CONFIG','BLENDER_USER_DATAFILES','BLENDER_USER_SCRIPTS',
                'BLENDER_USER_EXTENSIONS','CUDA_CACHE_PATH','OPTIX_CACHE_PATH','OIIO_CACHE_PATH','BLENDER_USER_CACHE',
                'XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_STATE_HOME'):
        d=TMP if key in ('TEMP','TMP','TMPDIR') else TMP/key.lower()
        d.mkdir(exist_ok=True)
        os.environ[key]=str(d)
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    for mode in sys.argv[1:]:
        if mode=='finish':
            finish(before)
            break
        assert mode in ('probe','inspect','01','02','03','04','05','06','check','readback')
        args=[str(BLENDER),'-b','--factory-startup','--offline-mode','--disable-autoexec',
              '--python-exit-code','9',str(SOURCE),'-P',str(Path(__file__).resolve()),'--',mode]
        print('Blender',mode,flush=True)
        with (TMP/'scout.log').open('wb') as f:
            result=subprocess.run(args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        print((TMP/'scout.log').read_text(encoding='utf-8',errors='replace')[-1350:],flush=True)
        assert before==snapshot()
        result.check_returncode()

if '--' in sys.argv:
    import bpy
    from mathutils import Vector as V, Matrix, Euler
    from bpy_extras.object_utils import world_to_camera_view
    D,S,O,C=bpy.data,bpy.context.scene,bpy.data.objects,bpy.context
    assert bpy.app.version==(5,3,1) and bpy.app.background and Path(D.filepath).resolve()==SOURCE
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    assert not C.preferences.filepaths.use_scripts_auto_execute and snapshot()==read(GUARD)
    C.preferences.filepaths.use_auto_save_temporary_files=False
    C.preferences.filepaths.temporary_directory=str(TMP)
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    MODE=sys.argv[sys.argv.index('--')+1]

def vec(v,n=5): return [round(x,n) for x in v]

def box(o):
    pts=[o.matrix_world@V(v) for v in o.bound_box]
    return [V(tuple(fn(c) for c in zip(*pts))) for fn in (min,max)]

def part(o):
    return [o.name,o.type,','.join(c.name for c in o.users_collection),o.parent.name if o.parent else '',
            o.active_material.name if o.active_material else '',vec(o.matrix_world.translation,3),
            *[vec(x,3) for x in box(o)],len(o.data.polygons) if o.type=='MESH' else 0,o.hide_render]

def probe():
    S.frame_set(438)
    print('SCENE',bpy.app.tempdir,len(O),len(S.objects),S.render.resolution_x,S.render.resolution_y,flush=True)
    write(TMP/'objects.json',[part(o) for o in S.objects])
    print('COLS',[(c.name,len(c.objects)) for c in D.collections],flush=True)
    for f in [182,286,438,505,666]:
        S.frame_set(f)
        c=S.camera
        print('CAMERA',f,c.name,c.data.lens,c.data.sensor_width,c.data.clip_start,c.data.clip_end,c.data.dof.focus_distance,vec(c.matrix_world.translation),vec(-c.matrix_world.col[2].xyz),flush=True)
        print('FLIGHT',f,[(n,vec(O[n].matrix_world.translation),vec(O[n].matrix_world.to_euler())) for n in ('Atlas','Kestrel.0') if n in O],flush=True)
    print('COMP',[(n.name,n.type) for n in S.compositing_node_group.nodes],flush=True)
    print('FX',[(m.name,[n.type for n in m.node_tree.nodes if n.type in ('BSDF_TRANSPARENT','VOLUME_SCATTER','PRINCIPLED_VOLUME')]) for m in D.materials if m.node_tree and any(n.type in ('BSDF_TRANSPARENT','VOLUME_SCATTER','PRINCIPLED_VOLUME') for n in m.node_tree.nodes)],flush=True)

def main():
    if '--' not in sys.argv: launch()
    elif MODE=='probe': probe()
    elif MODE=='inspect': inspect()
    elif MODE=='check': check()
    elif MODE=='readback': readback()
    else: render(MODE)

def fx(o):
    if o.type=='VOLUME': return True
    if any(c.name.startswith(('07 ','24 ','26 ','44 ','55 ','67 ','96 ','R18 /','R20 /')) for c in o.users_collection): return True
    m=o.active_material
    return bool(m and m.name.startswith(('trail','Soft-focus flake','Aircraft ice crystals','MX / wind ','cloud','Blowing snow /','Ice / SnowBanner','Ice / Entrained ice')))

def hide_effects(for_render=False):
    old=[]
    for o in S.objects:
        if fx(o) or (for_render and o.type=='LIGHT'):
            old.append((o,o.hide_viewport))
            if for_render:
                o.driver_remove('hide_render')
                o.hide_render=True
            o.hide_viewport=True
    C.view_layer.update()
    return old

def cast(pos,direction,limit=6000.):
    p=V(pos)
    hit,q,n,i,ob,mat=S.ray_cast(C.evaluated_depsgraph_get(),p,V(direction).normalized(),distance=limit)
    if not hit: return None
    return dict(object=ob.name,point=vec(q),meters=round((q-p).length,5),normal=vec(n,4))

axes=[(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]
def walls(pos):
    return {k:cast(pos,d,160) for k,d in zip(('east','west','north','south','up','down'),axes)}

def inspect():
    old=hide_effects()
    print('EFFECTS',len(old),flush=True)
    path=[]
    for f in range(485,536):
        S.frame_set(f)
        atlas=O['Atlas']
        nose=box(O['Atlas / main pressure shell'])[1].x
        path.append(dict(frame=f,origin=vec(atlas.matrix_world.translation),shell_front_x=nose))
    write(TMP/'path.json',path)
    print('PATH',path[::5],flush=True)
    S.frame_set(485)
    points=[(-32,-384,80),(-24,-390,76),(-58,-384,84),(-68,-384,81),(-1250,-663,409)]
    data={}
    for p in points:
        data[str(p)]=walls(p)
        print('WALLS',p,data[str(p)],flush=True)
    for y,z in [(-384,94),(-384,96),(-400,94),(-413,82),(-415,82),(-355,82),(-354,82),(-388,76),(-394,73),(-384,73)]:
        p=(-73,y,z)
        data[str(p)]=cast(p,(1,0,0),80)
        print('GATE',p,data[str(p)],flush=True)
    write(TMP/'room.json',data)
    print('LIGHTS',[(x.name,vec(x.matrix_world.translation)) for x in S.objects if x.type=='LIGHT' and x.matrix_world.translation.z>210],flush=True)
    print('CAM DOF',[(x.name,x.data.dof.use_dof,x.data.dof.aperture_fstop) for x in S.objects if x.type=='CAMERA'],flush=True)
    print('FX HIDE',[(x.name,x.hide_render) for x,_ in old if x.type=='MESH'][:55],flush=True)
    for obj,hidden in old: obj.hide_viewport=hidden
    C.view_layer.update()

SHOTS={
    '01':('scout01_N01_cable_clamp_macro',182,.30,'M02',85,2.2,(-185.3,-28.78,243.99),(-177.425,-29.945,246.698)),
    '02':('scout02_N02A_outpost_scale',666,.26,'M06',32,3.2,(-1250.7,-661.35,411.8),(-1235.314,-654.323,407.05)),
    '03':('scout03_N02B_underarch_lowangle',286,.42,'M03',18.5,5.6,(-263,-540,7),(0,-35,339)),
    '04':('scout04_N03_b07_inside_reverse',524,.34,'M05',35,2.4,(-8.3,-386.5,74.52),(-65.5,-384,80.65)),
    '05':('scout05_N04_atlas_nacelle_cu',438,.34,'M04',65,2.2,(-183,-395.2,83.95),(-149.1,-391.35,82.65)),
    '06':('scout06_M06_clay_wireframe',666,.26,None,None,None,None,None)}

def direction(code,p,t):
    if code=='05':
        yaw,pitch=map(math.radians,(12.7,-2.03))
        return V((math.cos(yaw),math.sin(yaw),math.tan(pitch))).normalized()
    if code=='02':
        yaw,pitch=map(math.radians,(45.2,-11.0))
        return V((math.cos(yaw),math.sin(yaw),math.tan(pitch))).normalized()
    return (t-p).normalized()

def survey(code):
    stem,frame,shutter,rig,lens,stop,loc,target=SHOTS[code]
    S.frame_set(frame)
    old=hide_effects()
    hidden={ob.name for ob,_ in old}
    for ob,_ in old:
        if ob.name.startswith('R20 / Pelting'): ob.driver_remove('hide_viewport')
        ob.hide_viewport=True
    C.view_layer.update()
    if loc:
        p,t=V(loc),V(target)
        d=direction(code,p,t)
    else:
        p,d=S.camera.matrix_world.translation,-S.camera.matrix_world.col[2].xyz
        t=p+d*1400
    # AABBs of evaluated geometry include the generated profile instances.
    broad=[]
    checked=0
    dg=C.evaluated_depsgraph_get()
    for inst in dg.object_instances:
        obj=inst.object
        if obj.type not in {'MESH','CURVE','SURFACE','FONT'} or obj.hide_render or obj.name in hidden: continue
        checked+=1
        mat=inst.matrix_world
        # Point in local bounds with full instance transform (not just emitter bounds).
        local=mat.inverted_safe()@p
        if all(min(x)<=v<=max(x) for x,v in zip(zip(*obj.bound_box),local)):
            if obj.name not in broad: broad.append(obj.name)
    print('BOUND',code,checked,broad[:15],flush=True)
    clear=walls(p)
    center=d.copy()
    hit=cast(p,center)
    focus=cast(p,t-p)
    print('RAY',code,'axis',hit,'focus',focus,'local',[(k,x['meters'] if x else None) for k,x in clear.items()],flush=True)
    details={}
    if code=='04':
        mat=D.materials['MX / cockpit coated glass']
        n=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        diag={}
        for s in n.inputs:
            if not s.enabled: continue
            value=s.default_value
            diag[s.name]=value if isinstance(value,(float,int,str)) else list(value)
        details['cockpit_material']=diag
    if code=='01':
        for name in ('Cable collar bolt 0110','Cable collar top plate 0110','Cable compression collar 0110','Locked coil strand.022'):
            ob=O[name]
            details[name]=dict(bounds=[vec(v) for v in box(ob)],radius=getattr(ob.data,'bevel_depth',None))
        for i,z in enumerate((246.698,246.9,247.15,247.27)):
            q=V((-177.425,-30.1,z))
            details['sample_%d'%i]=cast(p,q-p)
    if code=='04':
        for z in (80.9,81.2,81.5,81.8,82.1,82.4,82.7,83.):
            q=V((-65.9,-384,z))
            details[str(z)]=cast(p,q-p)
        details['cockpit_shader']=[(n.name,n.type) for n in D.materials['MX / cockpit coated glass'].node_tree.nodes]
        for o in S.objects:
            if o.type=='LIGHT' and (o.matrix_world.translation-V((-65,-384,81))).length<25:
                details[o.name]=dict(world=vec(o.matrix_world.translation),energy=o.data.energy,color=vec(o.data.color),type=o.data.type)
    if code=='05':
        for n in ('Stencil / AX 218','Duct / bellmouth','Atlas / main pressure shell'):
            lo,hi=box(O[n])
            details[n]=dict(bounds=[vec(lo),vec(hi)],ray=cast(p,(lo+hi)*.5-p))
    near_hits=[]
    for a in (-1,0,1):
        for b in (-1,0,1):
            for c in (-1,0,1):
                if not (a or b or c): continue
                q=cast(p,(a,b,c),.48)
                if q: near_hits.append(q)
    audit=dict(diagnostics=details,bounds_tested=checked,bounds_containing_point=broad,axis_survey_160m=clear,
               rays_within_0_48m=near_hits,center_ray=hit,target_ray=focus,aim_point=vec(t),
               optical_axis=vec(d,9),pitch_deg=round(math.degrees(math.asin(d.z)),5))
    for ob,h in old: ob.hide_viewport=h
    C.view_layer.update()
    return p,d,audit

def check():
    data={}
    for code in SHOTS:
        p,d,a=survey(code)
        data[code]=a
        write(TMP/'check.json',data)


def pelting(cam,code,rig):
    active=[]
    for o in D.collections['R20 / Blizzard Pelting'].objects:
        on=rig in o.name and not (code=='04' and o.name.endswith('/ Near'))
        for prop in ('hide_viewport','hide_render'):
            o.driver_remove(prop)
            setattr(o,prop,not on)
        if on:
            o.parent=cam
            o.matrix_parent_inverse=Matrix.Identity(4)
            o.matrix_basis=Matrix.Identity(4)
            active.append(o.name)
            if code=='04':
                # The 6–35 m cloud is in camera space. Move its trajectories downrange
                # in GN, before camera transform. Clip the result at the surveyed door.
                tree=o.modifiers['R20_Flight'].node_group
                final=tree.nodes['R20_Stable topology'].inputs['Position']
                add=tree.nodes.new('ShaderNodeVectorMath')
                add.operation='ADD'
                # Widen the projected band at the door, keeping the actual flake axes unchanged.
                pos=tree.nodes['R20_Worldline'].inputs[0]
                spread=tree.nodes.new('ShaderNodeVectorMath')
                spread.operation='MULTIPLY'
                tree.links.new(pos.links[0].from_socket,spread.inputs[0])
                spread.inputs[1].default_value=(2.55,2.4,1)
                tree.links.new(spread.outputs[0],pos)
                tree.links.new(final.links[0].from_socket,add.inputs[0])
                add.inputs[1].default_value=(0,0,-(cam.location.x+65.1))
                tree.links.new(add.outputs[0],final)
                # Restore apparent flake size at the new projection depth.
                original=tree.nodes['R20_Ice size'].inputs['Vector']
                scale=tree.nodes.new('ShaderNodeVectorMath')
                scale.operation='SCALE'
                tree.links.new(original.links[0].from_socket,scale.inputs[0])
                scale.inputs['Scale'].default_value=3.35
                tree.links.new(scale.outputs[0],original)
                m=o.active_material
                m.node_tree.nodes['R20_Layer overlap'].inputs['From Min'].default_value=cam.location.x+90
                m.node_tree.nodes['R20_Layer overlap'].inputs['From Max'].default_value=cam.location.x+101
    assert len(active)==(1 if code=='04' else 2)
    if code=='04':
        for m in D.materials:
            if not m.node_tree: continue
            if m.name.startswith(('MX / R20 Driving Snow','MX / wind snow','MX / wind grit','Aircraft ice crystals','Soft-focus flake')):
                tree=m.node_tree
                out=next((n for n in tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None)
                if not out or not out.inputs['Surface'].is_linked: continue
                geo=tree.nodes.new('ShaderNodeNewGeometry')
                sep=tree.nodes.new('ShaderNodeSeparateXYZ')
                tree.links.new(geo.outputs['Position'],sep.inputs[0])
                cmp=tree.nodes.new('ShaderNodeMath')
                cmp.operation='LESS_THAN'
                tree.links.new(sep.outputs[0],cmp.inputs[0])
                cmp.inputs[1].default_value=-65.05
                mix=tree.nodes.new('ShaderNodeMixShader')
                tree.links.new(cmp.outputs[0],mix.inputs[0])
                tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
                tree.links.new(out.inputs['Surface'].links[0].from_socket,mix.inputs[2])
                tree.links.new(mix.outputs[0],out.inputs['Surface'])
    C.view_layer.update()
    return active

def optics(cam):
    dof=cam.data.dof
    return dict(camera=cam.name,frame=S.frame_current,location=list(cam.matrix_world.translation),
                rotation=list(cam.matrix_world.to_euler('XYZ')),quaternion_wxyz=list(cam.matrix_world.to_quaternion()),
                matrix_world=[list(row) for row in cam.matrix_world],lens=cam.data.lens,sensor_width=cam.data.sensor_width,
                shift=[cam.data.shift_x,cam.data.shift_y],fstop=dof.aperture_fstop,dof=dof.use_dof,
                focus_distance=dof.focus_distance,clip=[cam.data.clip_start,cam.data.clip_end])

def configure(shutter):
    sys.path.insert(0,str(WORK))
    from render_angles_r19 import configure_cycles_gpu,setup_format
    backend,gpus=configure_cycles_gpu(S)
    assert len(gpus)==1 and '2070 SUPER' in gpus[0] and backend=='CUDA'
    for v in D.volumes:
        assert v.grids.load() and 'density' in v.grids
    assert len(D.volumes)==17
    r,cy=S.render,S.cycles
    r.resolution_x,r.resolution_y,r.resolution_percentage=960,540,100
    r.use_motion_blur=True
    r.motion_blur_shutter=shutter
    cy.samples=16
    cy.use_adaptive_sampling=True
    cy.adaptive_threshold=.02
    cy.use_denoising=True
    cy.denoiser='OPENIMAGEDENOISE'
    cy.denoising_input_passes=next(k.identifier for k in cy.bl_rna.properties['denoising_input_passes'].enum_items if 'ALBEDO' in k.identifier and 'NORMAL' in k.identifier)
    cy.use_auto_tile=True
    cy.tile_size=512
    setup_format(S,'PNG8')
    return dict(backend=backend,gpu=gpus,version=bpy.app.version_string,vdb=len(D.volumes),temp=bpy.app.tempdir,
                resolution=[960,540],spp=cy.samples,denoiser=cy.denoiser,adaptive_threshold=.02,
                use_motion_blur=r.use_motion_blur,shutter=shutter,tile=cy.tile_size,format=['PNG8','JPEG95'])

def render(code):
    stem,frame,shutter,rig,lens,stop,loc,target=SHOTS[code]
    settings=configure(shutter)
    S.frame_set(frame)
    original=optics(S.camera)
    p,d,audit=survey(code)
    assert not audit['rays_within_0_48m'] and audit['target_ray']
    extra={}
    if loc:
        for mark in S.timeline_markers: mark.camera=None
        cam=O.new('Scout / '+stem,D.cameras.new(stem))
        S.collection.objects.link(cam)
        cam.location=p
        cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
        cam.data.lens=lens
        cam.data.clip_start=.08
        cam.data.clip_end=68000
        cam.data.dof.use_dof=True
        cam.data.dof.aperture_fstop=stop
        point=V(audit['target_ray']['point'])
        if code=='05':
            assert audit['target_ray']['meters']<42, audit
            extra['stencil_center_world']=vec(O['Stencil / AX 218'].matrix_world.translation)
        cam.data.dof.focus_distance=(point-p).dot(d)
        S.camera=cam
        extra['pelting']=pelting(cam,code,rig)
        S.frame_set(frame)
        extra['focus_pixel']=pixel(cam,point)
        if code=='03':
            kestrel=O['Kestrel.0'].matrix_world.translation
            extra['Kestrel_0']={'world':vec(kestrel),'pixel':pixel(cam,kestrel)}
        if code=='05': extra['stencil_pixel']=pixel(cam,O['Stencil / AX 218'].matrix_world.translation)
        assert S.camera==cam
    else:
        cam=S.camera
        assert cam.name=='M06  /  The crossing'
        extra['clay']=clay()
        C.view_layer.update()
        assert original==optics(cam)
    meta=dict(stem=stem,**optics(cam),**extra,settings=settings,clearance=audit,source_camera=original)
    if MODE=='readback':
        meta.update(png=str(OUT/(stem+'.png')),jpg=str(OUT/(stem+'.jpg')))
        write(TMP/(code+'.json'),meta)
        print('READBACK',code,audit['target_ray']['object'],meta['focus_distance'],flush=True)
        return
    print('SCOUT',code,meta,flush=True)
    write(TMP/(code+'-setup.json'),meta)
    png=OUT/(stem+'.png')
    jpg=OUT/(stem+'.jpg')
    S.render.filepath=str(png)
    start=time.monotonic()
    assert 'FINISHED' in bpy.ops.render.render(write_still=True)
    assert S.camera==cam and S.frame_current==frame
    from render_angles_r19 import save_jpg_copy
    save_jpg_copy(S,png,jpg,quality=95)
    meta.update(seconds=round(time.monotonic()-start,2),png=str(png),jpg=str(jpg))
    write(TMP/(code+'.json'),meta)
    print('SAVED',code,png,meta['seconds'],flush=True)

def pixel(cam,p):
    q=world_to_camera_view(S,cam,V(p))
    return [round(960*q.x,2),round(540*(1-q.y),2)]

def clay():
    hidden=hide_effects(True)
    w=D.worlds.new('Scout / Overcast cyclorama')
    w.use_nodes=True
    bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs['Color'].default_value=(.77,.815,.89,1)
    bg.inputs['Strength'].default_value=.78
    S.world=w
    key=D.lights.new('Scout / Broad neutral key','SUN')
    key.energy=3.45
    key.color=(1,.985,.965)
    key.angle=math.radians(14)
    sun=O.new(key.name,key)
    S.collection.objects.link(sun)
    sun.rotation_euler=V((.42,-.75,-.84)).to_track_quat('-Z','Y').to_euler()
    mat=D.materials.new('Scout / Porcelain and graphite')
    mat.use_nodes=True
    nt=mat.node_tree
    nt.nodes.clear()
    def node(typ,x,y):
        obj=nt.nodes.new('ShaderNode'+typ)
        obj.location=(x,y)
        return obj
    link=nt.links.new
    ao=node('AmbientOcclusion',-760,160)
    ao.inputs['Distance'].default_value=6
    ao.samples=6
    ao.inputs['Color'].default_value=(.66,.69,.73,1)
    wire=node('Wireframe',-760,-120)
    wire.use_pixel_size=True
    wire.inputs['Size'].default_value=.54
    strength=node('Math',-500,-150)
    strength.operation='MULTIPLY'
    strength.inputs[1].default_value=.105
    link(wire.outputs[0],strength.inputs[0])
    blend=node('MixRGB',-250,80)
    link(strength.outputs[0],blend.inputs[0])
    link(ao.outputs['Color'],blend.inputs[1])
    blend.inputs[2].default_value=(.082,.098,.121,1)
    shader=node('BsdfPrincipled',0,50)
    shader.inputs['Roughness'].default_value=.56
    link(blend.outputs[0],shader.inputs['Base Color'])
    link(shader.outputs[0],node('OutputMaterial',330,60).inputs['Surface'])
    for layer in S.view_layers: layer.material_override=mat
    # Preserve the same tiny optical dispersion/fit used by the reference,
    # with no glare, grading, vignette or grain in the compositing path.
    tree=S.compositing_node_group
    lens=tree.nodes['R19_S5_ChromaticAberration']
    tree.links.new(tree.nodes['Render Layers'].outputs['Image'],lens.inputs['Image'])
    tree.links.new(lens.outputs['Image'],tree.nodes['Group Output'].inputs[0])
    S.view_settings.exposure=.45
    return dict(override=mat.name,hidden_count=len(hidden),all_volumes_hidden=all(o.hide_render for o in S.objects if o.type=='VOLUME'),
                clay=[.66,.69,.73],roughness=.56,ao_distance=6,wire_px=.54,wire_weight=.105,
                lighting='neutral world 0.78, sun 3.45 / 14 deg',compositor='original lens node only, no bloom or grain')

def check_images(row):
    from PIL import Image, ImageStat, ImageChops
    pair=[]
    result={}
    for ext in ('png','jpg'):
        path=Path(row[ext])
        assert path.resolve()==OUT/(row['stem']+'.'+ext)
        with Image.open(path) as img:
            img.load()
            assert img.size==(960,540) and img.mode=='RGB'
            assert img.format==('PNG' if ext=='png' else 'JPEG')
            if ext=='png': assert path.read_bytes()[24]==8
            assert min(ImageStat.Stat(img).stddev)>2
            pair.append(img.copy())
            result[ext]={'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                         'mean_rgb':vec(ImageStat.Stat(img).mean,3)}
    result['mean_abs_rgb_difference']=vec(ImageStat.Stat(ImageChops.difference(*pair)).mean,3)
    assert max(result['mean_abs_rgb_difference'])<7
    return result

def finish(before):
    assert snapshot()==before and len(before)==11
    data={}
    for code,params in SHOTS.items():
        a=read(TMP/(code+'.json'))
        assert a['stem']==params[0] and a['frame']==params[1] and a['settings']['shutter']==params[2]
        assert a['settings']['resolution']==[960,540] and a['settings']['spp']==16
        assert a['settings']['backend']=='CUDA' and a['settings']['denoiser']=='OPENIMAGEDENOISE'
        if code!='06':
            assert math.dist(a['location'],params[6])<.001 and abs(a['lens']-params[4])<.001
            assert abs(a['fstop']-params[5])<.001 and a['dof']
            assert all(params[3] in obj for obj in a['pelting'])
            x,y=a['focus_pixel']
            assert 0<x<960 and 0<y<540
        else:
            assert all(a[k]==v for k,v in a['source_camera'].items())
        assert a['clearance']['rays_within_0_48m']==[]
        if 'seconds' not in a:
            a['settings']['temp']=str(TMP)
            a['metadata_source']='???????????????????????????'
        a['validation']=check_images(a)
        a['review']=REVIEWS[code]
        a['clearance']['local_rays_clear']=True
        a['clearance']['visual_check']='??????????????????????'
        data[code]=a
    reference=BASE/'angles_r20_blizzard/angle06_master_panorama_r20.png'
    ref=read(reference.with_suffix('.json'))
    assert all(ref[k]==data['06']['settings'][k] for k in ('resolution','shutter','use_motion_blur') if k in ref)
    assert ref['frame']==666 and ref['camera']==data['06']['camera'] and ref['motion_blur']
    data['06']['alignment']=dict(reference=str(reference),source_sha256=hashlib.sha256(reference.read_bytes()).hexdigest(),
        same_camera_matrix_lens_shift_frame=True,render_dimensions_match=True,original_lens_compositor=True,
        note='原相机动画与光学投影保留。材质、气氛与照明改变，比较的是几何位置。')
    path=read(TMP/'path.json')
    room=read(TMP/'room.json')
    gate=room['(-73, -384, 94)']['point'][0]
    assert len(path)==51
    for row in path: row['front_minus_fascia_m']=round(row['shell_front_x']-gate,6)
    closest=min(path,key=lambda r:abs(r['front_minus_fascia_m']))
    assert closest['frame']==data['04']['frame']
    report=dict(source=str(SOURCE),script=str(Path(__file__).resolve()),
        units='世界坐标单位为米。rotation 为 XYZ 欧拉弧度，lens 为毫米。像素坐标原点在画面左上角。',
        method='每张图独立后台加载原工程。相机架设前检查求值后实例的局部包围盒，排除体积和粒子，使用 scene.ray_cast 测六轴、26 条 0.48 米短射线、中心线和焦点线。地形的大包围盒覆盖空域，以实际表面射线和成图复核。',
        focus='焦平面距离为首个命中点在光轴上的投影。侧向主体的斜距另见 target_ray.meters。M06 沿用关闭的景深，10 米为未启用的存储值。',
        shots=data,b07=dict(probe_frame=485,room_rays=room,measured_path=path,nearest=closest,fascia_x=gate,
            method='沿正 X 测外门楣和通道，逐帧读取主压力壳世界包围盒最大 X，按与外门楣的距离绝对值最小选帧。',
            floor_z=72.5,ceiling_z=90.5,side_y=[-411,-357],back_panel_x=-4.9105),
        protected=dict(before=before,after=snapshot(),count=11,unchanged=True))
    assert report['protected']['after']==before
    write(OUT/'scout_report.json',report)
    assert read(OUT/'scout_report.json')['protected']['before']==snapshot()
    assert TMP.resolve()==ROOT/'.tmp' and not TMP.is_symlink() and not TMP.is_junction()
    shutil.rmtree('D:/alpine-mega-arch/.tmp', ignore_errors=True)
    assert not TMP.exists() and snapshot()==before
    print('Verified 6 PNG8/JPEG95 pairs, all 11 protected files and temporary folder removal.')

REVIEWS={
    '01':dict(id='N01',decision='建议补强后用作极近特写，现版可做短切。',
        observation='首版南索 0130 顶板遮住栓头。改用西向跨、塔西南侧的 0110 号外露栓头，中心射线命中螺栓，沿线可见塔端索座、暖色虚光和斜掠雪线。螺旋绞纹、顶板棱线可辨，压环与钢索分离度弱。',
        modeling='主索半径约 0.816 米。压环外缘沿横向只比钢索多约 0.024 米。顶板只有单枚圆柱状栓头，侧面缺少垫圈、锁止细节和分缝，霜层轮廓不突出。优先加厚夹环、补对合接缝、螺母与垫片，再加迎风积冰。',
        inspection='85 mm、f/2.2 下索座和暖灯可辨，背景是轻微虚化。没有另外模拟焦外光斑。'),
    '02':dict(id='N02-A',decision='建议入选，维持当前距离。',
        observation='左侧露出避难所屋檐、暖灯、履带车和卫星碟，右侧是背光守望者与脚下长影。背包首交点斜距约 17.31 米，人高约 90 像素，画面中心穿过前景空隙。',
        modeling='34 个面对应 Wind shell 外套下摆，完整人物还包括四肢、兜帽和背包等实例。当前能读出姿态与装备，但双腿僵直、背包近似方盒，衣摆和手套缺少层次。前哨站屋檐和栏杆够用。若推进或改拍人物表演，先补肩肘轮廓、背带、衣褶与靴底接雪。'),
    '04':dict(id='N03',decision='适合反拍入港，正式近景前先处理座舱和门内构件。',
        observation='f524 主压力壳前端与外门楣 X 面相差约 7 毫米。相机离地 2.02 米，朝西略偏北，背后最近构件约 3.34 米。导引线、顶灯和两侧边框围住机体，双涵道完整。画面内未见室内飞雪或明显漏面。',
        modeling='近处地面已有板缝、导引线与反光盖板，门内侧框、侧墙可见部分和顶棚偏平，顶灯呈亮斑。建议补门框内翻边、密封条、灯槽、检修面板和顶棚横向管线。此机位仅见两侧内墙窄条，不能据此判断整间机库无漏面。',
        cockpit='机鼻亮区射线命中原版 Atlas / wraparound cockpit，玻璃材质自发光 6.7、透射 0。近看会形成整片橙白，建议优先降低自发光、补窗框分区及座舱内部层次。本轮保留原材质。',
        snow='隐藏 M05 Near，保持 MidNear 父级逆矩阵和基础矩阵为单位矩阵。仅在内存中把轨迹移至门外，按投影放宽雪场并补偿雪片尺寸，X ≥ -65.05 米处裁掉粒子。保留原场景吹雪。'),
    '06':dict(id='M06 Clay',decision='可用作 Breakdown 首层。',
        observation='塔肩、上下弦杆、桥底及山体层级清楚，环境遮蔽压住了缝隙，白模未被线框盖黑。沿用 M06 原动画、镜头与色散的画幅适配，合成器跳过泛光、暗角和颗粒。',
        modeling='960 像素下远处的钢索与细线接近亚像素，读到的主要是结构层次。右侧山洞内部较黑，撤去云海后可见山体下部竖向拉伸，若加长白模停留可局部修整山壁。')
}

REVIEWS['05']=dict(id='N04',decision='适合作为 N03 的前接镜头。当前景别可用，若要展示轮组应改拍低侧角。',
    observation='后侧斜角使 AX 218、主涵道外圈与 B07 门牌同时留在画面内。左侧远涵道作为边缘裁切，左上只带到吊机一角。主涵道在画面右半部，焦点射线命中 Fan blade.008，叶片随快门产生运动模糊。机腹下方的雪雾保留旋流。',
    modeling='AX 218 字标实际位于机尾端面，字符能读出，边缘有移动拖影。涡扇支撑、分段外壳、橙色饰条及通风格栅能支持这一近景。后舱平板和两侧重复面板还可补紧固件、接缝与局部磨损。起落架部分被机腹和卷雪遮住，无法从此图验收轮毂或液压管路。',
    retakes='首版右侧截掉涵道，第二版门牌切边。最终退至 X=-183 米并调整俯仰，保留完整主涵道与门牌。')

REVIEWS['03']=dict(id='N02-B',decision='建议入选，适合由人物尺度切到巨构仰拍。',
    observation='最终机位位于西南侧桥下山脊上方，俯仰为正 30.25 度。中心射线直达主塔约 331 米高的构件。Kestrel.0 在画面右上方，投影中心约为 (865,184)，机身完整，快门保留速度拖影。',
    modeling='低层平台和暖灯从右下方进入，塔腰与上弦没有被前景钢梁截断。双拱在透视下局部重叠，背面的斜索被塔和桥面遮住，无法在这一视角分辨全部 32 根。中远景桁架与索座足以支撑当前景别。',
    retakes='首版飞机贴近右边，次版平台横穿塔腰。第三版向西移到 X=-263 米，扩大到 18.5 毫米。')

def readback():
    # Re-evaluate final camera and geometry data for an existing set of frames, no rendering.
    inspect()
    originals={k:O[n] for k,n in zip(SHOTS,('M02  /  High wire','M06  /  The crossing','M03  /  Overtake','M05  /  Apron 07','M04  /  AX 218','M06  /  The crossing'))}
    original_visibility={o.name:bool(o.hide_viewport) for o in S.objects if fx(o)}
    for code in ('01','02','03','05','04','06'):
        S.camera=originals[code]
        S.frame_set(SHOTS[code][1])
        render(code)
        meta=read(TMP/(code+'.json'))
        assert meta['source_camera']['camera']==originals[code].name
        assert meta['source_camera']['frame']==SHOTS[code][1]
        assert Path(meta['png']).is_file() and Path(meta['jpg']).is_file()
        if code!='06':
            for obj in D.collections['R20 / Blizzard Pelting'].objects:
                obj.hide_render=obj.hide_viewport=True
            for name,vis in original_visibility.items():
                if not name.startswith('R20 / Pelting'): O[name].hide_viewport=vis
    print('METADATA_REPLAY_COMPLETE',flush=True)

if __name__=='__main__': main()
