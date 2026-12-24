"""R19 S5. Launch Blender 5.3.1 in background with --disable-autoexec and TEMP/TMP under D:/alpine-mega-arch/.tmp.
Open S4 for build and the saved final for verify. Use regular Python -B for report/cleanup.
"""
import sys
import json
import os
import math
import hashlib
import datetime
import time
from pathlib import Path

ROOT = Path('D:/alpine-mega-arch')
BASE = ROOT/'outputs/Alpine_Transit_30s'
TMP = ROOT/'.tmp'
SRC = BASE/'MX_assets_r19_step4_lights.blend'
DST = BASE/'MX_assets_r19_final.blend'
OUT = BASE/'angles_r19_step5'
AUDIT = OUT/'r19_step5_build_audit.json'
if '--' in sys.argv:
    import bpy
    from mathutils import Vector, Matrix, Euler
    sys.path.insert(0, str(ROOT/'work'))
    import build_r19_step4_lights as s4
    from render_angles_r17 import ANGLE_TABLE
    D, S, O = bpy.data, bpy.context.scene, bpy.data.objects
    TREE = S.compositing_node_group
    CAMS = {k: O[v[1]] for k,v in ANGLE_TABLE.items()}


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path,data):
    assert path.resolve().is_relative_to(OUT)
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')


R17_DIGEST = 'e1f97b3b01680da6cbc0129033aeaece17a9e17a2c2de6b0db72694b8462f8eb'


def baselines():
    rows = read(OUT/'baselines_before.json')
    assert {r['Name'] for r in rows} == {'MX_assets_'+s+'.blend' for s in (
        'r16','r17_p0fix','r18_atmo_turb','r18_2_clouds','r18_3_clouds_scale',
        'r19_step3_mats_cables','r19_step4_lights')}
    current = []
    for row in rows:
        p = BASE/row['Name']
        assert p.resolve() == p and (not DST.exists() or not DST.samefile(p))
        st = p.stat()
        sec, nano = divmod(st.st_mtime_ns, 10**9)
        dt = datetime.datetime.fromtimestamp(sec,datetime.timezone.utc)
        current.append(dict(Name=p.name, Length=st.st_size, UTC=f'{dt:%Y-%m-%dT%H:%M:%S}.{nano//100:07}Z'))
    assert current == rows, current
    assert hashlib.sha256((ROOT/'work/render_angles_r17.py').read_bytes()).hexdigest() == R17_DIGEST
    return current


def actions():
    result = {}
    for code,c in CAMS.items():
        assert c.rotation_mode=='QUATERNION'
        a = c.animation_data.action
        channels = {}
        for layer in a.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for f in bag.fcurves:
                        assert len(f.keyframe_points)==122
                        keys = [(list(p.co),list(p.handle_left),list(p.handle_right),p.handle_left_type,
                                 p.handle_right_type,p.interpolation,p.easing,p.type,p.amplitude,p.back,p.period)
                                for p in f.keyframe_points]
                        channels[f'{f.data_path}[{f.array_index}]'] = s4.digest([layer.name,strip.type,
                            bag.slot_handle,f.extrapolation,f.mute,f.auto_smoothing,keys])
        assert len(channels)==7
        result[code] = dict(name=a.name,mode=c.rotation_mode,channels=channels,keys=854,
                            sha256=s4.digest([a.name,channels]))
    return result


# Roll about camera Z, pitch about X, yaw about Y. Drivers store radians.
BOUNDS = {'01':(.16,.08,.07,.15),'02':(.22,.13,.12,.24),'03':(.24,.14,.13,.25),
          '04':(.20,.12,.11,.22),'05':(.17,.10,.08,.19),'06':(0,0,0,0)}
AXES = ('roll','pitch','yaw')
SADDLE = (0.,-32.,308.)
SHELL = 'Atlas / main pressure shell'


def drive(owner,path,expr,index=-1,variables=()):
    fc = owner.driver_add(path,index)
    # 5.3 creates an identity mapping with keys at 0 and 1. Its endpoint
    # snapping (~1e-4) quantizes small rotations. An empty driver FCurve
    # returns the expression directly. This only touches new drivers.
    fc.keyframe_points.clear()
    d = fc.driver
    d.type = 'SCRIPTED'
    for name,target,data_path in variables:
        v = d.variables.new()
        v.name = name
        v.type = 'SINGLE_PROP'
        t = v.targets[0]
        t.id_type = 'CAMERA' if isinstance(target,bpy.types.Camera) else 'OBJECT'
        t.id, t.data_path = target,data_path
    d.expression = expr
    assert d.is_simple_expression,expr
    return fc


def wave(code,axis,amp):
    w = 2*math.pi / ((105,82,131,162)[axis] + 3*int(code))
    p = int(code)*1.413 + axis*2.114
    return (f'{amp:.15g}*(0.68*sin(frame*{w:.14g}+{p:.6f})'
            f'+0.32*sin(frame*{w*math.sqrt(7):.14g}+{p*1.719:.6f}))')


def inertia():
    for code,c in CAMS.items():
        assert not c.animation_data.drivers and not c.data.animation_data
        assert tuple(c.delta_rotation_quaternion)==(1,0,0,0)
        if code=='06': continue
        variables = []
        for j,axis in enumerate(AXES):
            key = 'R19_'+axis
            c[key] = 0.0
            path = f'["{key}"]'
            drive(c,path,wave(code,j,math.radians(BOUNDS[code][j])))
            variables.append((axis[0],c,path))
        # Intrinsic sensor response, Hamilton product qz(r) qy(y) qx(p).
        for i,expr in enumerate((
            'cos(r/2)*cos(y/2)*cos(p/2)+sin(r/2)*sin(y/2)*sin(p/2)',
            'cos(r/2)*cos(y/2)*sin(p/2)-sin(r/2)*sin(y/2)*cos(p/2)',
            'cos(r/2)*sin(y/2)*cos(p/2)+sin(r/2)*cos(y/2)*sin(p/2)',
            'sin(r/2)*cos(y/2)*cos(p/2)-cos(r/2)*sin(y/2)*sin(p/2)')):
            drive(c,'delta_rotation_quaternion',expr,i,variables)
        c.data['r19_lens_base_mm'] = c.data.lens
        drive(c.data,'lens','base*(1+'+wave(code,3,BOUNDS[code][3]/100)+')',
              variables=[('base',c.data,'["r19_lens_base_mm"]')])
    bpy.context.view_layer.update()


def box_center(o):
    return sum((Vector(p) for p in o.bound_box),Vector())/8


def focus():
    atlas, shell = O['Atlas'], O[SHELL]
    assert shell.parent==atlas and atlas.name in D.collections['14   /   Atlas'].objects
    local = shell.matrix_local @ box_center(shell)
    for code in ('04','05'):
        obj = CAMS[code].data.dof.focus_object
        assert not obj.parent and not obj.animation_data and not obj.constraints
        obj.parent = atlas
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.location = local
    target = O.new('FOCUS / M02 main tower cable saddle',None)
    S.collection.objects.link(target)
    target.location = SADDLE
    dof = CAMS['02'].data.dof
    dof.use_dof, dof.aperture_fstop, dof.focus_object = True,5.6,target
    bpy.context.view_layer.update()
    return list(local)


def focus_readback(before=False):
    result = {}
    for code,c in CAMS.items():
        frame = ANGLE_TABLE[code][2]
        S.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        cam = c.evaluated_get(dg)
        pos = cam.matrix_world.translation
        dof = c.data.dof
        target = dof.focus_object
        row = dict(frame=frame,use_dof=dof.use_dof,fstop=dof.aperture_fstop,
                   object=target.name if target else None,camera_world=list(pos))
        result[code] = row
        if target:
            f = target.evaluated_get(dg).matrix_world.translation
            row.update(parent=target.parent.name if target.parent else None,world=list(f),
                       local=list(target.location),distance_m=(pos-f).length)
        if code in ('04','05'):
            shell = O[SHELL].evaluated_get(dg)
            q = shell.matrix_world @ box_center(shell)
            row.update(shell_center=list(q),target_distance_m=(pos-q).length,error_m=(f-q).length)
        elif code=='02':
            row['target_distance_m'] = (pos-Vector(SADDLE)).length
            if target: row['error_m'] = (f-Vector(SADDLE)).length
        if not before:
            assert dof.use_dof == (code not in ('01','06'))
            if code in ('04','05'): assert target.parent==O['Atlas']
            if code=='03': assert target==O['FOCUS / M03 tower cable anchor']
            if dof.use_dof: assert abs(dof.aperture_fstop-{'02':5.6,'03':4.8,'04':4.4,'05':5.0}[code])<1e-5
            assert row.get('error_m',0)<.1
    return result



def luminance(path):
    import numpy as np
    from PIL import Image
    with Image.open(path) as im:
        assert im.size == (960,540)
        return np.asarray(im.convert('RGB'),dtype=float) @ [.2126,.7152,.0722]


def stats(y):
    import numpy as np
    p10,p50,p95 = np.percentile(y,[10,50,95])
    return dict(mean=float(y.mean()),P10=float(p10),P50=float(p50),P95=float(p95),std=float(y.std()),
                below25=float((y<25).mean()*100),above245=float((y>245).mean()*100),span=float(p95-p10))


def path_for(code,stage):
    normal,ref = {'R18.3':('angles_r18_3','reference_r18_3'),'S4':('angles_r19_step4','reference_r19_s4'),
                  'S5':('angles_r19_step5','')}[stage]
    found = [*list((BASE/normal).glob(f'angle{code}*.png'))]
    if not found and ref: found = list((OUT/ref).glob(f'angle{code}*.png'))
    assert len(found)==1,(code,stage,found)
    return found[0]


EV = -.05
TOE = (.525,.505,.498)
SHOULDER = .95
S5 = 'R19_S5_'
S3 = 'R19_S3_'


def snapshot():
    def val(s):
        x = getattr(s,'default_value',None)
        return list(x) if hasattr(x,'__len__') and not isinstance(x,str) else x
    nodes,edges = {},[]
    for n in TREE.nodes:
        params = {s.identifier:val(s) for s in n.inputs if s.enabled and not s.is_linked}
        options = {k:getattr(n,k) for k in ('operation','blend_type','data_type','noise_dimensions',
                   'interpolation_type','normalize','clamp','mute') if hasattr(n,k)}
        if hasattr(n,'color_ramp'):
            options['ramp'] = [[e.position,list(e.color)] for e in n.color_ramp.elements]
        nodes[n.name] = dict(type=n.bl_idname,options=options,params=params)
    for l in TREE.links:
        assert l.is_valid and not l.is_muted
        edges.append([l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier])
    v = S.view_settings
    return dict(tree=TREE.name,nodes=nodes,links=sorted(edges),view=[v.view_transform,v.look,v.exposure,v.gamma])


def compositor():
    v = S.view_settings
    v.view_transform,v.look,v.gamma,v.exposure = 'AgX','AgX - High Contrast',1.,EV
    nodes,links = TREE.nodes,TREE.links
    ramp = nodes[S3+'Shoulder and toe'].color_ramp
    for i,e in enumerate(ramp.elements):
        if i==1:
            e.color = (.655,)*3+(1.,)
        elif 2<=i<=4:
            assert abs(e.position-(.07071,.09695,.12247)[i-2])<.00001
            e.color = (TOE[i-2],)*3 + (1.,)
        elif e.position>=.5:
            e.color = (e.color[0]*SHOULDER,)*3 + (1.,)
    def new(typ,label,x,y=0):
        n = nodes.new(typ)
        n.name = S5+label
        n.label = label
        n.location = (x*250,y)
        n.width = 185
        return n
    def put(sock,x):
        if isinstance(x,bpy.types.NodeSocket): links.new(x,sock)
        else: sock.default_value = x
    def feed(n,**kw):
        for k,t in kw.items(): put(n.inputs[k],t)
        return n.outputs[0]
    def op(name,operation,col,row,*args):
        n = new('ShaderNodeMath',name,col,row)
        n.operation = operation
        for i,x in enumerate(args): put(n.inputs[i],x)
        return n.outputs[0]
    def mix(name,mode,col,row,a,b,f):
        n = new('ShaderNodeMix',name,col,row)
        n.data_type,n.blend_type = 'RGBA',mode
        n.clamp_result = False
        for k,x in {'A_Color':a,'B_Color':b,'Factor_Float':f}.items():
            put(next(i for i in n.inputs if i.enabled and i.identifier==k),x)
        return next(o for o in n.outputs if o.enabled)
    def meter(src,name,col,row):
        return feed(new('CompositorNodeRGBToBW',name,col,row),Image=src)
    def mask(src,name,col,row,low,high,reverse=False):
        n = new('ShaderNodeMapRange',name,col,row)
        n.interpolation_type,n.clamp = 'SMOOTHSTEP',True
        for i,x in enumerate((src,low,high,int(reverse),1-int(reverse))): put(n.inputs[i],x)
        return n.outputs[0]
    source,glare,dest = nodes['Render Layers'],nodes['Glare'],nodes['Group Output']
    for l in list(links):
        if l.from_node in (source,glare) or l.to_node==dest: links.remove(l)
    source.location,glare.location,dest.location = (-2450,0),(-625,0),(4550,0)
    raw = source.outputs['Image']
    lum = meter(raw,'Linear luminance',-8.5,-400)
    a = op('White point','DIVIDE',-7.5,-400,lum,12.)
    b = op('One plus square','MULTIPLY_ADD',-6.5,-400,a,a,1.)
    gain = op('Roll gain','INVERSE_SQRT',-5.5,-400,b)
    rolled = mix('HighlightSoftRoll','MULTIPLY',-4.5,0,raw,gain,1.)
    main = feed(glare,Image=rolled,Type='Fog Glow',Quality='High',Threshold=3.85,
                Clamp=True,Maximum=12.,Strength=.60)
    halo = new('CompositorNodeGlare','Halation',-2.5,-780)
    feed(halo,Image=rolled,Type='Fog Glow',Quality='High',Threshold=1.6,Clamp=True,
         Maximum=8.,Strength=1.,Tint=(1.,.38,.16,1.),Size=.22)
    merged = mix('Halation add','ADD',-1,0,main,halo.outputs['Glare'],.07)
    put(nodes[S3+'Meter luminance'].inputs[0],merged)
    put(nodes[S3+'Luminance only'].inputs[0],merged)
    graded = nodes[S3+'Luminance only'].outputs[0]
    lens = new('CompositorNodeLensdist','ChromaticAberration',7.6)
    rgb = feed(lens,Image=graded,Type='Radial',Distortion=0.,Dispersion=.0025,Fit=True,Jitter=False)
    # Ellipse diameters are expressed relative to image width on both axes.
    ellipse = feed(new('CompositorNodeEllipseMask','Image circle',7.6,-540),
                   Position=(.5,.5),Size=(1.16,1.16*9/16))
    smoothed = feed(new('CompositorNodeBlur','Vignette Gaussian',8.6,-540),Image=ellipse,
                    Size=(135.,76.),Type='Gaussian')
    shade = op('Corner transmission','MULTIPLY_ADD',9.6,-540,smoothed,.072,.928)
    image = mix('Vignette','MULTIPLY',10.6,0,rgb,shade,1.)
    coords = new('CompositorNodeImageCoordinates','Pixel coordinates',11.6,-1000)
    feed(coords,Image=image)
    noise = new('ShaderNodeTexNoise','Film emulsion',12.6,-1000)
    noise.noise_dimensions,noise.normalize = '4D',True
    feed(noise,Vector=coords.outputs['Pixel'],Scale=.873,Detail=1.35,Roughness=.47)
    drive(noise.inputs['W'],'default_value','frame * 1.37')
    signed = op('Signed noise','SUBTRACT',13.6,-1000,noise.outputs['Fac'],.5)
    y = meter(image,'Grain meter',11.6,-400)
    shadows = mask(y,'Grain toe',12.6,-330,.02,.18)
    high = mask(y,'Grain shoulder',13.6,-500,1.2,4.,True)
    weight = op('Midtone mask','MULTIPLY',14.6,-400,shadows,high)
    grain = op('Grain density','MULTIPLY',15.6,-500,signed,weight)
    final = mix('FilmGrain','ADD',16.6,0,image,grain,.02)
    put(dest.inputs['Image'],final)
    bpy.context.view_layer.update()
    S.frame_set(666)



def check_comp(old):
    now = snapshot()
    assert now['tree']=='Optics  /  highlight scatter'
    assert all(n.startswith(S5) for n in now['nodes'].keys()-old['nodes'].keys())
    def s3_edges(data):
        return [e for e in data['links'] if e[0].startswith(S3) and e[2].startswith(S3)]
    assert s3_edges(old)==s3_edges(now) and len(s3_edges(now))==6
    assert [S5+'Halation','Glare',S5+'Halation add','B_Color'] in now['links']
    assert sum(1 for e in now['links'] if e[0]==S5+'Halation')==1
    assert len([n for n in now['nodes'] if n.startswith(S3)])==7
    assert all(n=='Group Output' or any(l[0]==n for l in now['links']) for n in now['nodes'])
    return now



def verify_drivers(full):
    result = {}
    for code,c in CAMS.items():
        obj_drivers = list(c.animation_data.drivers)
        lens_drivers = list(c.data.animation_data.drivers) if c.data.animation_data else []
        expressions = {}
        for f in obj_drivers+lens_drivers:
            assert f.is_valid and f.driver.is_valid and f.driver.is_simple_expression and not f.mute
            expressions[f'{f.data_path}[{f.array_index}]'] = f.driver.expression
        if code=='06':
            assert not expressions and not any(k.startswith('R19_') for k in c.keys())
            assert 'r19_lens_base_mm' not in c.data and abs(c.data.lens-30.85)<1e-5
        else:
            assert (len(obj_drivers),len(lens_drivers))==(7,1)
        result[code] = dict(base_mm=c.data.get('r19_lens_base_mm',c.data.lens),drivers=expressions,
                            max_abs=[0.]*4,configured=BOUNDS[code],max_quat_abs_error=0.,
                            min_mm=1e6,max_mm=0.)
    frames = range(1,721) if full else (1,114,182,286,422,548,666)
    for frame in frames:
        S.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        for code,orig in CAMS.items():
            c = orig.evaluated_get(dg)
            row = result[code]
            lens = c.data.lens
            q = c.delta_rotation_quaternion
            if code=='06':
                assert tuple(q)==(1,0,0,0) and lens==row['base_mm']
            angles = [c.get('R19_'+axis,0.) for axis in AXES]
            ref = Euler((angles[1],angles[2],angles[0]),'XYZ').to_quaternion()
            err = max(abs(a-b) for a,b in zip(ref,q.normalized()))
            assert err<1e-6, (frame,code,list(q),list(ref),angles)
            row['max_quat_abs_error'] = max(err,row['max_quat_abs_error'])
            values = [math.degrees(a) for a in angles]+[100*(lens/row['base_mm']-1)]
            row['max_abs'] = [max(abs(x),m) for x,m in zip(values,row['max_abs'])]
            row['min_mm'],row['max_mm'] = min(lens,row['min_mm']),max(lens,row['max_mm'])
            if frame==ANGLE_TABLE[code][2]:
                row.update(shot_delta_quaternion=list(q),shot_lens_mm=lens,shot_values=values)
        if frame%120==0: print('driver readback f',frame,flush=True)
    S.frame_set(666)
    for code,row in result.items():
        assert all(.01*b <= a <= b+1e-5 for a,b in zip(row['max_abs'],BOUNDS[code])),row
    return result


def validate_scene():
    prior = read(s4.AUDIT)
    assert prior['output_bytes']==SRC.stat().st_size
    assert s4.evaluate(prior['lights'])==prior['blink_W']
    return prior


def build():
    start = time.perf_counter()
    assert Path(D.filepath).resolve()==SRC and not DST.exists()
    before = baselines()
    prior = validate_scene()
    initial = s4.check()
    assert initial==prior['input']
    old = snapshot()
    source_actions = actions()
    prev = focus_readback(True)
    inertia()
    local = focus()
    compositor()
    new = check_comp(old)
    dof = focus_readback()
    readings = verify_drivers(False)
    print('SAMPLE',[(k,r['max_abs']) for k,r in readings.items()])
    assert actions()==source_actions and S.frame_current==666
    print('DOF',dof,flush=True)
    assert len(O)==initial['objects']+1
    bpy.context.preferences.filepaths.save_version = 0
    result = bpy.ops.wm.save_as_mainfile(filepath=str(DST),compress=True,relative_remap=False,copy=True)
    assert 'FINISHED' in result and not Path(str(DST)+'1').exists() and Path(D.filepath).resolve()==SRC
    save(AUDIT,dict(source=str(SRC),output=str(DST),output_bytes=DST.stat().st_size,build_temp=bpy.app.tempdir,
                    input=initial,baseline_before=before,baseline_after_build=baselines(),r17_sha256=R17_DIGEST,
                    before_actions=source_actions,dof_before=prev,dof=dof,shell_center_local=local,
                    drivers_at_build=readings,comp_before=old,comp=new,blink_W=prior['blink_W'],
                    build_seconds=time.perf_counter()-start))
    print('SAVED',DST,DST.stat().st_size)


def verify():
    a = read(AUDIT)
    assert Path(D.filepath).resolve()==DST and DST.stat().st_size==a['output_bytes']
    assert baselines()==a['baseline_before']
    current = actions()
    assert current==a['before_actions']
    prior = validate_scene()
    initial = a['input']
    assert len(O)==initial['objects']+1
    assert {v.name:[g.name for g in v.grids] if v.grids.load() else [] for v in D.volumes}==initial['VDB']
    assert {n:list(O[n].scale) for n in s4.PLANES}==initial['aircraft']
    assert {n:s4.graph(D.materials[n].node_tree) for n in initial['shader_and_core_sha256']}==initial['shader_and_core_sha256']
    geo = read(s4.S3)['geometry']
    clamps = {x['name']:s4.driver(O[x['name']]) for x in geo['hardware']['parts']}
    cables = {}
    for x in geo['strands']:
        key = O[x['name']].data.shape_keys
        cables[x['name']] = s4.digest([s4.driver(key),[[list(p.co) for p in k.data] for k in key.key_blocks]])
    assert s4.digest(cables)==initial['strand_geometry_driver_sha256']
    assert s4.digest(clamps)==initial['collar_driver_sha256']
    dof = focus_readback()
    now = check_comp(a['comp_before'])
    assert now==a['comp'], [k for k,v in now['nodes'].items() if v!=a['comp']['nodes'][k]]
    assert dof==a['dof']
    assert s4.driver(TREE)[2]=='frame * 1.37'
    assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
    readings = verify_drivers(True)
    a.update(reopened=dict(actions=current,all_camera_channels_equal=True,full_light_readback=212,
        vdb_loaded=17,aircraft=8,shader_hashes_equal=True,strands=len(cables),clamps=len(clamps),
        blink_W=prior['blink_W'],dof=dof,drivers=readings,ordering=['roll_deg','pitch_deg','yaw_deg','breathing_pct'],
        sampled_frames=[1,720],autoexec=False,frame=S.frame_current,comp_equal=True,temp=bpy.app.tempdir))
    assert actions()==current and S.frame_current==666
    save(AUDIT,a)
    print('REOPEN PASS',[(code,r['max_abs']) for code,r in readings.items()])


def exr_header(path):
    import io,struct
    def string(f):
        s = bytearray()
        while len(s)<256:
            c = f.read(1)
            assert c
            if c==b'\x00': return s.decode('ascii')
            s.extend(c)
        raise ValueError('Invalid EXR name')
    fields = {}
    with path.open('rb') as f:
        assert struct.unpack('<I',f.read(4))[0]==20000630
        version = int.from_bytes(f.read(4),'little')
        while name:=string(f):
            kind = string(f)
            length = int.from_bytes(f.read(4),'little')
            fields[name] = f.read(length)
    channels = io.BytesIO(fields['channels'])
    values = {}
    while name:=string(channels):
        typ,linear,sx,sy = struct.unpack('<iB3xii',channels.read(16))
        assert sx==sy==1
        values[name] = typ
    assert values==dict(R=1,G=1,B=1) and fields['compression']==bytes([3])
    rect = struct.unpack('<4i',fields['dataWindow'])
    assert rect==(0,0,959,539)
    return dict(version=version,channel_types=values,type='HALF',bits=16,compression_id=3,codec='ZIP',data_window=rect)


def check_images():
    rows = {}
    for code in BOUNDS:
        versions = rows[code] = {}
        for stage in ('R18.3','S4','S5'):
            try: p = path_for(code,stage)
            except AssertionError:
                if stage=='S5': continue
                raise
            if not p.with_suffix('.json').exists(): continue
            data = read(p.with_suffix('.json'))
            assert p.stat().st_size==data['png_bytes'] and data['resolution']==[960,540]
            assert data['samples']==16 and data['denoiser']=='OPENIMAGEDENOISE' and data['gpu_backend']=='CUDA'
            assert data['tile_size']==512 and data['vdb_loaded']==17 and data['adaptive_threshold']==.02
            assert data['gpu_devices']==['NVIDIA GeForce RTX 2070 SUPER (CUDA)']
            assert Path(data['source_blend'])=={'R18.3':BASE/'MX_assets_r18_3_clouds_scale.blend','S4':SRC,'S5':DST}[stage]
            y = luminance(p)
            versions[stage] = dict(path=str(p),**stats(y))
            print(code,stage,*[round(v,4) for v in stats(y).values()])
        if 'S5' in versions:
            versions['gain_pct'] = {k:100*(versions['S5'][k]/versions['R18.3'][k]-1) for k in ('std','span')}
            print(code,versions['gain_pct'],'jpg mean',luminance(p.with_suffix('.jpg')).mean())
    return rows






def report():
    import numpy as np
    a = read(AUDIT)
    assert a['reopened']['all_camera_channels_equal'] and DST.stat().st_size==a['output_bytes']
    rows = check_images()
    meta = {}
    for p in sorted(OUT.glob('angle*.json')):
        m = read(p)
        key = m['angle']
        assert m['shutter']==[.28,.30,.42,.34,.28,.26][int(key)-1] and m['shutter_source']=='table'
        assert m['motion_blur'] and m['exposure']==EV and m['image_settings_restored']
        assert m['look']=='AgX - High Contrast' and m['view_transform']=='AgX'
        assert m['gpu_devices']==['NVIDIA GeForce RTX 2070 SUPER (CUDA)'] and m['vdb_loaded']==17
        assert m['resolution']==[960,540] and m['samples']==16 and m['adaptive_threshold']==.02
        assert m['tile_size']==512 and m['denoiser']=='OPENIMAGEDENOISE' and m['color_mode']=='RGB'
        assert Path(m['source_blend'])==DST and Path(m['temp']).is_relative_to(TMP)
        for ext in ('main','jpg'):
            path = Path(m[ext+'_path'])
            assert path.parent==OUT and path.stat().st_size==m[ext+'_bytes']
        m['json_bytes'],m['json_path']=p.stat().st_size,str(p)
        preview = m['preview']
        jpg = luminance(Path(m['jpg_path']))
        m['jpg_mean'] = float(jpg.mean())
        if m['format']=='EXR16':
            assert m['color_depth']=='16' and key=='06'
            assert preview['view']=='AgX' and preview['look']==m['look'] and preview['exposure']==EV
            assert preview['source']=='Linear Rec.709'
            key = '06_EXR16'
            m['header'] = exr_header(Path(m['main_path']))
        else:
            assert m['format']=='PNG8' and m['color_depth']=='8' and preview['view']=='Raw'
            assert abs(m['jpg_mean']-rows[key]['S5']['mean'])<2.
        meta[key] = m
        print(key,m['main_bytes'],m['jpg_bytes'],m['json_bytes'],m['render_seconds'],m['shutter'],m['jpg_mean'])
    assert len(meta)==7
    png = luminance(Path(meta['06']['main_path']))
    jpg = luminance(Path(meta['06_EXR16']['jpg_path']))
    exr_comparison = dict(PNG8=float(png.mean()),EXR16_jpg=float(jpg.mean()),PNG8_jpg=meta['06']['jpg_mean'],
                     delta_mean=float(abs(png.mean()-jpg.mean())),delta_jpg=abs(float(jpg.mean())-meta['06']['jpg_mean']),
                     pixel_MAE=float(np.abs(png-jpg).mean()))
    print('EXR',exr_comparison)
    targets = dict(M03_dark=rows['03']['S5']['below25']<=11,M04_dark=rows['04']['S5']['below25']<=13,
                M05_dark=rows['05']['S5']['below25']<=22,M04_P50=rows['04']['S5']['P50']>=50,
                M05_P50=rows['05']['S5']['P50']>=44,exposure=all(r['S5']['above245']<1 for r in rows.values()),
                EXR_mean=exr_comparison['delta_mean']<2 and exr_comparison['delta_jpg']<2)
    for code in ('04','06'):
        for k,gain in rows[code]['gain_pct'].items(): targets['M'+code+'_'+k] = 10<=gain<=16
    after = baselines()
    save(OUT/'baselines_after.json',after)
    a.update(baseline_after=after,render=meta,exr_comparison=exr_comparison,stats=rows,
        metric='Full display-referred 960 x 540 PNG, 0.2126 R + 0.7152 G + 0.0722 B, 0..255. span=P95-P10.',
        baseline_render_note='Missing R18.3 01,02 and S4 01,02,04 rendered from the original read-only projects with render_angles_r17.py and matching 0.28 shutter.',
        targets=targets,seconds=sum(m['render_seconds'] for m in meta.values()),
        scripts={str(p):p.stat().st_size for p in (Path(__file__).resolve(),ROOT/'work/render_angles_r19.py')})
    a['optics_probe']=read(OUT/'optics_check.json')
    initial_path = OUT/'review_pass1/first_pass_audit.json'
    if initial_path.exists():
        initial = read(initial_path)
        a['first_pass']=dict(stats=initial['stats'],ramp=initial['comp']['nodes']['R19_S3_Shoulder and toe']['options']['ramp'],
           decision='M04 span and M06 std slightly exceeded +16%. Raised only the toe. Cleared default endpoint maps on newly created drivers for sub-1e-4 precision.')
    save(AUDIT,a)
    print('TARGETS',targets)


def cleanup():
    import shutil
    a = read(AUDIT)
    assert a['baseline_before']==a['baseline_after']==baselines() and len(a['render'])==7
    assert 'bpy' not in sys.modules and TMP.resolve()==ROOT/'.tmp' and TMP.is_dir()
    assert not TMP.is_symlink() and not TMP.is_junction()
    shutil.rmtree(r'D:\alpine-mega-arch\.tmp', ignore_errors=True)
    assert not TMP.exists() and baselines()==a['baseline_before']
    a['disk']=dict(tmp_cleaned=True,baseline_after_cleanup_equal=True,temporary_directory=str(TMP))
    save(AUDIT,a)
    print('CLEAN',TMP,'Verified 7/7 baselines.',AUDIT.stat().st_size,'bytes')


def optics_test():
    """Evaluate the actual mask in an empty auxiliary scene. Never save the scene."""
    import numpy as np
    import render_angles_r19 as render
    s = D.scenes.new('Optics verification')
    bpy.context.window.scene = s
    c = O.new('Probe camera',D.cameras.new('Probe camera'))
    s.collection.objects.link(c)
    s.camera = c
    r = s.render
    render.configure_cycles_gpu(s,'CUDA')
    r.resolution_x,r.resolution_y,r.resolution_percentage = 960,540,100
    s.cycles.samples,s.cycles.use_denoising = 1,False
    s.cycles.tile_size,s.cycles.use_auto_tile = 512,True
    s.view_settings.view_transform,s.view_settings.look,s.view_settings.exposure='AgX','AgX - High Contrast',EV
    tree = TREE.copy()
    s.compositing_node_group = tree
    for n in list(tree.nodes):
        if n.name not in ('Group Output',S5+'Image circle',S5+'Vignette Gaussian',S5+'Corner transmission'):
            tree.nodes.remove(n)
    tree.links.new(tree.nodes[S5+'Corner transmission'].outputs[0],tree.nodes['Group Output'].inputs['Image'])
    out = {}
    for fmt in ('EXR16','PNG16'):
        ext = render.setup_format(s,fmt)
        path = TMP/('mask_'+fmt+ext)
        r.filepath = str(path)
        assert 'FINISHED' in bpy.ops.render.render(write_still=True,scene=s.name)
        out[fmt] = render.save_jpg_copy(s,path,path.with_suffix('.jpg'))
        if fmt=='EXR16':
            im = D.images.load(str(path),check_existing=False)
            pixels = np.empty(960*540*4,dtype='f')
            im.pixels.foreach_get(pixels)
            y = pixels.reshape(540,960,4)[:,:,0]
            print('vignette',y[::60,::120])
            out['corners'] = y[::539,::959].tolist()
            out['center'] = float(y[270,480])
            out['mean'] = float(y.mean())
            out['header'] = exr_header(path)
        else:
            assert path.read_bytes()[24]==16
    print('optics measured',out)
    save(OUT/'optics_check.json',out)


def archive_first_pass():
    # The original seven baselines are read-only. Archive only this step's generated outputs.
    a = read(AUDIT)
    assert a['baseline_before']==baselines() and a['output_bytes']==DST.stat().st_size
    first = OUT/'review_pass1'
    assert not first.exists() and first.resolve().is_relative_to(OUT)
    first.mkdir()
    a['stats'] = check_images()
    save(first/'first_pass_audit.json',a)
    for path in [*OUT.glob('angle0*.*'),OUT/'png8.log',AUDIT]:
        assert path.resolve().parent==OUT
        path.rename(first/path.name)
    assert DST.resolve()==DST and not DST.is_symlink()
    DST.rename(TMP/'s5_first_pass.blend')


if __name__=='__main__':
    assert all(Path(os.environ[k]).resolve()==TMP for k in ('TEMP','TMP'))
    assert DST.resolve()==DST and OUT.resolve()==OUT and TMP.resolve()==TMP
    if '--' in sys.argv:
        {'build':build,'verify':verify,'optics':optics_test}[sys.argv[-1]]()
    else:
        {'stats':check_images,'report':report,'cleanup':cleanup,'archive':archive_first_pass}[sys.argv[-1]]()
