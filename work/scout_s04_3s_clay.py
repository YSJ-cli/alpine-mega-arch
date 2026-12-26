"""S04 clay scout. Default to six review frames. 'check' only runs the geometry audit."""
import ctypes, hashlib, json, math, os, shutil, subprocess, sys, time
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT/'.tmp_s04_clay'
BASE = ROOT/'outputs/Alpine_Transit_30s'
MASTER = BASE/'MX_assets_r22_1_master_30fps.blend'
R22 = BASE/'trailer_r22'
OUT = R22/'s04_3s_clay_preview'
AUDIT = 's04_3s_clay_audit.json'
VIDEO = 'S04_3s_clay_720p_30fps.mp4'
KEY_DIR = OUT/'key_check'
KEYS = (28,29,32,54,65,90)  # one-based delivery frames
BLENDER = Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
FIRST, LAST, PASS = 235, 310, 27
STEP = (LAST-FIRST)/89
LENS = 24.
ENTRY = 29
SHUTTER = .30
ADVANCE = .97

def log(*s): print(*s, flush=True)
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def dump(p,d): p.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n',encoding='utf8')
def source(i): return FIRST+STEP*i

def protect():
    expected = read(R22/'r22_1_protected.json')['before']
    assert len(expected)==17
    expected[str(MASTER)] = read(R22/'r22_1_s04_audit.json')['master_fingerprint']
    for script in ('r22_pipeline.py','render_trailer_r22.py'):
        expected[str(ROOT/'work'/script)] = None
    results = {}
    for name, reference in expected.items():
        p = Path(name)
        assert p.resolve()==p and p.parent in (BASE,ROOT/'work')
        st = p.stat()
        with p.open('rb') as fp: sha=hashlib.file_digest(fp,'sha256').hexdigest()
        results[name]=dict(bytes=st.st_size,mtime_ns=st.st_mtime_ns,sha256=sha)
        assert reference is None or results[name]==reference, name
    return results

def isolate():
    assert ROOT==Path('D:/alpine-mega-arch') and TMP.resolve()==TMP and not TMP.is_symlink()
    assert ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x4000)
    TMP.mkdir(exist_ok=True)
    for key in ('TEMP TMP TMPDIR HOME USERPROFILE APPDATA LOCALAPPDATA XDG_CACHE_HOME XDG_CONFIG_HOME '
                'XDG_DATA_HOME XDG_STATE_HOME BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES '
                'BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE CUDA_CACHE_PATH OPTIX_CACHE_PATH '
                'OIIO_CACHE_PATH PYTHONPYCACHEPREFIX NUMBA_CACHE_DIR __GL_SHADER_DISK_CACHE_PATH').split():
        folder = TMP if key in ('TEMP','TMP','TMPDIR') else TMP/key.lower()
        folder.mkdir(exist_ok=True)
        os.environ[key]=str(folder)
    os.environ.pop('CUDA_VISIBLE_DEVICES',None)
    os.environ.update(HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='-1',
        ONEAPI_DEVICE_SELECTOR='*:cpu', CUDA_CACHE_DISABLE='0', __GL_SHADER_DISK_CACHE='0',
        HOMEDRIVE='D:', HOMEPATH=str(TMP)[2:], PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',
        OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='4',MKL_NUM_THREADS='1',OIDN_DEFAULT_DEVICE='CPU',
        OIDN_NUM_THREADS='4',PYTHONUTF8='1')

def run(args,**kw):
    return subprocess.run(args,cwd=TMP,check=True,creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS |
                          subprocess.CREATE_NO_WINDOW,**kw)

def launch(mode):
    cmd=[BLENDER,'-b','--factory-startup','--offline-mode','--disable-autoexec','--disable-crash-handler',
         '--disable-abort-handler','--python-exit-code','9','--threads','4',MASTER,'-P',Path(__file__).resolve(),
         '--',mode,'--cycles-device','OPTIX']
    with (TMP/f'{mode}.log').open('wb') as out: run(cmd,stdout=out,stderr=subprocess.STDOUT)

if 'bpy' in sys.modules:
    import bpy, numpy as np
    from mathutils import Vector as V, Quaternion as Q
    C,D = bpy.context,bpy.data
    S=C.scene
    J=D.objects['Kestrel.0']
    X,Y,Z=(V(v) for v in ((1,0,0),(0,1,0),(0,0,1)))
    rad=math.radians
    assert bpy.app.background and Path(D.filepath)==MASTER and Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    assert ctypes.windll.kernel32.GetPriorityClass(ctypes.c_void_p(-1))==0x4000
    assert 'CUDA_VISIBLE_DEVICES' not in os.environ
    assert all(Path(os.environ[k]).is_relative_to(TMP) for k in os.environ if k.startswith('BLENDER_USER_') or k in ('OPTIX_CACHE_PATH','CUDA_CACHE_PATH','HOME','USERPROFILE','LOCALAPPDATA','APPDATA'))
    assert all(Path(os.environ[k])==TMP for k in ('TEMP','TMP','TMPDIR'))
    C.preferences.filepaths.use_auto_save_temporary_files=False
    C.preferences.filepaths.temporary_directory=str(TMP)
    sys.path.insert(0,str(ROOT/'work'))
    from render_angles_r19 import configure_cycles_gpu

def seek(f): S.frame_set(int(f),subframe=f-int(f))

def clay():
    S.timeline_markers.clear()
    S.compositing_node_group=None
    r,c=S.render,S.cycles
    global backend, devices
    backend,devices=configure_cycles_gpu(S,preferred_backend='OPTIX')
    log('Cycles',backend,devices)
    assert backend=='OPTIX' and len(devices)==1 and '2070 SUPER' in devices[0]
    r.threads_mode='FIXED'; r.threads=4
    r.resolution_x,r.resolution_y,r.resolution_percentage=1280,720,100
    r.fps,r.fps_base=30,1.
    r.use_motion_blur,r.motion_blur_shutter,r.use_persistent_data=True,SHUTTER,True
    timing=c if hasattr(c,'motion_blur_position') else r
    timing.motion_blur_position='CENTER'
    r.film_transparent=False
    r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGB'; r.image_settings.color_depth='8'
    r.image_settings.compression=15
    c.samples=8; c.use_adaptive_sampling=True; c.adaptive_threshold=.05; c.use_auto_tile=True; c.tile_size=512
    c.max_bounces,c.diffuse_bounces,c.glossy_bounces,c.transmission_bounces,c.volume_bounces=3,2,1,0,0
    c.transparent_max_bounces=max(12,c.transparent_max_bounces)
    c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_use_gpu=False
    c.denoising_prefilter='FAST'
    if hasattr(c,'denoising_quality'): c.denoising_quality='FAST'
    S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'
    S.view_settings.exposure=.22; S.view_settings.gamma=1
    for vl in S.view_layers: vl.material_override=None; vl.samples=0
    S.world=D.worlds.new('S04 cool skylight'); S.world.use_nodes=True
    bg=next(n for n in S.world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs[0].default_value=(.68,.79,.96,1); bg.inputs[1].default_value=.72
    ridge=D.collections['R21 / OTS Foreground Ridge']; ridge.hide_render=ridge.hide_viewport=True
    members=set(J.children_recursive)
    for o in S.objects:
        mat=o.active_material
        if (o.type in ('VOLUME','LIGHT') or 'Pelting ' in o.name or o.get('r22_atmosphere') or
            o.name.startswith(('R21 / OTS Ridge Spindrift','Vapour trail','Crystalline wake','Kestrel_R18_','Atlas_R18_')) or
            any(col.name.startswith(('07 ','24 ','26 ','44 ','55 ','67 ','96 ','R18 /','R20 /')) for col in o.users_collection) or
            mat and mat.name.startswith(('trail','Soft-focus flake','Aircraft ice crystals','MX / wind ','cloud',
                                         'Blowing snow /','Ice / SnowBanner','Ice / Entrained ice'))):
            for k in ('hide_render','hide_viewport'):
                o.driver_remove(k); setattr(o,k,True)
    sun=D.lights.new('S04 key','SUN'); sun.energy=3.25; sun.angle=rad(7); sun.color=(1,.966,.90)
    key=D.objects.new(sun.name,sun); S.collection.objects.link(key)
    key.rotation_euler=V((.78,.36,-.88)).to_track_quat('-Z','Y').to_euler()
    def shader(name,color,glow=False):
        m=D.materials.new(name); m.use_nodes=True
        nt=m.node_tree; nt.nodes.clear()
        if glow:
            b=nt.nodes.new('ShaderNodeEmission'); b.inputs[0].default_value=(*color,1); b.inputs[1].default_value=4.4
            m.cycles.emission_sampling='NONE'
        else:
            b=nt.nodes.new('ShaderNodeBsdfPrincipled'); b.inputs['Roughness'].default_value=.55
            ao=nt.nodes.new('ShaderNodeAmbientOcclusion'); ao.samples=1; ao.inputs['Distance'].default_value=4
            ao.inputs['Color'].default_value=(*color,1); nt.links.new(ao.outputs[0],b.inputs['Base Color'])
        nt.links.new(b.outputs[0],nt.nodes.new('ShaderNodeOutputMaterial').inputs[0]); return m
    white=shader('S04 frost',(.68,.71,.75))
    slate=shader('S04 #2D3644',tuple(((t/255+.055)/1.055)**2.4 for t in (45,54,68)))
    cyan=shader('S04 exhaust',(.001,.47,1),True)
    for o in D.objects:
        if o.type not in ('MESH','CURVE','SURFACE','FONT'): continue
        if not o.material_slots: o.data.materials.append(white)
        for slot in o.material_slots:
            slot.link='OBJECT'; slot.material=slate if o in members else white
    for side in (-1,1):
        bpy.ops.mesh.primitive_cone_add(vertices=40,radius1=.06,radius2=1.13,depth=12.3)
        cone=C.object; cone.parent=J; cone.location=(-18.29,6.16*side,-.35); cone.rotation_euler.y=math.pi/2
        cone.data.materials.append(cyan); cone.visible_shadow=False; cone.visible_diffuse=False
        cone.hide_viewport=True  # exclude only the exhaust proxy from the solid ray tests
        cone.name='S04 cyan plume '+str(side)
    cam=D.objects.new('S04 dolly',D.cameras.new('S04 36mm gate')); S.collection.objects.link(cam); S.camera=cam
    cam.rotation_mode='QUATERNION'; d=cam.data; d.lens=LENS; d.sensor_fit='HORIZONTAL'; d.sensor_width=36
    d.clip_start=.12; d.clip_end=68000; d.dof.use_dof=False; d.shift_x=d.shift_y=0
    seek(source(PASS)); assert all(o.hide_render for o in S.objects if o.type=='VOLUME' or 'Pelting ' in o.name)
    assert sum(o.type=='LIGHT' and not o.hide_render for o in S.objects)==1
    log('Prepared',len(S.objects),r.engine,c.device,c.denoiser,c.denoising_prefilter,c.denoising_use_gpu)
    return cam

def render(index,directory):
    seek(source(index)); S.render.filepath=str(directory/f'f{index+1:04d}.png')
    start=time.monotonic(); bpy.ops.render.render(write_still=True)
    log('Frame',index+1,'seconds',round(time.monotonic()-start,2))


FREQ=(6.3,9.8,13.1)

def pose(anchor,i):
    # Continuous source-frame keys, including both edges of the 0.30 shutter.
    base=anchor+V((0,21*(i-PASS)/89,0))
    t=max(0.,min(1.,(i-31)/39)); ease=t*t*(3-2*t)
    yaw,pitch=rad(3.4-1.8*ease),rad(4.45+.94*ease)
    bq=V((math.sin(yaw),math.cos(yaw),math.tan(pitch))).to_track_quat('-Z','Y')
    # PASS is the original dolly anchor. The impact has an independent time origin.
    # The rise fits entirely in the first half of the entry frame's exposure.
    dt=(i-(ENTRY-1))/30
    attack=SHUTTER/(2*STEP*30)
    env=(.5+.5*math.cos(math.pi*dt/attack) if -attack<dt<0 else
         math.exp(-6.8*dt)*min(1.,(.70-dt)/.13) if 0<=dt<.70 else 0.)
    def wave(p):
        return env*sum(w*math.cos(math.tau*f*dt+p*k) for w,f,k in zip((.55,.29,.16),FREQ,(1,-1,.5)))
    pitch,yaw,roll=1.04*wave(.19),-.72*wave(-.25),1.63*wave(.09)
    shift=V((-.23*wave(.18),.215*wave(-.29),.05*wave(.56)))
    q=bq@Q(X,rad(pitch))@Q(Y,rad(yaw))@Q(Z,rad(roll))
    return base+bq@shift,q.normalized(),base,bq,dict(envelope=env,pitch_deg=pitch,yaw_deg=yaw,roll_deg=roll,
                                                     local_shift_m=list(shift),shift_m=shift.length)


# In metres in the unshaken opening camera basis. Depth, right, up, bank in degrees.
# Interpolate offsets in 3D so the aircraft rolls and pitches around its own tangent.
ARC=[(-210,-71,35,0),(-145,-57,18,0),(-42,-31,8,-5),(0,-20.4,2.6,-14),(22,-16.9,.1,-20),
     (48,-17.2,-6.2,-23),(80,-21.6,-14.4,-17),(103,-21.1,-17.1,-24),
     (129,-20.9,-14.6,-40),(161,-31.8,-5.3,-54),(198,-56,11,-50),
     (232,-80,34,-36),(270,-113,57,-21),(320,-178,81,-8)]

def curve(d):
    a=np.array(ARC,float); h=np.diff(a[:,0]); slopes=np.diff(a[:,1:],axis=0)/h[:,None]
    k=int(np.searchsorted(a[:,0],d))-1; t=(d-a[k,0])/h[k]
    m0=(slopes[k-1]+slopes[k])*.5; m1=(slopes[k]+slopes[k+1])*.5
    return a[k,1:]*(1-t*t*(3-2*t))+a[k+1,1:]*t*t*(3-2*t)+h[k]*t*(t-1)*((t-1)*m0+t*m1)

def flight(anchor,i):
    def point(j):
        base,bq=pose(anchor,0)[2:4]; d=3.78*(j-25)
        x,y,bank=curve(d)
        return base+Y*(21*j/89)+bq@V((x,y,-d)),bank
    p,bank=point(i); tangent=point(i+.04)[0]-point(i-.04)[0]
    return p,tangent.to_track_quat('X','Z')@Q(X,rad(bank)),bank

def smooth(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)

# Local +X points forward, +Y is port. All profiles inherit Kestrel.0's 0.70 scale.
FLOW=dict(parent='Kestrel.0',axis='+X',space='aircraft local',attribute='S04 falloff',
          sheath=dict(apex_x=14.18,apex_z=-.23,length=13.4,slope=.49,rounding=.67,vertical_ratio=.79,
                      center_rise=.05,fade_start=2.55),
          mist=dict(ior=1.18,rgb=[.29,.84,1.],strength=4.5,base=.031,rim=.217),
          distance_gain=dict(start_m=32.,end_m=165.,mist=1.85,thread=1.60),
          thread=dict(ior=1.19,rgb=[.33,.90,1.],strength=5.4,base=.158,rim=.14),
          # Each profile starts at the compression front and loosens downstream.
          ribbons={
              'LEX upper':dict(half_width=.72,weight=.92,points=[(13.68,.65,-.10),(12.45,1.40,.18),
                   (10.2,2.35,.46),(7.55,3.77,.64),(5.65,4.43,.88),(2.9,4.78,1.41),
                   (.2,5.12,1.89),(-3.8,5.24,2.13),(-9.3,5.04,2.23),(-14.2,4.85,2.06)]),
              'LEX lower':dict(half_width=.54,weight=.78,points=[(13.72,.59,-.48),(12.30,1.41,-.67),
                   (9.7,2.52,-.72),(7.18,3.83,-.63),(5.32,4.18,-.78),(2.12,4.4,-1.21),
                   (-1.3,4.38,-1.57),(-5.95,4.27,-1.76),(-10.4,4.16,-1.55)]),
              'wing':dict(half_width=.59,weight=.92,points=[(3.64,7.61,.38),(2.69,8.17,.20),
                   (1.13,9.78,.25),(-1.03,12.03,.17),(-2.98,14.01,.03),(-4.12,14.98,-.11),
                   (-5.47,15.51,-.19),(-8.04,15.71,-.13),(-12.55,15.88,-.20),(-17.2,16.07,-.38)])})

def flow_material(name,spec):
    mat=D.materials.new('S04 / '+name); mat.use_nodes=True
    mat.cycles.emission_sampling='NONE'
    nt=mat.node_tree; nt.nodes.clear()
    def node(kind,*values):
        n=nt.nodes.new('ShaderNode'+kind)
        for socket,v in zip(n.inputs,values):
            if isinstance(v,bpy.types.NodeSocket): nt.links.new(v,socket)
            else: socket.default_value=v
        return n
    def mathop(op,*args):
        n=node('Math',*args); n.operation=op
        return n.outputs[0]
    # The sheath is an open, two-sided sheet. Cancel the IOR inversion on its
    # reverse side so it never turns into a bright total-internal-reflection cap.
    back=node('NewGeometry').outputs['Backfacing']; eta=spec['ior']
    ior=mathop('MULTIPLY_ADD',back,1/eta-eta,eta)
    fresnel=node('Fresnel',ior).outputs[0]
    rim=mathop('MULTIPLY_ADD',mathop('SQRT',fresnel),spec['rim'],spec['base'])
    profile=node('Attribute'); profile.attribute_name=FLOW['attribute']
    alpha=mathop('MULTIPLY',rim,profile.outputs['Fac'])
    clear=node('BsdfTransparent',(1,1,1,1))
    # Increase radiance, preserving the opacity cap as the jet recedes.
    gain=FLOW['distance_gain']
    amount=node('MapRange',node('CameraData').outputs['View Distance'],gain['start_m'],gain['end_m'],
                1.,gain['mist' if spec is FLOW['mist'] else 'thread'])
    amount.clamp=True
    light=node('Emission',(*spec['rgb'],1),mathop('MULTIPLY',amount.outputs[0],spec['strength']))
    mix=node('MixShader',alpha,clear.outputs[0],light.outputs[0]); node('OutputMaterial',mix.outputs[0])
    assert spec['rim']+spec['base']<.30
    return mat

def airflow():
    mist=flow_material('sheared ice mist',FLOW['mist'])
    thread=flow_material('condensation threads',FLOW['thread'])
    created=[]
    def surface(name,mat,rows,cols,sample,wrap=False):
        verts=[]; weights=[]; faces=[]
        for i in range(rows+1):
            for j in range(cols):
                point,weight=sample(i/rows,j/(cols if wrap else cols-1))
                verts.append(point); weights.append(min(1.,max(0.,weight)))
                if i and (j+1<cols or wrap):
                    a=i*cols+j; b=i*cols+(j+1)%cols
                    faces.append((a-cols,a,b,b-cols))
        mesh=D.meshes.new('S04 / '+name); mesh.from_pydata(verts,[],faces); mesh.update()
        mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
        field=mesh.attributes.new(FLOW['attribute'],'FLOAT','POINT')
        field.data.foreach_set('value',np.asarray(weights,dtype=np.float32))
        ob=D.objects.new(mesh.name,mesh); S.collection.objects.link(ob); ob.parent=J
        mesh.materials.append(mat); ob['r22_atmosphere']=True
        ob.visible_shadow=ob.visible_diffuse=ob.visible_glossy=False
        ob.visible_transmission=ob.visible_volume_scatter=False
        created.append(ob)

    s=FLOW['sheath']
    def bow(t,v):
        a=math.tau*v; d=.015+s['length']*t**1.45
        y,z=math.cos(a),math.sin(a)
        r=(s['slope']*d+s['rounding']*math.sqrt(d))*(1+.016*t*math.sin(5*a+.4*d))
        point=(s['apex_x']-d,y*r,s['apex_z']+s['center_rise']*d+s['vertical_ratio']*z*r)
        fade=smooth(t/.09)*(1-smooth((d-s['fade_start'])/(s['length']-s['fade_start'])))
        # A few narrow condensation lanes ride on the same surface as the bow.
        angle=math.asin(z)+.06*math.sin(4*t+.5*y)
        lanes=sum(g*math.exp(-((angle-a0)/w)**2) for a0,w,g in
                  ((-.97,.076,.44),(-.37,.055,.59),(.32,.072,.51),(.89,.094,.32)))
        return point,fade*(.33+.24*y*y+lanes)*(.94+.06*math.cos(13*a+3*t))
    surface('open bow shock',mist,56,192,bow,True)
    for side in (-1,1):
        for label,spec in FLOW['ribbons'].items():
            path=[V((x,side*y,z)) for x,y,z in spec['points']]
            def strip(t,v):
                u=t*(len(path)-1); k=min(int(u),len(path)-2); f=u-k
                p,q=path[k],path[k+1]
                a=(q-path[max(0,k-1)])*.5; b=(path[min(len(path)-1,k+2)]-p)*.5
                center=p.lerp(q,smooth(f))+f*(1-f)*((1-f)*a-f*b)
                across=V((.18,-.28*side,1.)).normalized()
                w=2*v-1; ripple=math.sin(11*t+side)*.09*t
                width=spec['half_width']*(.31+1.22*smooth(t/.50))
                point=center+across*(w*width)
                edge=.47*math.exp(-4*w*w)+.53*math.exp(-36*(w-ripple)**2)
                fade=smooth(t/.12)*(1-smooth((t-.49)/.51))
                return point,spec['weight']*edge*fade
            surface(f'{label} {side:+d}',thread,72,19,strip)
    C.view_layer.update()
    return created

def flight_time(i):
    # The old f0029 was empty: the evaluated delta was still 81 px left of the gate.
    # Slide along the same curve at entry, preserving both ends and the pull-up.
    return i+ADVANCE*smooth(i/26)*(1-smooth((i-29)/16))

def animate(cam):
    anchor=V((-69,-630,130))
    scale=J.matrix_world.to_scale(); J.animation_data_clear(); J.constraints.clear(); J.parent=None
    J.rotation_mode='QUATERNION'; J.scale=scale
    for i in range(-1,91):
        for off in (-SHUTTER/2,0,SHUTTER/2):
            f=source(i)+off; j=i+off/STEP
            cam.location,cam.rotation_quaternion=pose(anchor,j)[:2]
            J.location,J.rotation_quaternion=flight(anchor,flight_time(j))[:2]
            for ob in (cam,J):
                for k in ('location','rotation_quaternion'): ob.keyframe_insert(data_path=k,frame=f)
    for ob in (cam,J):
        for layer in ob.animation_data.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for key in fc.keyframe_points: key.interpolation='LINEAR'
    return anchor

def transformed(m,points):
    a=np.asarray(m)
    return points@a[:3,:3].T+a[:3,3]

def airframe_samples():
    # Use the bevelled wing, subdivided pressure hull and real navigation lenses.
    graph=C.evaluated_depsgraph_get()
    def local(name):
        ob=D.objects[name].evaluated_get(graph)
        assert ob.parent==J.evaluated_get(graph) and not ob.hide_render
        return transformed(J.matrix_world.inverted()@ob.matrix_world,np.array([v.co for v in ob.data.vertices]))
    wings=np.vstack([local('Blended delta'),local('Blended delta.001')])
    hull=local('Pressure hull')
    ring=hull[hull[:,0]>=hull[:,0].max()-.0002]
    marks={'nose':V(ring.mean(axis=0))}
    for side,sign in [('L',1),('R',-1)]:
        lens=local(f'R22 / Kestrel.0 / {side} / wingtip nav shell')
        marks[side]=V(lens[(lens[:,1]*sign).argmax()])
    return marks,wings,hull

def projected_gate(cam,cloud):
    # Signed pixel distance to the left gate, using only points in front of the near plane.
    r=S.render
    mat=cam.calc_matrix_camera(C.evaluated_depsgraph_get(),x=r.resolution_x,y=r.resolution_y)
    mat=np.asarray(mat@cam.matrix_world.inverted()@J.matrix_world)
    clip=cloud@mat[:,:3].T+mat[:,3]
    ahead=clip[:,3]>=cam.data.clip_start
    pts=clip[ahead,:2]/clip[ahead,3,None]
    gate=pts[np.abs(pts[:,1])<=1]
    if not len(gate): return dict(inside=0,rightmost_px=None)
    x=(gate[:,0]+1)*r.resolution_x/2
    return dict(inside=int(np.count_nonzero((x>=0)&(x<r.resolution_x))),rightmost_px=float(x.max()))

def check_timing(cam,anchor,wings,hull):
    probes=[]
    for i in range(ENTRY+1):
        for off in (-SHUTTER/2,0.,SHUTTER/2):
            seek(source(i)+off)
            p,q,base,bq,shake=pose(anchor,i+off/STEP)
            if i+1<ENTRY:
                assert shake['envelope']==0 and (cam.matrix_world.translation-base).length<.0002
                assert (cam.rotation_quaternion-bq).magnitude<.00001
            w=projected_gate(cam,wings); h=projected_gate(cam,hull)
            probes.append(dict(frame=i+1,source_offset=off,wing=w,nose_hull=h,shake=shake['envelope']))
            if i+1 in (ENTRY-1,ENTRY): log('Gate',probes[-1])
    first=lambda field:next(row['frame'] for row in probes if row[field]['inside'])
    onset=next(row['frame'] for row in probes if row['shake']>0)
    assert onset==first('wing')==first('nose_hull')==ENTRY
    assert next(row for row in probes if row['frame']==ENTRY and row['source_offset']==0)['wing']['inside']
    return dict(wing_first=first('wing'),hull_first=first('nose_hull'),shake_first=onset,
                advance_frames=ADVANCE,shutter_samples=probes[-12:])

def nearest_environment(rays,members,landmarks):
    # A shared GN profile also exists on the bridge. Use its instance parent and
    # world position to exclude only this aircraft from the point-to-scene test.
    from mathutils.bvhtree import BVHTree
    g=rays.graph
    attached={(inst.instance_object.original,tuple(inst.matrix_world.translation))
              for inst in g.object_instances if inst.is_instance and inst.parent and
              inst.parent.original in members and inst.instance_object}
    trees={}
    def nearest(pt):
        best=math.inf; result=None
        pos=np.array(pt)
        bounds=np.linalg.norm(np.maximum(0,np.maximum(rays.lo-pos,pos-rays.hi)),axis=1)
        for k in np.argsort(bounds):
            if bounds[k]>best: break
            orig,m=rays.items[k]
            if orig in members or (orig,tuple(m.translation)) in attached: continue
            obj=orig.evaluated_get(g)
            if obj.type=='MESH' and not len(obj.data.polygons): continue
            linear=np.array(m)[:3,:3]; metric=linear.T@linear
            if obj.type=='MESH' and np.allclose(metric,np.eye(3)*metric[0,0],rtol=1e-5,atol=1e-6):
                ok,point,_,_=obj.closest_point_on_mesh(m.inverted_safe()@pt,depsgraph=g)
                if not ok: continue
                point=m@point
            else:
                # Nonuniform scale changes the metric. Query the triangles in world space.
                if k not in trees:
                    mesh=obj.to_mesh()
                    try:
                        mesh.transform(m)
                        trees[k]=BVHTree.FromPolygons([v.co[:] for v in mesh.vertices],
                                                     [p.vertices[:] for p in mesh.polygons])
                    finally: obj.to_mesh_clear()
                point=trees[k].find_nearest(pt)[0]
                if point is None: continue
            distance=(point-pt).length
            if distance<best:
                best=distance; result=dict(distance_m=distance,object=orig.name,point=list(point))
        assert result is not None
        return result
    return {label:nearest(point) for label,point in landmarks.items()}

def audit(cam,anchor):
    # Reuse R22's evaluated instance-aware Fibonacci rays, including the moving aircraft.
    sys.path.insert(0,str(ROOT/'work'))
    from build_r22_master import SolidRays,sphere
    seek(source(ENTRY-1))
    marks,wings,hull=airframe_samples()
    timing=check_timing(cam,anchor,wings,hull)
    members=set(J.children_recursive)|{J}
    box=read(R22/'r22_1_s04_audit.json')['camera']['local_bbox']
    directions=list(sphere()); frozen={}; rows=[]
    assert len(directions)==64
    for i in range(90):
        seek(source(i)); m=J.matrix_world.copy(); c=cam.matrix_world.copy(); pos=c.translation
        p,q,base,bq,shake=pose(anchor,i); j=flight_time(i); jet,jq,bank=flight(anchor,j)
        assert (pos-p).length<.002 and (m.translation-jet).length<.002
        assert abs(c.to_quaternion().dot(q))>.999999 and abs(m.to_quaternion().dot(jq))>.999999
        gap=(m@V(np.clip(m.inverted()@pos,*box))-pos).length
        assert gap>=8,(i,gap)
        points={name:m@pt for name,pt in marks.items()}
        rays=SolidRays(C.evaluated_depsgraph_get(),frozen)
        hits=rays.cast(pos,directions,160.)
        valid=[dict(index=k,**hit) for k,hit in enumerate(hits) if hit]
        collisions=[hit for hit in valid if hit['distance_m']<=.45]
        nearest=min(valid,key=lambda h:h['distance_m'])
        scene=nearest_environment(rays,members,points)
        del rays
        assert not collisions and min(item['distance_m'] for item in scene.values())>.45,(i,collisions,scene)
        rows.append(dict(frame=i+1,frame_idx=i,src_frame=source(i),camera_location=list(pos),
                         rotation_wxyz=list(c.to_quaternion()),lens_mm=LENS,shutter=SHUTTER,
                         base_location=list(base),base_rotation_wxyz=list(bq),shake=shake,
                         kestrel=dict(name=J.name,curve_index=j,location=list(m.translation),scale=list(m.to_scale()),
                                      rotation_wxyz=list(m.to_quaternion()),bank_deg=float(bank)),
                         ray_count=len(hits),nearest=nearest,collisions=collisions,airframe_box_m=gap,
                         to_camera_m={name:(pt-pos).length for name,pt in points.items()},to_scene=scene))
        if i%10==0: log('Checked',i+1,nearest,scene)
    timing['peak']=max(rows,key=lambda r:r['shake']['envelope'])['frame']
    assert timing['peak']==ENTRY
    def closest(fn):
        return min((dict(frame=r['frame'],**fn(r)) for r in rows),key=lambda item:item['distance_m'])
    data=dict(name=cam.name,count=len(rows),timing=timing,radius_m=.45,rays=sum(r['ray_count'] for r in rows),
              collisions=sum(len(r['collisions']) for r in rows),nearest=closest(lambda r:r['nearest']),
              nearest_box=closest(lambda r:dict(distance_m=r['airframe_box_m'])),
              local_landmarks={n:list(pt) for n,pt in marks.items()},
              camera_to_landmark={n:closest(lambda r:dict(distance_m=r['to_camera_m'][n])) for n in marks},
              landmark_to_scene={n:closest(lambda r:r['to_scene'][n]) for n in marks})
    assert data['rays']==5760 and data['collisions']==0
    log('Audit',data)
    dump(TMP/'s04_720_geometry.json',dict(**data,frames=rows))
    return data

def worker(mode):
    cam=clay(); anchor=animate(cam)
    if mode=='check': return audit(cam,anchor)
    assert mode in ('keys','render')
    report=TMP/'s04_720_geometry.json'
    if not report.exists(): audit(cam,anchor)
    data=read(report)
    assert data['rays']==5760 and data['collisions']==0 and len(data['frames'])==90
    assert data['timing']['peak']==data['timing']['wing_first']==data['timing']['shake_first']==ENTRY
    for i,row in enumerate(data['frames']):
        seek(source(i))
        assert row['src_frame']==source(i) and row['shutter']==SHUTTER and row['lens_mm']==LENS
        for ob,ref,key in ((cam,row,'camera_location'),(J,row['kestrel'],'location')):
            assert (ob.matrix_world.translation-V(ref[key])).length<.0002,('Repeat check',i)
            assert (ob.matrix_world.to_quaternion()-Q(ref['rotation_wxyz'])).magnitude<.00001,('Repeat check',i)
    for ob in J.children:
        if ob.name.startswith('S04 cyan plume '): ob.hide_viewport=False
    fx=airflow()
    cloud=np.vstack([np.array([v.co for v in ob.data.vertices]) for ob in fx])
    flow_gate=[]
    for off in np.linspace(-SHUTTER/2,SHUTTER/2,13):
        seek(source(ENTRY-2)+off)
        gate=projected_gate(cam,cloud)
        flow_gate.append(dict(frame=28,source_offset=float(off),**gate))
        log('F28 airflow gate',off,gate)
        assert not gate['inside'],gate
    r,c=S.render,S.cycles
    assert c.device=='GPU' and backend=='OPTIX' and r.threads==4 and c.denoiser=='OPENIMAGEDENOISE' and not c.denoising_use_gpu
    assert c.samples==8 and r.use_motion_blur and r.use_persistent_data and c.denoising_prefilter=='FAST'
    assert c.use_auto_tile and c.tile_size==512 and c.use_adaptive_sampling and abs(c.adaptive_threshold-.05)<1e-6
    settings=dict(blender=bpy.app.version_string,engine=r.engine,device=c.device,threads=r.threads,
                  backend=backend,devices=devices,adaptive_threshold=c.adaptive_threshold,tile=c.tile_size,
                  **{k+'_bounces':getattr(c,k+'_bounces') for k in ('max','diffuse','glossy','transmission','volume')},
                  priority='BELOW_NORMAL_PRIORITY_CLASS',samples=c.samples,denoiser=c.denoiser,
                  denoising_gpu=c.denoising_use_gpu,prefilter=c.denoising_prefilter,
                  quality=getattr(c,'denoising_quality',None),size=[r.resolution_x,r.resolution_y],
                  fps=r.fps,motion_blur=r.use_motion_blur,shutter=r.motion_blur_shutter,
                  persistent=r.use_persistent_data,temp=str(TMP))
    schedule=KEYS if mode=='keys' else range(1,91)
    directory=KEY_DIR if mode=='keys' else TMP/'frames720'
    assert directory.resolve()==directory
    directory.mkdir(parents=True,exist_ok=True)
    log('Rendering',list(schedule),settings)
    for f in schedule:
        render(f-1,directory)
        assert (cam.matrix_world.translation-pose(anchor,f-1)[0]).length<.002
    dump(TMP/f'{mode}_settings.json',dict(render=settings,frames=list(schedule),flow=FLOW,flow_gate=flow_gate,geometry=[o.name for o in fx]))
    log(len(schedule),'renders complete')

if __name__=='__main__':
    if 'bpy' in sys.modules: worker(sys.argv[sys.argv.index('--')+1])
    else:
        isolate(); mode=sys.argv[1] if len(sys.argv)>1 else 'keys'
        if mode not in ('keys','check','render'): raise SystemExit('Expected keys, check or render')
        previous=TMP/'stage1_before.json'
        if not previous.exists(): dump(previous,protect())
        launch(mode)
        if mode=='keys':
            after=protect(); assert read(previous)==after
            dump(TMP/'stage1_after.json',after)
            assert sorted(p.name for p in KEY_DIR.glob('*.png'))==[f'f{f:04d}.png' for f in KEYS]
            log('Reviewed inputs unchanged: master, 17 baselines and two production scripts.')
