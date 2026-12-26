"""S01 v3 / 6 seconds. python -B work/scout_s01_v3_6s_preview.py [check|keys_clay|keys|clay|render].
Only check runs by default. Explicit OPTIX jobs require the matching CPU audit.
The master and staging scene stay separate. Only the host writes deliverables.
"""
import argparse
import ctypes
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from types import SimpleNamespace

sys.dont_write_bytecode = True
SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[1]
TMP = ROOT / '.tmp_s01_v3_6s'
BASE = ROOT / 'outputs/Alpine_Transit_30s'
MASTER = BASE / 'MX_assets_r22_1_master_30fps.blend'
TRAILER = BASE / 'trailer_r22'
OUT = TRAILER / 's01_v3_6s_preview'
AUDIT = OUT / 's01_v3_6s_geometry_audit.json'
COORDS = TRAILER / 'r22_3_overhaul_coords.json'
BLENDER = Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
MODES = ('check', 'keys_clay', 'keys', 'clay', 'render')
KEYS = (1, 26, 52, 78, 104, 130, 156, 180)
N, FPS, SHUTTER = 180, 30, .21
WIDE, ORIGINAL = (601, 720), (642, 702)
FIRST, LAST = WIDE
STEP = (LAST-FIRST)/(N-1)
EDGES = (-SHUTTER/2, 0., SHUTTER/2)
PULSES = (.85, 2.25, 3.75, 5.15)
DURATION = N/FPS
EASE_S = .55
RACK = (.5, 5.2)
LENS = (38.,52.)
RAIL = (.333, .295, .240)  # right, forward, up. See evaluated framing test in composition.
TOWER_START, TOWER_END = (.531,.465), (.698,.502)
BAND = (1.65, 2.35)
WIND = (.741797, -.670625, -.15)
TAILS = ((.765, .13), (.476, .09))
STICK_PER_EMITTER = 20  # of 48 contact sites on each piece of clothing
PREFIX = 'R22.3 / S01 '
SCARF = PREFIX+'Explorer Scarf'
CROSS = PREFIX+'Body Crosswind'
SPRAY = PREFIX+'Body Impact Spray'
CROWN = 'OTS · Look / crown'
PACK = 'OTS · Pack / CR-7 relay'
GORGET = 'OTS · Gorget / crumpled insulation'
CPU_ENV = dict(CUDA_VISIBLE_DEVICES='-1', HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='-1',
               ONEAPI_DEVICE_SELECTOR='*:cpu', OIDN_DEFAULT_DEVICE='CPU', CUDA_CACHE_DISABLE='1')
REDIRECT = ('TEMP TMP TMPDIR HOME USERPROFILE APPDATA LOCALAPPDATA XDG_CACHE_HOME XDG_CONFIG_HOME '
            'XDG_DATA_HOME XDG_STATE_HOME BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES '
            'BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE OPTIX_CACHE_PATH CUDA_CACHE_PATH '
            'OIIO_CACHE_PATH PYTHONPYCACHEPREFIX NUMBA_CACHE_DIR __GL_SHADER_DISK_CACHE_PATH').split()


def log(*args): print(*args, flush=True)
def read(path): return json.loads(path.read_text(encoding='utf-8-sig'))
def dump(path, obj):
    assert path.resolve() == path and path in (TMP/'geometry.json', AUDIT)
    path.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2)+'\n', encoding='utf-8')


def fingerprint(path):
    st = path.stat()
    with path.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    return dict(bytes=st.st_size, mtime_ns=st.st_mtime_ns, sha256=digest)


def protect():
    refs = read(TRAILER/'r22_1_protected.json')['before']
    assert len(refs) == 17
    refs[str(MASTER)] = read(TRAILER/'r22_1_s04_audit.json')['master_fingerprint']
    # Pin the two production scripts to the independent pre-v2 fingerprints too.
    refs[str(ROOT/'work/r22_pipeline.py')] = dict(bytes=13433, mtime_ns=1798190606044243800,
        sha256='2b7b44d9e9f204ea73e6a2d0914102b16e07f01d45c345d2c2e6a97a4ec88be2')
    refs[str(ROOT/'work/render_trailer_r22.py')] = dict(bytes=22903, mtime_ns=1798202833746749700,
        sha256='c9dd64948f7d76cde7e187201eae793759427c956353a134766d94808fe2c1bb')
    snapshot = {}
    for name, expected in refs.items():
        path = Path(name)
        assert path.resolve() == path and path.parent in (BASE, ROOT/'work')
        snapshot[name] = fingerprint(path)
        assert snapshot[name] == expected, ('Protected baseline mismatch', name, snapshot[name], expected)
    assert len(snapshot) == 20
    return snapshot


def isolate():
    assert ROOT == Path('D:/alpine-mega-arch') and ROOT.resolve() == ROOT
    for path in (TMP, OUT, AUDIT):
        assert path.resolve() == path and not path.is_symlink() and not path.is_junction()
    assert ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)
    TMP.mkdir(exist_ok=False)
    (TMP/'.owner').write_text(str(os.getpid()), encoding='ascii')


def environment():
    for k in REDIRECT:
        folder = TMP if k in ('TEMP','TMP','TMPDIR') else TMP/k
        folder.mkdir(exist_ok=True)
        os.environ[k] = str(folder)
    os.environ.update(CPU_ENV)
    os.environ.update(PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1',
                      HOMEDRIVE=TMP.drive, HOMEPATH=str(TMP)[2:], __GL_SHADER_DISK_CACHE='0',
                      OMP_NUM_THREADS='2', OIDN_NUM_THREADS='2', OPENBLAS_NUM_THREADS='1',
                      MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')


def memory_gate():
    start = time.monotonic()
    while True:
        state = (ctypes.c_uint64 * 8)()
        state[0] = ctypes.sizeof(state)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(state): raise ctypes.WinError()
        free, wait = state[2]/2**30, time.monotonic()-start
        log(f'Available RAM {free:.3f} GiB, minimum 9.000, waited {wait:.1f}s')
        if free >= 9.: return dict(free_ram_gib=free, threshold_gib=9., wait_s=wait)
        if wait >= 180: raise MemoryError('Insufficient free RAM, Blender not started')
        time.sleep(5.)


def host_options():
    return dict(cwd=TMP, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)


def launch(mode):
    cmd = [str(BLENDER), '-b', '--factory-startup', '--offline-mode', '--disable-autoexec',
           '--disable-crash-handler', '--disable-abort-handler', '--threads', '2', '--python-exit-code', '9',
           str(MASTER), '-P', str(SCRIPT), '--', mode]
    env = os.environ.copy()
    if mode == 'check':
        assert all(env[k] == v for k,v in CPU_ENV.items())
    else:
        assert mode in MODES[1:]
        cmd.extend(['--cycles-device','OPTIX'])
        env.pop('CUDA_VISIBLE_DEVICES')
        env['CUDA_CACHE_DISABLE'] = '0'
    ram = memory_gate()
    with subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **host_options()) as proc:
        for raw in proc.stdout:
            line = raw.decode('utf-8', errors='replace').rstrip()
            if line and not line.startswith('Fra:'): log(line)
        rc = proc.wait()
        if rc: raise subprocess.CalledProcessError(rc, cmd)
    return cmd, ram


def run(mode):
    isolate()
    try:
        environment()
        script, coords = fingerprint(SCRIPT), fingerprint(COORDS)
        compile_cmd = [sys.executable, '-B', '-m', 'py_compile', str(SCRIPT)]
        compiler = subprocess.run(compile_cmd, check=True, **host_options())
        log('py_compile', compiler.returncode, script['sha256'])
        before = protect()
        log('Protected baseline verified', len(before))
        if mode != 'check':
            ref = read(AUDIT)
            assert ref['passed'] and ref['script'] == script and ref['coordinates'] == coords
            assert ref['protected']['after'] == before and ref['mode'] == 'check'
        try:
            cmd, ram = launch(mode)
            if mode == 'check': data = read(TMP/'geometry.json')
            elif mode in ('clay', 'render'): encode(mode)
        finally:
            after = protect()
            assert before == after and fingerprint(SCRIPT) == script and fingerprint(COORDS) == coords
            log('Protected fingerprints unchanged', len(after))
    finally:
        assert TMP.resolve() == Path('D:/alpine-mega-arch/.tmp_s01_v3_6s')
        assert not TMP.is_symlink() and not TMP.is_junction()
        assert (TMP/'.owner').read_text(encoding='ascii') == str(os.getpid())
        shutil.rmtree(TMP)
        assert not TMP.exists()
        log('Removed', TMP)
    if mode != 'check': return
    protection = dict(before=before, after=after, count=len(after), required=20, unchanged=before==after,
                      changed=[k for k in before if before[k]!=after[k]], sha256_zero_change=before==after)
    data.update(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), script=script, coordinates=coords,
                py_compile=dict(command=compile_cmd, exit_code=compiler.returncode), blender_command=cmd,
                blender_exit_code=0, memory_before_launch=ram, free_ram_before_blender_gib=ram['free_ram_gib'],
                protected=protection, protected_files=protection, tmp_root=str(TMP), tmp_cleaned=not TMP.exists(),
                keys_clay_executed=False, keys_executed=False, clay_executed=False, render_executed=False,
                future_commands={job:['python','-B',str(SCRIPT),job] for job in MODES[1:]})
    data['checks'].update(protection=protection['unchanged'], syntax=compiler.returncode==0,
                          tmp_cleaned=data['tmp_cleaned'], zero_render=not data['gpu_used'] and data['rendered_frames']==0)
    data['passed'] = all(data['checks'].values())
    log('Checks', data['checks'])
    if not data['passed']: raise RuntimeError('Geometry checks failed')
    OUT.mkdir(exist_ok=True)
    dump(AUDIT, data)
    assert read(AUDIT) == data and not TMP.exists()
    log('Verified', AUDIT, AUDIT.stat().st_size, 'bytes')


if 'bpy' in sys.modules:
    import bpy
    import numpy as np
    from mathutils import Quaternion as Q, Vector as V
    from mathutils.bvhtree import BVHTree
    from bpy_extras.object_utils import world_to_camera_view
    sys.path.insert(0, str(ROOT/'work'))
    import r22_pipeline as pipeline
    C, D, S, O = bpy.context, bpy.data, bpy.context.scene, bpy.data.objects
    X, Y, Z = (V(axis) for axis in ((1,0,0), (0,1,0), (0,0,1)))
    SPEC = pipeline.SHOTS['S01']
    assert bpy.app.background and Path(D.filepath).resolve()==MASTER
    assert ctypes.windll.kernel32.GetPriorityClass(ctypes.c_void_p(-1)) == 0x4000
    assert all(Path(os.environ[k]).resolve().is_relative_to(TMP) for k in REDIRECT)
    assert sys.argv[sys.argv.index('--threads')+1]=='2'
    assert not C.preferences.filepaths.use_scripts_auto_execute and Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    C.preferences.filepaths.use_auto_save_temporary_files = False
    C.preferences.filepaths.temporary_directory = str(TMP)


def source(i): return FIRST+(LAST-FIRST)*i/(N-1)
def seconds(frame): return (frame-FIRST)/(STEP*FPS)
def seek(frame):
    S.frame_set(math.floor(frame), subframe=frame-math.floor(frame))
    assert abs(S.frame_current_final-frame) < .0001


def pulse(t, c, width=.063): return math.exp(-.5*((t-c)/width)**2)


def channels(obj):
    return [fc for layer in obj.animation_data.action.layers for strip in layer.strips
            for bag in strip.channelbags if bag.slot_handle==obj.animation_data.action_slot_handle
            for fc in bag.fcurves]


def values_at(curves, prop, f):
    return [fc.evaluate(f) for fc in sorted(curves, key=lambda fc:fc.array_index) if fc.data_path==prop]


def progress(t, duration, ramp):
    """Integral of cubic smoothstep velocity. C2 at rest and at the two cruise joins."""
    assert 0 < 2*ramp < duration
    if t<=0: return 0.
    if t>=duration: return 1.
    if t>duration-ramp: return 1.-progress(duration-t,duration,ramp)
    if t>=ramp: return (t-.5*ramp)/(duration-ramp)
    x = t/ramp
    return ramp*x**3*(1.-.5*x)/(duration-ramp)


def handheld(t,u):
    # No translational noise. Let the camera settle at both ends. Only the cloth and
    # jacket react to individual short kicks. The operator feels broad, filtered gusts.
    def wave(hz,phase): return math.sin(math.tau*hz*t+phase)
    gust = sum(sign*pulse(t,c,.48) for sign,c in zip((1,-1,1,-1),PULSES))
    strength = 4*u*(1-u)
    return tuple(strength*v for v in (
        .134*wave(.173,.5)+.061*wave(.483,1.8)+.080*gust,
        .067*wave(.239,.9)+.029*wave(.611,2.1)+.038*gust,
        .091*wave(.197,1.4)+.035*wave(.421,.1)-.043*gust))


def pinhole(pos,lens,xy):
    """Place the surveyed tower point on a specified pinhole ray without shifting the gate."""
    a,b = (xy[0]-.5)*51.5/lens,(xy[1]-.5)*51.5*9/(16*lens)
    sight = (V((0,0,308))-pos).normalized()
    pitch = math.asin(sight.z*math.sqrt((1.+a*a+b*b)/(1.+b*b)))-math.atan(b)
    yaw = math.atan2(a,math.cos(pitch)-b*math.sin(pitch))
    sight.z = 0.
    return (Q(Z,yaw) @ sight.normalized()).to_track_quat('-Z','Y') @ Q(X,pitch)


def bake(cam,coords):
    data = cam.data
    carriers = [O['Whip'], O['Jacket hem']]
    assert not cam.parent and not cam.constraints and cam.rotation_mode=='QUATERNION'
    paths = {cam:('location','rotation_quaternion'), data:('lens','dof.aperture_fstop','dof.focus_distance'),
             **{o:('rotation_euler',) for o in carriers}}
    times = [source(i)+off for i in range(N) for off in EDGES]
    # Preserve only the wardrobe animation. No donor camera channel is sampled.
    costume = {o:[V(values_at(channels(o),'rotation_euler',f)) for f in times] for o in carriers}
    for block in paths: block.animation_data_clear()
    cam.delta_location, cam.delta_rotation_quaternion = (0,0,0),Q()
    data.sensor_fit, data.sensor_width = 'HORIZONTAL', 51.5
    data.shift_x = data.shift_y = 0.
    data.clip_start,data.clip_end = .055,68000.
    data.dof.focus_object, data.dof.use_dof = None, True
    anchor = coords['current_camera']['design_snapshot']
    start = V(anchor['start'])
    axes = np.array([anchor[k] for k in ('right','forward','up')])
    assert np.allclose(axes @ axes.T,np.eye(3),atol=1.e-6)
    slide = np.asarray(RAIL) @ axes
    relay = O[PACK].matrix_world @ V((.02584,-.14352,.106))
    hood = O[CROWN].matrix_world @ V((0,-.116,.036))
    near = (relay.lerp(hood,.18)-start).dot(pinhole(start,LENS[0],TOWER_START) @ -Z)
    assert 1.90<near<2.08,near
    prev = None
    keys = []
    for j,f in enumerate(times):
        t = seconds(f)
        # Parameterize the rail on the closed interval of frame centres. Keep wind
        # frequencies and rack timing on the actual 30 Hz presentation clock.
        u = progress(t*N/(N-1),DURATION,EASE_S)
        pull = progress(t-RACK[0],RACK[1]-RACK[0],.90)
        pos = V(np.asarray(start)+u*slide)
        lens = LENS[0]+u*(LENS[1]-LENS[0])
        target = [a+(b-a)*u for a,b in zip(TOWER_START,TOWER_END)]
        angles = handheld(t,u)
        roll,pitch,yaw = map(math.radians,angles)
        rot = (pinhole(pos,lens,target) @ Q(Z,roll) @ Q(X,pitch) @ Q(Y,yaw)).normalized()
        if prev is not None and prev.dot(rot)<0: rot.negate()
        prev = rot.copy()
        cam.location, cam.rotation_quaternion = pos, rot
        data.lens = lens
        data.dof.aperture_fstop = 2.2+pull
        data.dof.focus_distance = 1./((1.-pull)/near+pull/1280.)
        kick = sum(pulse(t,c)-.34*pulse(t,c+.132,.077) for c in PULSES)
        for o,strength in zip(carriers,(.235,.145)):
            o.rotation_euler = costume[o][j]+V((-.45,.89,.31))*(kick*strength)
        for o,props in paths.items():
            for k in props: assert o.keyframe_insert(data_path=k,frame=f)
        keys.append(dict(src_frame=f,offset=EDGES[j%3],time_s=t,progress=u,camera_location=list(pos),
                         rotation_wxyz=list(rot),lens_mm=data.lens,fstop=data.dof.aperture_fstop,
                         focus_m=data.dof.focus_distance,angles_deg=list(angles),gust_response=kick,
                         carrier_rotations={o.name:list(o.rotation_euler) for o in carriers}))
    counts = {}
    for o in paths:
        curves = channels(o)
        counts[o.id_type+' / '+o.name] = len(curves)
        for fc in curves:
            assert len(fc.keyframe_points)==len(times)
            for k,f in zip(fc.keyframe_points,times):
                assert abs(k.co.x-f)<.0001
                k.interpolation='LINEAR'
            fc.update()
            assert all(k.interpolation=='LINEAR' for k in fc.keyframe_points)
    assert [len(channels(o)) for o in paths]==[7,3,3,3],counts
    dots = [Q(a['rotation_wxyz']).dot(Q(b['rotation_wxyz'])) for a,b in zip(keys,keys[1:])]
    assert min(dots)>.999
    log('Baked', len(keys), 'samples per channel', counts, 'minimum quaternion dot', min(dots))
    return dict(samples=keys, keys_per_channel=len(times), channels=counts, shutter_edges=list(EDGES),
                interpolation='LINEAR', quaternion_hemisphere_continuous=min(dots)>.999, axes=axes.tolist(), min_adjacent_q_dot=min(dots))


class Nodes:
    """Small socket helpers shared by the material and geometry graphs."""
    def __init__(self, tree):
        self.tree, self.depth, self.rows = tree, {}, {}

    def node(self, kind, inputs=None, label='', **settings):
        n = self.tree.nodes.new(kind)
        if label: n.label = label
        for k,v in settings.items(): setattr(n,k,v)
        col = 0
        for k,v in (inputs or {}).items():
            if isinstance(v, bpy.types.NodeSocket):
                self.tree.links.new(v, n.inputs[k])
                col = max(col, 1+self.depth[v.node.name])
            else: n.inputs[k].default_value = v
        n.location = (col*220, -self.rows.get(col,0)*320)
        self.depth[n.name] = col
        self.rows[col] = self.rows.get(col,0)+1
        return n.outputs

    def op(self, op, *args):
        return self.node('ShaderNodeMath',dict(enumerate(args)), operation=op)[0]

    def vec(self, op, a, b):
        ins = {0:a, 'Scale' if op=='SCALE' else 1:b}
        outputs = self.node('ShaderNodeVectorMath',ins,operation=op)
        return outputs['Value' if op=='DOT_PRODUCT' else 'Vector']

    def scale(self, v, x): return self.vec('SCALE',v,x)
    def plus(self, a, b): return self.vec('ADD',a,b)
    def add(self, a, b): return self.op('ADD',a,b)
    def mul(self, a, b): return self.op('MULTIPLY',a,b)
    def mad(self, a, b, c): return self.op('MULTIPLY_ADD',a,b,c)
    def sin(self, x): return self.op('SINE',x)
    def cos(self, x): return self.op('COSINE',x)
    def attr(self, name, kind='FLOAT'):
        return self.node('GeometryNodeInputNamedAttribute', {'Name':name}, name, data_type=kind)['Attribute']
    def ramp(self, x, a,b,c=0.,d=1.):
        return self.node('ShaderNodeMapRange',{0:x,1:a,2:b,3:c,4:d},clamp=True,interpolation_type='SMOOTHSTEP')[0]


class Motion(Nodes):
    def __init__(self, obj):
        tree = D.node_groups.new(obj.name, 'GeometryNodeTree')
        super().__init__(tree)
        for io in ('INPUT','OUTPUT'):
            tree.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
        obj.modifiers.new('Wind / fractional frame','NODES').node_group = tree
        obj.cycles.use_deform_motion = True
        self.mesh = self.node('NodeGroupInput')['Geometry']
        self.pos = self.node('GeometryNodeInputPosition')[0]
        clock = self.node('GeometryNodeInputSceneTime',label='frame including shutter subframes')['Frame']
        self.t = self.mul(self.add(clock,-FIRST),1/(STEP*FPS))

    def gust(self):
        value = 0.
        for c in PULSES:
            u = self.mul(self.add(self.t,-c),1/.063)
            value = self.add(value,self.op('EXPONENT',self.mul(-.5,self.mul(u,u))))
        return value

    def finish(self, pos):
        out = self.node('GeometryNodeSetPosition',{'Geometry':self.mesh,'Position':pos},'Stable topology')
        self.node('NodeGroupOutput',{'Geometry':out[0]})


def surface(name, rgb, snow=False, plain=False, glow=None):
    mat = D.materials.new(PREFIX+name)
    if not mat.node_tree: mat.use_nodes = True
    mat.node_tree.nodes.clear()
    g = Nodes(mat.node_tree)
    color = (*rgb,1.)
    opts = {'Base Color':color,'Roughness':.77}
    if snow:
        strength = (4.8 if plain else 1.55) if glow is None else glow
        opts.update({'Emission Color':(.81,.92,1.,1.), 'Emission Strength':strength})
        mat.cycles.emission_sampling='NONE'
    elif not plain:
        geo = g.node('ShaderNodeNewGeometry')
        # Object coordinates keep the fibre scale in metres across the three pieces.
        coords = g.node('ShaderNodeTexCoord')['Object']
        weave = g.node('ShaderNodeTexNoise',{'Vector':coords,'Scale':540.,'Detail':2.})[0]
        grain = g.node('ShaderNodeTexNoise',{'Vector':coords,'Scale':61.,'Detail':3.})[0]
        face = g.vec('DOT_PRODUCT',geo['Normal'],(-.741797,.670625,.42))
        frost = g.ramp(g.mad(face,.21,grain),.61,.92,0.,.70)
        dyed = g.node('ShaderNodeMixRGB',{0:weave,1:tuple(x*.56 for x in rgb)+(1.,),2:color})[0]
        opts['Base Color'] = g.node('ShaderNodeMixRGB',{0:frost,1:dyed,2:(.74,.84,.92,1.)})[0]
        opts['Normal'] = g.node('ShaderNodeBump',{'Height':weave,'Strength':.34,'Distance':.00075})[0]
        opts['Sheen Weight'] = .32
    shader = g.node('ShaderNodeBsdfPrincipled',opts)
    g.node('ShaderNodeOutputMaterial',{'Surface':shader[0]})
    return mat


def geometry(name, parent, verts, faces, materials, attrs):
    mesh = D.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    for mat in materials: mesh.materials.append(mat)
    for k, values in attrs.items():
        array = np.ascontiguousarray(values, dtype=np.float32)
        vector = array.ndim==2
        assert len(array)==len(mesh.vertices)
        attribute = mesh.attributes.new(k,'FLOAT_VECTOR' if vector else 'FLOAT','POINT')
        attribute.data.foreach_set('vector' if vector else 'value',array.ravel())
    obj = D.objects.new(name,mesh)
    S.collection.objects.link(obj)
    obj.parent = parent
    assert obj.name == name
    return obj


def fabric(obj, orange, thickness):
    obj.data.polygons.foreach_set('use_smooth',np.ones(len(orange),dtype=bool))
    obj.data.polygons.foreach_set('material_index',np.asarray(orange,dtype=np.int32))
    sub = obj.modifiers.new('Tailored Catmull-Clark','SUBSURF')
    sub.levels = sub.render_levels = 1
    thick = obj.modifiers.new('Wool / bound edges','SOLIDIFY')
    thick.thickness, thick.offset, thick.use_rim = thickness, 0., True
    thick.material_offset_rim = 0
    return obj


# A column of the wrap has two plump rolls separated by a narrow diagonal tuck.
# Explicit skins keep both contact and seam measurements independent of modifier order.
SECTORS = 160
ROLL = 10
CLEARANCE = .0015
PAD = .0002
PROBE_RADIUS = .210


def soften(values, passes):
    for _ in range(passes):
        values = .25*(np.roll(values,1,axis=-1)+2*values+np.roll(values,-1,axis=-1))
    return values


def neck_poses(root, body, samples, center):
    # Cast from inside the backpack antenna's radius. Reject entire rigid groups only
    # when their evaluated bounds cannot meet the sampling cylinder, even at the shutter.
    poses = [[] for _ in body.groups]
    for key in samples:
        seek(key['src_frame'])
        graph = C.evaluated_depsgraph_get()
        for group,rows in zip(body.groups,poses):
            rows.append(local_matrix(group.root.evaluated_get(graph),root.evaluated_get(graph)))
    seek(FIRST)
    shell = []
    for group,rows in zip(body.groups,poses):
        mats = np.unique(rows,axis=0)
        axis = mats[:,:3,:3] @ center + mats[:,:3,3]
        half_box = np.array([PROBE_RADIUS+.005,PROBE_RADIUS+.005,.085])
        extent = np.abs(mats[:,:3,:3]) @ half_box
        keep = ((axis+extent>=group.lo)&(axis-extent<=group.hi)).all(axis=1)
        if group.root.name=='Whip':
            # The local antenna box is long and oblique. Bound its actual vertices as
            # well to avoid including the empty corners of that box in the sweep.
            for k in np.flatnonzero(keep):
                pts = (group.vertices-mats[k,:3,3]) @ mats[k,:3,:3]
                pts = pts[group.indices]
                keep[k] = np.any(np.all((pts.max(axis=1)>=center-half_box)&
                                        (pts.min(axis=1)<=center+half_box),axis=1))
        if keep.any(): shell.append((group,mats[keep]))
    assert any(g.root.name==CROWN for g,_ in shell)
    log('Neck envelope',len(samples),[(g.root.name,len(m)) for g,m in shell])
    return shell


def radial_hits(group, poses, origin, radial):
    outer = origin+PROBE_RADIUS*radial
    start = outer.reshape(-1,3)
    unit = np.broadcast_to(radial,outer.shape).reshape(-1,3)
    radius = np.zeros(len(start))
    cast = group.tree.ray_cast
    for mat in poses:
        rays = transform(mat,start)
        directions = -unit @ mat[:3,:3].T
        distances = np.fromiter((cast(p,d,PROBE_RADIUS)[3] for p,d in zip(rays,directions)),float,len(start))
        np.fmax(radius,PROBE_RADIUS-distances,out=radius)  # a missed ray has NaN distance
    return radius.reshape(outer.shape[:-1])


def fitting_limits(shell):
    # Cluster only the nearest-distance queries. The maximum possible displacement of
    # ANY triangle under a rigid pose change is bounded by that of its eight box corners.
    # Radial hits themselves use every distinct pose, with no angular decimation.
    for group,mats in shell:
        box = np.where(np.arange(8)[:,None] & [1,2,4],group.hi,group.lo)
        # Use the inverse (body part -> explorer) for the world-space displacement.
        boxes = (box-mats[:,None,:3,3]) @ mats[:,:3,:3]
        pending = np.ones(len(mats),bool)
        while pending.any():
            k = np.flatnonzero(pending)[0]
            distance = np.linalg.norm(boxes-boxes[k],axis=2).max(axis=1)
            cluster = distance<=.00040
            yield group.tree,mats[k],float(distance[cluster].max())
            pending[cluster] = False


def fit_radius(body_radius,origin,unit,shell):
    # Start with radial ease. At sloped panels and ice ridges, radial clearance alone
    # is insufficient. Raise the fabric until the *normal* distance clears the pile.
    base = body_radius+.00265
    r = np.maximum(base,soften(base,4))
    limits = list(fitting_limits(shell))
    log('Rigid envelope distance bounds',len(limits))
    # Leave room for the rounded returns where they turn over collar ice. These
    # approach the lip obliquely, so also probe the two courses beyond the hems.
    hems = origin[[0,-1]].copy()
    hems[:,:,2] += np.array([[-.0011],[.0011]])
    rims = np.maximum.reduce([radial_hits(g,m,hems,unit) for g,m in shell])
    r[[0,-1]] = np.maximum(r[[0,-1]],rims+.00265)
    ease = np.full_like(r,.00285)
    ease[[0,1,-2,-1]] = .00315
    for iteration in range(14):
        p = (origin+r[...,None]*unit).reshape(-1,3)
        lift = np.zeros(len(p))
        for tree,mat,slack in limits:
            target = ease.ravel()+slack
            nearest = tree.find_nearest
            cap = float(target.max())
            dist = np.fromiter((nearest(x,cap)[3] for x in transform(mat,p)),float,len(p))
            np.fmax(lift,target-dist,out=lift)
        if lift.max()<.00001: break
        r += np.where(lift>.00001,1.22*lift+.00008,0.).reshape(r.shape)
        if iteration<2: r = np.maximum(r,soften(r,1))
    # A tiny rime ridge can lie between four well-cleared cloth vertices. Test both
    # possible quad diagonals and the edges, and distribute the extra ease locally.
    cols = np.arange(r.size).reshape(r.shape)
    pairs = np.concatenate([np.column_stack((cols[:len(cols)-dj].ravel(),
                            np.roll(cols[dj:],di,axis=1).ravel()))
                            for dj,di in ((0,1),(1,0),(1,1),(1,-1))])
    for _ in range(6):
        points = (origin+r[...,None]*unit).reshape(-1,3)
        mid = points[pairs].mean(axis=1)
        lift = np.zeros(len(mid))
        for tree,mat,slack in limits:
            target = .00270+slack
            find = tree.find_nearest
            dist = np.fromiter((find(x,target)[3] for x in transform(mat,mid)),float,len(mid))
            np.fmax(lift,target-dist,out=lift)
        if lift.max()<.00001: break
        delta = np.zeros(r.size)
        np.maximum.at(delta,pairs,lift[:,None])
        r += (1.28*delta+.00008*(delta>0.)).reshape(r.shape)
        pairs = pairs[lift>.00001]
    # Check the rounded bindings as well as the flat skin, including the centre of
    # the inner-to-outer transition. The body may curve over the lip between rays.
    for _ in range(5):
        edge = origin[[0,-1]]+r[[0,-1],:,None]*unit
        lip = hems+(r[[0,-1],:,None]+.00305)*unit
        controls = np.stack([lip,.5*(lip+edge),.5*(lip+np.roll(lip,1,axis=1)),
                             .5*(lip+np.roll(edge,1,axis=1)),.5*(lip+np.roll(edge,-1,axis=1))])
        lift = np.zeros(len(controls.reshape(-1,3)))
        for tree,mat,slack in limits:
            target = .00265+slack
            find = tree.find_nearest
            dist = np.fromiter((find(x,target)[3] for x in transform(mat,controls.reshape(-1,3))),float,len(lift))
            np.fmax(lift,target-dist,out=lift)
        if lift.max()<.00001: break
        delta = lift.reshape(len(controls),2,SECTORS).max(axis=0)
        r[[0,-1]] += 1.2*np.maximum.reduce([delta,np.roll(delta,1,axis=1),np.roll(delta,-1,axis=1)])
    return r


def wrap(root,mats,center,body,samples):
    shell = neck_poses(root,body,samples,center)
    a = np.arange(SECTORS)*math.tau/SECTORS
    unit = np.stack((np.cos(a),np.sin(a),np.zeros_like(a)),axis=1)
    static = next((g,m) for g,m in shell if g.root==root)
    # Follow the actual insulated rim. The hood can sit several cm INBOARD of this
    # edge at the nape. Do not shrink the upper course over the lip into that void.
    levels = center[2]+np.arange(-.012,.08,.001)
    scan = np.broadcast_to(center,(len(levels),SECTORS,3)).copy()
    scan[:,:,2] = levels[:,None]
    rim = radial_hits(*static,scan,unit)
    crest = np.where(rim>.115,levels[:,None],0.).max(axis=0)
    assert crest.min()>levels[0],crest.min()
    top = np.minimum(crest+.001,soften(crest,14))-.003
    bottom = center[2]-.035+.004*np.cos(2*a)-.002*np.sin(3*a+.3)
    middle = .51*top+.49*bottom+.004*np.sin(2*a+.5)+.0017*np.sin(5*a)
    u = np.linspace(0.,2.,2*ROLL+1)[:,None]
    z = bottom+(middle-bottom)*np.minimum(u,1.)+(top-middle)*np.maximum(0.,u-1.)
    assert np.diff(z,axis=0).min()>.0007
    origin = np.broadcast_to(center,(*z.shape,3)).copy()
    origin[:,:,2] = z
    hits = [radial_hits(g,m,origin,unit) for g,m in shell]
    contour = np.maximum.reduce(hits)
    assert contour.min()>.105 and contour.max()<PROBE_RADIUS-.010,(contour.min(),contour.max())
    radius = fit_radius(contour,origin,unit,shell)
    inner = origin+radius[...,None]*unit
    # Roll the cloth back into the tuck and add oblique, low-relief bias wrinkles.
    loft = np.abs(np.sin(np.pi*u))**.65
    bias = .00065*np.sin(7*a+4*u)+.00035*np.cos(13*a-6*u)
    thickness = .0061+loft*(.00285+bias)
    outer = inner+thickness[...,None]*unit
    rings = [*inner[::-1]]
    for row,sign in ((0,-1),(-1,1)):
        lip = .5*(inner[row]+outer[row])+[0.,0.,sign*.0011]
        if sign<0: rings.extend([lip,*outer])
        else: rings.append(lip)
    verts = np.vstack(rings)
    faces,orange = [],[]
    first = len(inner)+1
    for j in range(len(rings)):
        for i in range(SECTORS):
            k = j*SECTORS+i
            l = j*SECTORS+(i+1)%SECTORS
            faces.append((k,l,(l+SECTORS)%len(verts),(k+SECTORS)%len(verts)))
            orange.append(j-first in (1,2*ROLL-2))
    obj = geometry(SCARF,root,verts.tolist(),faces,mats,{
        'Wrap inside':np.repeat(np.arange(len(rings))<len(inner),SECTORS),
        'Wrap outside':np.repeat((np.arange(len(rings))>=first)&(np.arange(len(rings))<first+len(outer)),SECTORS)})
    obj.data.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    obj.data.polygons.foreach_set('material_index',np.asarray(orange,dtype=np.int32))
    info = dict(envelope_samples=len(samples),sectors=SECTORS,inner_courses=len(inner),rolls=2,
                z_range_m=[float(verts[:,2].min()),float(verts[:,2].max())],
                height_range_m=[float(np.min(top-bottom)),float(np.max(top-bottom))],
                thickness_range_m=[float(thickness.min()),float(thickness.max())],
                median_thickness_m=float(np.median(thickness)),
                median_radial_ease_m=float(np.median(radius-contour)),
                crown_poses=next(len(m) for g,m in shell if g.root.name==CROWN))
    log('Wrap',info)
    return obj,outer,info


def smooth5(t):
    t = min(1.,max(0.,t))
    return t*t*t*(10.+t*(-15.+6.*t))


def ribbon(root,mats,outer,wind,idx,shoulder):
    length,width = TAILS[idx]
    side = Z.cross(wind).normalized()
    # Trace a full-width piece of each roll. The lower end peels off earlier, so it
    # follows its own tangent behind the upper end rather than crossing the same line.
    peel = math.atan2(wind.y,wind.x)-math.pi/2+(-.125 if idx else .135)
    stop = round(peel*SECTORS/math.tau)
    rows = np.arange(1,ROLL)+(0 if idx else ROLL)
    finish = outer[rows,stop]
    k = stop
    path = [0.]
    while path[-1]<.14*length:
        ds = np.linalg.norm(outer[rows,k]-outer[rows,k-1],axis=1).mean()
        path.append(path[-1]+float(ds))
        k -= 1
    seam = [(k+i,.14*(1.-d/path[-1])) for i,d in enumerate(reversed(path))]
    free = [(None,float(s)) for s in np.linspace(.14,1.,49)[1:]]
    along,across,flight,verts,faces,orange = [],[],[],[],[],[]
    # Ease the first free centimetres off the collar along its local tangent, with
    # the lower edge held over the raised shoulder seam until it clears the yoke.
    tangent = V(finish.mean(axis=0)-outer[rows,stop-3].mean(axis=0))
    tangent.z = 0.
    tangent.normalize()
    angle = stop*math.tau/SECTORS
    normal = V((math.cos(angle),math.sin(angle),0.))
    center = V(finish.mean(axis=0))+.0006*normal
    for j,(col,s) in enumerate(seam+free):
        d = max(0.,s-.14)*length
        release = smooth5(d/.22)
        q = max(0.,(s-.14)/.86)
        for l,row in enumerate(rows):
            t = l/(len(rows)-1)
            # Gather the broad knit into the roll, keeping both selvedges narrow.
            w = (.5*math.sin(math.pi*(t-.5)))*width
            if col is not None:
                a = col*math.tau/SECTORS
                p = V(outer[row,col])+.0006*V((math.cos(a),math.sin(a),0.))
            else:
                lead = tangent.lerp(wind,smooth5(d/.26))
                arc = (.044 if idx else .050)*smooth5(d/.20)*(1.-smooth5((d-.21)/.32))
                sag = (-.054 if idx else .045)*q*q-(.033 if idx else .019)*math.sin(math.pi*q)*release
                spread = (-.126 if idx else .045)*smooth5(q)
                p = center+lead*d+normal*(.019*release)+side*spread+Z*(arc+sag)
                p += (V(finish[l])+.0006*normal-center)*(1.-release)
            along.append(s)
            flight.append(release)
            across.append(w)
            verts.append(p)
            m = len(verts)-1
            if j and l:
                n = len(rows)
                faces.append((m-n-1,m-1,m,m-n))
                orange.append(l in (1,n-1) or j==len(seam)+len(free)-3)
    obj = geometry(SCARF+(' / secondary' if idx else ' / main'),root,verts,faces,mats,
                   {'Hem distance':along,'Weft':across,'Unfurled':flight})
    g = Motion(obj)
    s,w,free_edge = g.attr('Hem distance'),g.attr('Weft'),g.attr('Unfurled')
    def wave(hz,cycles,phase):
        return g.mad(g.t,-math.tau*hz,g.mad(s,math.tau*cycles,phase+idx*1.57))
    a,b,c = wave(5.2,.89,.2),wave(11.8,2.07,.73),wave(19.5,3.31,1.64)
    gust = g.gust()
    power = g.op('POWER',s,1.68)
    amp = g.mul(power,.54 if idx else 1.)
    lean = g.mad(gust,.14,g.mad(g.sin(a),.095,g.mul(g.cos(b),.025)))
    lift = g.mad(gust,.070,g.mad(g.cos(a),.121,g.mad(g.sin(b),.028,g.mul(g.sin(c),.012))))
    twist = g.mad(power,g.mad(g.sin(a),.83,g.mul(g.sin(b),.37)),1.97 if idx else 1.16)
    # Camber the cross-section and let a travelling crease turn the edges under.
    bias = g.mul(w,2./width)
    curl = g.mul(g.mul(bias,bias),g.mad(g.sin(g.add(b,bias)),.012,.006))
    y = g.mad(amp,lean,g.mad(w,g.cos(twist),g.mul(curl,g.sin(twist))))
    z = g.mad(amp,lift,g.mad(w,g.sin(twist),g.mul(curl,g.mul(-1.,g.cos(twist)))))
    x = g.mul(amp,g.mad(g.cos(b),.012,g.mad(gust,-.036,-.027)))
    wave_offset = g.plus(g.scale(wind,x),g.plus(g.scale(side,y),g.scale(Z,z)))
    cloth = g.plus(g.pos,g.scale(wave_offset,free_edge))
    # Let the lower edge ride over the measured pad/yoke before gravity can pull it
    # down behind the arm. A soft contact zone avoids a sharp clamp at the sleeve.
    px,py,pz = g.node('ShaderNodeSeparateXYZ',{'Vector':cloth})[:3]
    support = g.mul(g.ramp(px,.395,.445,1.,0.),g.ramp(py,-.185,-.135))
    gap = g.op('SUBTRACT',shoulder+.007,pz)
    push = g.mul(.5,g.add(gap,g.op('SQRT',g.mad(gap,gap,.000144))))
    g.finish(g.plus(cloth,g.scale(Z,g.mul(g.mul(push,support),free_edge))))
    return fabric(obj,orange,.0021)


def xyz(mesh):
    co = np.empty(len(mesh.vertices)*3,np.float32)
    mesh.vertices.foreach_get('co',co)
    return co.reshape(-1,3)


def transform(matrix, points):
    m = np.asarray(matrix,dtype=float)
    return points @ m[:3,:3].T + m[:3,3]


def triangles(mesh):
    mesh.calc_loop_triangles()
    ids = np.empty(len(mesh.loop_triangles)*3,np.int32)
    mesh.loop_triangles.foreach_get('vertices',ids)
    return ids.reshape(-1,3)


def local_matrix(parent, obj):
    # Subtract translations in double precision before going into the metre-scale body frame.
    return np.linalg.inv(np.asarray(parent.matrix_world,dtype=float)) @ np.asarray(obj.matrix_world,dtype=float)


def make_scarf(root, wind, graph, body, samples):
    mats = [surface('Weathered charcoal wool',(.052,.061,.073)),surface('Rescue oxide',(.63,.128,.034))]
    collar = O[GORGET].evaluated_get(graph)
    pts = transform(local_matrix(root,collar),xyz(collar.data))
    center = .5*(pts.min(axis=0)+pts.max(axis=0))
    center[2] = pts[:,2].max()-.064
    neck,outer,info = wrap(root,mats,center,body,samples)
    shoulder = max(body.shoulder_heights)
    return [neck,*(ribbon(root,mats,outer,wind,i,shoulder) for i in range(2))],info



def mesh_tree(points, faces):
    return BVHTree.FromPolygons(points.tolist(),faces.tolist(),all_triangles=True)


def impact_seeds(root, graph, wind, rng):
    # Intersect incoming tracks with actual wind-facing triangles. Store the strikes in the
    # hit object's space. Object Info follows the animated hood and the other parent transforms.
    names = ['OTS · Hood / wind shell', 'OTS · Shoulder / welded yoke',
             'OTS · Shoulder / welded yoke.001', 'OTS · Pack / waterproof canvas body', GORGET]
    sources = []
    for name in names:
        obj = O[name].evaluated_get(graph)
        matrix = local_matrix(root,obj)
        points = transform(matrix,xyz(obj.data))
        tree = mesh_tree(points,triangles(obj.data))
        picks = []
        for index in rng.permutation(len(points)):
            hit,normal,_,_ = tree.ray_cast(V(points[index])-wind*.85,wind,1.1)
            if hit is None or normal.dot(wind)>-.18: continue
            tangent = (wind-normal*wind.dot(normal)).normalized()
            # Powder loses most of its normal momentum and brushes along the shell.
            down = Z-normal*normal.z
            kick = (normal*rng.uniform(.08,.18)+tangent*.95-down*rng.uniform(.02,.16)).normalized()
            picks.append((list(hit),list(kick),list(normal)))
            if len(picks)==48: break
        assert len(picks)==48,(name,len(picks))
        sources.append((name,np.asarray(picks),matrix))
    return sources


def crystal_mesh(name,root,vel,attrs,rng,fine=False):
    # One complete, elongate octahedron per crystal. Opposite vertex pairs recover the
    # exact centroid and size of each live flake in the evaluated mesh, without proxy counts.
    count = len(vel)
    y = np.cross(vel,[0.,0.,1.])
    y /= np.linalg.norm(y,axis=1)[:,None]
    z = np.cross(vel,y)
    if fine:
        radius = rng.uniform(.00055,.00120,(count,1))
        x = vel*radius*rng.uniform(1.3,2.2,(count,1))
    else:
        radius = rng.uniform(.00075,.0023,(count,1))
        x = vel*radius*rng.uniform(2.,5.,(count,1))
    y *= radius
    z *= radius*.79
    verts = np.stack((x,y,-x,-y,z,-z),axis=1).reshape(-1,3)
    shell = np.array([p for k in range(4) for p in ((k,(k+1)%4,4),((k+1)%4,k,5))])
    faces = (shell[None,:,:]+6*np.arange(count)[:,None,None]).reshape(-1,3)
    ice = surface(name.split(' / ')[-1]+' / ice',(.85,.925,1.),snow=True,glow=.45 if fine else None)
    obj = geometry(name,root,verts.tolist(),faces.tolist(),[ice],
                   {k:np.repeat(v,6,axis=0) for k,v in attrs.items()})
    obj.visible_shadow = obj.visible_diffuse = obj.visible_glossy = False
    obj.visible_transmission = obj.visible_volume_scatter = False
    obj['r22_atmosphere'] = True
    return obj


def snow_flight(obj, cam, wind, sources=None):
    g = Motion(obj)
    period = 4./FPS
    # Wrap only half-way BETWEEN exposures. Stagger the particles by whole output frames.
    cycle = g.add(g.mul(g.t,1/period),g.attr('Phase'))
    age = g.op('FRACT',cycle)
    dt = g.mul(g.add(age,-.5),period)
    # Change lanes only during the closed shutter, so successive passages are distinct.
    index = g.op('FLOOR',cycle)
    seed = g.mad(index,2.399963,g.attr('Eddy'))
    def info(o):
        return g.node('GeometryNodeObjectInfo',{'Object':o},o.name,transform_space='RELATIVE')
    if not sources:
        speed = g.attr('Speed')
        # Integral of a compact parabolic pulse: the derivative of each smoothstep
        # has unit peak after normalization, giving 24..38 m/s at rest, 46 at the crest.
        mid = g.op('SUBTRACT',g.t,dt)
        integral = 0.
        for c in PULSES:
            half = .116
            def primitive(t): return g.ramp(t,c-half,c+half,0.,4*half/3)
            integral = g.add(integral,g.op('SUBTRACT',primitive(g.t),primitive(mid)))
        distance = g.mad(g.op('SUBTRACT',46.,speed),integral,g.mul(speed,dt))
        p = g.plus(g.attr('Origin','FLOAT_VECTOR'),g.scale(wind,distance))
        jitter = g.plus(g.scale(Z,g.mul(.28,g.sin(seed))),
                        g.scale(Z.cross(wind).normalized(),g.mul(.44,g.cos(seed))))
        p = g.plus(p,jitter)
        gate = g.mul(g.ramp(age,0.,.12),g.ramp(age,.88,1.,1.,0.))
    else:
        site = g.attr('Site','FLOAT_VECTOR')
        origin = (0.,0.,0.)
        for index,(name,_,_) in enumerate(sources):
            target = info(O[name])
            scaled = g.vec('MULTIPLY',site,target['Scale'])
            local = g.node('FunctionNodeRotateVector',{'Vector':scaled,'Rotation':target['Rotation']})[0]
            mask = g.op('COMPARE',g.attr('Emitter'),float(index),.1)
            origin = g.plus(origin,g.scale(g.plus(target['Location'],local),mask))
        # Long per-grain cycle (2.4..4.2 s) prevents 7.5 Hz in-place twitching at fixed sites.
        # Adhered frost stays completely calm and steady (no pop-on/pop-off blinking).
        stuck = g.attr('Stuck')
        sliding = g.op('SUBTRACT',1.,stuck)
        spray_period = g.attr('SprayPeriod')
        spray_cycle = g.add(g.op('DIVIDE',g.t,spray_period),g.attr('Phase'))
        spray_index = g.op('FLOOR',spray_cycle)
        spray_seed = g.mad(spray_index,2.399963,g.attr('Eddy'))
        spray_age_s = g.mul(g.op('FRACT',spray_cycle),spray_period)
        u = g.op('MINIMUM',g.op('DIVIDE',spray_age_s,.22),1.)
        sweep = g.mul(u,g.op('SUBTRACT',2.,u))
        reach = g.mad(sweep,g.mad(g.sin(spray_seed),.035,.22),.021)
        p = g.plus(origin,g.scale(g.attr('Deflection','FLOAT_VECTOR'),g.mul(sliding,reach)))
        skim = g.mul(g.ramp(u,0.,.18),g.ramp(u,.42,.98,1.,0.))
        gate = g.mad(stuck,1.,g.mul(sliding,skim))
    # The camera only feathers opacity/size. It never transports the particles.
    camera = info(cam)
    axis = g.node('FunctionNodeRotateVector',{'Vector':(0.,0.,-1.),'Rotation':camera['Rotation']})[0]
    depth = g.vec('DOT_PRODUCT',g.vec('SUBTRACT',p,camera['Location']),axis)
    gate = g.mul(gate,g.mul(g.ramp(depth,.85,.99),g.ramp(depth,3.03,3.20,1.,0.)))
    g.finish(g.plus(p,g.scale(g.pos,gate)))


def make_snow(root, cam, wind, graph):
    rng = np.random.default_rng(220301)
    sources = impact_seeds(root,graph,wind,rng)
    n = 3200
    # Sweep broad crosswind lanes through, behind and in front of the subject in local space.
    side = np.asarray(Z.cross(wind).normalized())
    origin = (rng.uniform(-1.62,1.03,(n,1))*side + rng.uniform(-.32,.66,(n,1))*np.asarray(wind)
              + rng.uniform(.54,2.54,(n,1))*[0.,0.,1.])
    speeds = rng.uniform(24.,38.,n)
    phase = lambda count: (rng.integers(0,4,count)+rng.uniform(.26,.74,count))/4
    cross = crystal_mesh(CROSS,root,np.tile(np.asarray(wind),(n,1)),
                         {'Origin':origin,'Speed':speeds,'Phase':phase(n),'Eddy':rng.uniform(0.,math.tau,n)},rng)
    snow_flight(cross,cam,wind)
    sites, kicks, indices, adhered, contacts = [], [], [], [], []
    for index,(_,picks,matrix) in enumerate(sources):
        log('Strike surface', sources[index][0], 'scale',np.linalg.norm(matrix[:3,:3],axis=0))
        attached = np.arange(len(picks))<STICK_PER_EMITTER
        adhered.extend(attached)
        contacts.extend(transform(np.linalg.inv(matrix),picks[:,0,:]))
        sites.extend(transform(np.linalg.inv(matrix),picks[:,0,:]+.00045*attached[:,None]*picks[:,2,:]))
        kicks.extend(picks[:,1,:])
        indices.extend([index]*len(picks))
    # Stagger airborne blow-off phases uniformly across the 2.4..4.2 s cycle so every frame has
    # sparse smooth wisps without any fixed site looping rapidly.
    adhered_arr = np.asarray(adhered,dtype=bool)
    spray_phase = rng.uniform(0.,1.,len(sites))
    sliding_idx = np.flatnonzero(~adhered_arr)
    spray_phase[sliding_idx] = rng.permutation((np.arange(len(sliding_idx))+rng.uniform(.15,.85,len(sliding_idx)))/len(sliding_idx))
    spray = crystal_mesh(SPRAY,root,np.asarray(kicks),
                         {'Site':sites,'Deflection':kicks,'Emitter':indices,'Phase':spray_phase,
                          'Eddy':rng.uniform(0.,math.tau,len(sites)),'Stuck':adhered,
                          'SprayPeriod':rng.uniform(2.4,4.2,len(sites))},rng,fine=True)
    snow_flight(spray,cam,wind,sources)
    return [cross,spray],[n,len(sites)],[name for name,_,_ in sources],np.asarray(contacts),np.asarray(adhered)


def storm_routes():
    routes = {}
    for part in ('Front','Foehn'):
        name = 'R8 / Stormlight / '+part
        outputs = [n for n in D.materials[name].node_tree.nodes if n.type=='OUTPUT_MATERIAL']
        routes[name] = bool(outputs) and all(not n.inputs['Volume'].is_linked for n in outputs)
    assert all(routes.values()),routes
    return routes


def inspect_source(coords, rigs):
    """Compare both unmodified source ranges before clearing any animation."""
    root = O[coords['explorer_root']['name']]
    fixed = [root,O[PACK],O[GORGET],O[pipeline.RIDGE_MESH],O['Tower cable anchor plate']]
    swinging = [O[CROWN],O['Whip'],O['Jacket hem']]
    assert {o for o in root.children_recursive if o.animation_data}==set(swinging)
    actors = fixed+swinging+[O['Atlas'],O['Kestrel.0']]
    poses, visibility, counts = [], [], []
    log('Survey hidden actors', [o.name for o in actors if o.hide_render])
    for f in range(WIDE[0],WIDE[1]+1):
        seek(f)
        graph = C.evaluated_depsgraph_get()
        poses.append(np.array([np.asarray(o.evaluated_get(graph).matrix_world,dtype=float) for o in actors]))
        counts.append([len(O[n].evaluated_get(graph).data.vertices) for n in SPEC.snow])
        try:
            pipeline.check_visibility(S,'S01',pipeline.L4,rigs)
        except AssertionError:
            visibility.append(False)
        else:
            visibility.append(all(storm_routes().values()) and not any(o.hide_render for o in actors if o.type=='MESH'))
    def summary(start,end):
        sl = slice(start-WIDE[0],end-WIDE[0]+1)
        mats = np.asarray(poses[sl])
        topology = np.asarray(counts[sl])
        valid = bool(np.isfinite(mats).all() and all(visibility[sl]) and (topology>0).all()
                     and (topology==topology[0]).all())
        stats = {}
        for obj,x in zip(actors,mats.swapaxes(0,1)):
            step = np.diff(x[:,:3,3],axis=0)
            speed = np.linalg.norm(step,axis=1)
            drift = float(np.abs(x-x[ORIGINAL[0]-start]).max())
            delta = float(np.abs(np.diff(x[:,:3,:3],axis=0)).max())
            acceleration = float(np.linalg.norm(np.diff(step,axis=0),axis=1).max())
            if obj in fixed: stable = drift<1e-6
            elif obj in swinging: stable = speed.max()<1e-5 and delta<.05
            elif obj.name=='Atlas': stable = speed.max()<.25 and acceleration<.025
            else: stable = 2.8<speed.min()<=speed.max()<3.2 and acceleration<.06
            stats[obj.name] = dict(max_matrix_delta_from_642=drift, max_rotation_matrix_step=delta,
                step_range_m=[float(speed.min()),float(speed.max())], max_step_change_m=acceleration,
                stable=bool(stable))
        stance = coords['explorer_root']['post_advance_stance']['stance_world']
        ok = valid and math.dist(stance,mats[0,0,:3,3])<.001 and all(r['stable'] for r in stats.values())
        log('Source survey',start,end,'visibility/topology',valid,'unstable', [n for n,r in stats.items() if not r['stable']])
        return dict(source_range=[start,end],frames=len(mats),visibility_and_topology=valid,
                    rig_vertices=topology[0].tolist(),objects=stats,passed=ok)
    wide, original = summary(*WIDE),summary(*ORIGINAL)
    assert original['passed'],original
    selected = wide if wide['passed'] else original
    return dict(wide=wide,original=original,selected=selected['source_range'],passed=selected['passed'])


def prepare():
    coords = read(COORDS)['S01']
    rigs = pipeline.visibility(S,'S01',pipeline.L4)
    r = S.render
    r.threads_mode, r.threads = 'FIXED',2
    r.resolution_x,r.resolution_y,r.resolution_percentage=1280,720,100
    r.pixel_aspect_x = r.pixel_aspect_y = 1.
    r.fps,r.fps_base = FPS,1.
    r.use_border = False
    r.use_motion_blur,r.motion_blur_shutter = True,SHUTTER
    timing = S.cycles if hasattr(S.cycles,'motion_blur_position') else r
    timing.motion_blur_position='CENTER'
    global FIRST, LAST, STEP
    cam = S.camera
    if sys.argv[-1]=='check':
        survey = inspect_source(coords, rigs)
    else:
        survey = read(AUDIT)['source_survey']
    FIRST,LAST = survey['selected']
    assert (FIRST,LAST) in (WIDE,ORIGINAL) and survey['passed']
    STEP = (LAST-FIRST)/(N-1)
    S.frame_start,S.frame_end = FIRST,LAST
    assert timing.motion_blur_position=='CENTER' and abs(r.motion_blur_shutter-SHUTTER)<1e-6
    log('Source for 180 exposures',FIRST,LAST,STEP)
    seek(FIRST)
    root = O[coords['explorer_root']['name']]
    bake_info = bake(cam,coords)
    rates(bake_info['samples'][1::3],'camera_location')
    rates(bake_info['samples'][1::3],'lens_mm')
    seek(FIRST)
    graph = C.evaluated_depsgraph_get()
    mat = root.evaluated_get(graph).matrix_world.copy()
    assert math.dist(mat.translation,coords['explorer_root']['post_advance_stance']['stance_world'])<.001
    assert math.dist(mat.to_scale(),(1.,1.,1.))<1e-5
    inv = mat.to_3x3().inverted()
    wind = (inv @ V(coords['wind_vector']['world'])).normalized()
    assert math.dist(wind,coords['wind_vector']['explorer_local'])<.0001
    flakes = (inv @ V(WIND)).normalized()
    body = [o for o in root.children_recursive if o.type in ('MESH','CURVE','SURFACE','FONT')
            and not o.hide_render and not o.hide_viewport]
    mannequin = Body(SimpleNamespace(root=root,body=body), graph)
    scarf,wrap_info = make_scarf(root,wind,graph,mannequin,bake_info['samples'])
    C.view_layer.update()
    snow, counts, emitters, sites, adhered = make_snow(root,cam,flakes,C.evaluated_depsgraph_get())
    seek(FIRST)
    pipeline.check_visibility(S,'S01',pipeline.L4,rigs)
    assert len(D.volumes)==17 and all(storm_routes().values())
    log('Constructed',len(body),'body parts,',len(scarf),'cloth objects and', counts,'crystals')
    return SimpleNamespace(cam=cam,rigs=rigs,root=root,body=body,scarf=scarf,snow=snow,counts=counts,
                           mannequin=mannequin,wrap_info=wrap_info,adhered=adhered,
                           wind=wind,flakes=flakes,emitters=emitters,sites=sites,bake=bake_info,survey=survey)



class Body:
    """Cache evaluated triangles in rigid parent frames. Apply the actual parent pose at each exposure."""
    def __init__(self,stage,graph):
        self.groups = []
        self.shoulder_heights = []
        roots = [O[CROWN],O['Whip'],O['Jacket hem'],stage.root]
        left = set(stage.body)
        for root in roots:
            parts = sorted(left.intersection(root.children_recursive),key=lambda o:o.name)
            left.difference_update(parts)
            points, faces, ends, names = [],[],[],[]
            offset = total = 0
            for part in parts:
                obj = part.evaluated_get(graph)
                mesh = obj.to_mesh()
                try:
                    if not len(mesh.polygons): continue
                    pts = transform(local_matrix(root,obj),xyz(mesh))
                    if part.name.startswith(('OTS · Shoulder / welded yoke','OTS · Lifter /','OTS · Load lifter /')):
                        self.shoulder_heights.append(float(pts[:,2].max()))
                    ids = triangles(mesh)
                    points.append(pts)
                    faces.append(ids+offset)
                    names.append(part.name)
                    offset += len(pts)
                    total += len(ids)
                    ends.append(total)
                finally: obj.to_mesh_clear()
            vertices,indices = np.vstack(points),np.vstack(faces)
            tree = mesh_tree(vertices,indices)
            self.groups.append(SimpleNamespace(root=root,tree=tree,ends=ends,names=names,
                               vertices=vertices if root.name=='Whip' else None,
                               indices=indices if root.name=='Whip' else None,
                               lo=vertices.min(axis=0),hi=vertices.max(axis=0),count=total))
        assert not left
        assert all(any(key in name for group in self.groups for name in group.names)
                   for key in (GORGET,'Hood / wind shell','Pack / waterproof canvas body','Shoulder / welded yoke'))
        log('Body BVHs', [(g.root.name,len(g.names),g.count) for g in self.groups])

    def clearance(self,root,verts,faces,inside=None):
        # Rigid groups use their own evaluated coordinate systems. Cache only the static
        # wrap/torso pair, and only while both the actual coordinates and transform match.
        best,lower,witness,intersections = .055,.055,None,0
        if inside is not None: gaps = np.full(int(inside.sum()),np.inf)
        for group in self.groups:
            rel = local_matrix(group.root,root)
            assert np.allclose(rel[:3,:3].T@rel[:3,:3],np.eye(3),atol=1.e-5),group.root.name
            fixed = group.root==root and inside is not None
            if fixed and hasattr(self,'fixed_pair'):
                old,mat,result = self.fixed_pair
                assert np.array_equal(verts,old) and np.array_equal(mat,rel)
            else:
                coords = verts.astype(float) if group.root==root else transform(rel,verts)
                result = self.group_distance(group,coords,faces)
                if fixed: self.fixed_pair = (verts.copy(),rel,result)
            if result is None: continue
            bound,dist,contact,overlaps = result
            if inside is not None: np.minimum(gaps,dist[inside],out=gaps)
            if dist.min()<best: best,witness = float(dist.min()),contact
            lower = min(lower,bound)
            intersections += overlaps
        report = dict(lower_m=max(0.,lower-PAD), nearest_vertex_capped_m=best, closest_pair=witness,
                      intersections=intersections)
        if inside is not None:
            assert gaps.max()<.025  # every inner point has an exact, uncapped nearest hit
            return report,gaps
        return report

    @staticmethod
    def group_distance(group,points,faces):
        cap = .025
        outside = np.maximum(group.lo-points,points-group.hi)
        if outside.min(axis=0).max()>cap: return None
        intersections = len(group.tree.overlap(mesh_tree(points,faces)))
        find = group.tree.find_nearest
        def nearest(x):
            d = np.fromiter((find(p,cap)[3] for p in x),float,len(x))
            return np.fmin(d,cap)
        ids = np.flatnonzero(outside.max(axis=1)<cap)
        dist = np.full(len(points),cap)
        dist[ids] = nearest(points[ids])
        contact = None
        k = int(dist.argmin())
        if dist[k]<cap:
            near,_,index,_ = find(points[k])
            contact = dict(object=group.names[np.searchsorted(group.ends,index,side='right')],
                           scarf_world=list(group.root.matrix_world @ V(points[k])),
                           body_world=list(group.root.matrix_world @ near))
        # For barycentric weights w and any body point b, squared distance is
        # sum(w_i |v_i-b|^2) - sum_{i<j}(w_i w_j |v_i-v_j|^2). The second sum
        # is <= longest_edge^2/3. Subdivide only faces whose bound is ambiguous.
        lower = cap**2
        tri,d2 = points[faces],dist[faces]**2
        for level in range(7):
            edges = tri-tri[:,[1,2,0]]
            longest2 = np.einsum('ijk,ijk->ij',edges,edges).max(axis=1)
            bound = d2.min(axis=1)-longest2/3.
            refine = bound<(CLEARANCE+PAD+.00004)**2
            if level==6 or not refine.any() or d2.min()<(CLEARANCE+PAD)**2:
                if bound.min()<(CLEARANCE+PAD)**2:
                    log('Clearance witness',group.root.name,level,tri[bound.argmin()],np.sqrt(d2[bound.argmin()]))
                lower = min(lower,float(bound.min()))
                break
            if not refine.all(): lower = min(lower,float(bound[~refine].min()))
            tri,d2 = tri[refine],d2[refine]
            mid = .5*(tri+tri[:,[1,2,0]])
            mid2 = nearest(mid.reshape(-1,3)).reshape(-1,3)**2
            split = [[0,3,5],[1,4,3],[2,5,4],[3,4,5]]
            tri = np.concatenate((tri,mid),axis=1)[:,split].reshape(-1,3,3)
            d2 = np.concatenate((d2,mid2),axis=1)[:,split].reshape(-1,3)
        return math.sqrt(max(0.,lower)),dist,contact,intersections


def solid_rays(graph, frozen, weather):
    from build_r22_master import SolidRays
    rays = SolidRays(graph,frozen)
    skip = [k for k,(obj,_) in enumerate(rays.items) if obj in weather]
    rays.lo[skip] = rays.hi[skip] = 1.e9
    return rays


def cast_camera(rays,cam,directions):
    hits = rays.cast(cam.matrix_world.translation,directions,512.)
    valid = [dict(ray=j,**hit) for j,hit in enumerate(hits) if hit]
    assert len(hits)==64 and valid
    return dict(ray_count=len(hits), nearest=min(valid,key=lambda h:h['distance_m']),
                collisions=[h for h in valid if h['distance_m']<=.45], solids=len(rays.items))


def project(cam, root):
    m = local_matrix(cam,root)
    def ndc(points):
        p = transform(m,points)
        depth = -p[:,2]
        uv = .5+p[:,:2]*(cam.data.lens/cam.data.sensor_width)*[1.,16/9]/np.maximum(1.e-8,depth[:,None])
        return np.column_stack((uv,depth))
    return ndc


def reference_travel_test(stage, meshes, crown):
    # Most forgiving corner of the proposed envelope for horizontal composition.
    # Measure the full evaluated scarf, without moving the actual camera or the subject.
    pos = V(np.array(stage.bake['samples'][1]['camera_location'])+np.array([.55,.50,.24]) @ stage.bake['axes'])
    q = pinhole(pos,52.,(.70,.50))
    rot = np.array(q.to_matrix(),dtype=float)
    def project_x(world):
        p = (np.asarray(world)-np.asarray(pos)) @ rot
        return .5+52./51.5*p[...,0]/(-p[...,2])
    return dict(right_forward_up_m=[.55,.50,.24],lens_mm=52.,tower_ndc=[.70,.50],
                head_x=float(project_x(crown @ V((0,-.03,.168)))),
                scarf_left_x=float(project_x(transform(stage.root.matrix_world,np.vstack(meshes))).min()))


def measure_snow(stage, graph, cam, project_local, rays):
    visible, limits, sample = [], [], []
    for obj,count in zip(stage.snow,stage.counts):
        ev = obj.evaluated_get(graph)
        co = xyz(ev.data).reshape(count,6,3)
        points = co.mean(axis=1,dtype=float)
        radius = .5*np.linalg.norm(co[:,1]-co[:,3],axis=1)
        x,y,z = project_local(points).T
        live = radius>.0004
        assert live.any() and z[live].min()>=.849 and z[live].max()<=3.201
        limits.append([float(z[live].min()),float(z[live].max())])
        selected = live & (x>0)&(x<1)&(y>0)&(y<1)&(z>=BAND[0])&(z<=BAND[1])
        world = transform(ev.matrix_world,points[selected])
        deltas = world-np.array(cam.matrix_world.translation)
        lengths = np.linalg.norm(deltas,axis=1)
        hits = rays.cast(cam.matrix_world.translation,[V(d) for d in deltas/lengths[:,None]],float(lengths.max())) if len(lengths) else []
        clear = sum(1 for hit,dist in zip(hits,lengths) if not hit or hit['distance_m']>=dist-.0002)
        visible.append(clear)
        sample.append(dict(in_frame_in_band=len(hits),occluded=len(hits)-clear,live_crystals=int(live.sum())))
        if obj.name==SPRAY:
            start = np.vstack([transform(local_matrix(stage.root,O[name].evaluated_get(graph)),sites)
                               for name,sites in zip(stage.emitters,np.split(stage.sites,len(stage.emitters)))])
            gaps = np.linalg.norm(points-start,axis=1)
            stuck = stage.adhered
            offsets = [float(gaps[~stuck].min()),float(gaps[~stuck].max())]
            adhesion = [float(gaps[stuck].min()),float(gaps[stuck].max())]
            pinned_visible = sum(1 for mask,hit,dist in zip(stuck[selected],hits,lengths)
                                 if mask and (not hit or hit['distance_m']>=dist-.0002))
    return dict(crosswind_visible=visible[0],impact_visible=visible[1],visible_total=sum(visible),
                live_depth_ranges_m=limits,impact_offset_m=offsets,counts_before_occlusion=sample,
                adhered_gap_m=adhesion,adhered_visible=pinned_visible,adhered_live=int((stuck&live).sum()))


def cloth_mesh(obj, graph):
    mesh = obj.evaluated_get(graph).data
    co = xyz(mesh)
    assert np.isfinite(co).all() and (len(co)>len(obj.data.vertices) or obj.name==SCARF)
    return co


def point_values(obj,graph,name):
    mesh = obj.evaluated_get(graph).data
    s = np.empty(len(mesh.vertices),np.float32)
    mesh.attributes[name].data.foreach_get('value',s)
    return s


def wrap_ids(obj,graph):
    return tuple(point_values(obj,graph,'Wrap '+side)>.5 for side in ('inside','outside'))


def tip_ids(obj,graph):
    s = point_values(obj,graph,'Hem distance')
    assert s.max()>.995
    return np.flatnonzero(s>s.max()-.001)


def extrema(rows,key):
    a = np.asarray([r[key] for r in rows])
    return [float(a[:,0].min()),float(a[:,0].max()),float(a[:,1].min()),float(a[:,1].max())]


def within(bounds,x,y): return x[0]<=bounds[0]<=bounds[1]<=x[1] and y[0]<=bounds[2]<=bounds[3]<=y[1]


def evaluate(stage):
    from build_r22_master import sphere
    from render_trailer_r22 import look_functions
    fx = look_functions(S).fx
    weather = {o for o in S.objects if fx(o) or o.get('r22_atmosphere') or 'Pelting ' in o.name or
               o.name.startswith(('R21 / OTS Ridge Spindrift','Vapour trail','Crystalline wake','Kestrel_R18_','Atlas_R18_'))}
    assert not weather.intersection(stage.scarf) and set(stage.snow)<=weather
    graph = C.evaluated_depsgraph_get()
    # Check the tightest end of the moving gate before the 540-sample BVH pass.
    seek(LAST)
    graph = C.evaluated_depsgraph_get()
    cam = stage.cam.evaluated_get(graph)
    end_meshes = [cloth_mesh(o,graph) for o in stage.scarf]
    end_crown = O[CROWN].evaluated_get(graph).matrix_world
    edge = float(project(cam,stage.root)(np.vstack(end_meshes))[:,0].min())
    log('Reference travel',reference_travel_test(stage,end_meshes,end_crown),'adjusted edge',edge,
        'end head',list(world_to_camera_view(S,cam,end_crown @ V((0,-.03,.168)))))
    assert edge>.01,edge
    seek(FIRST)
    graph = C.evaluated_depsgraph_get()
    body = stage.mannequin
    _,main,secondary = stage.scarf
    tip = [tip_ids(o,graph) for o in (main,secondary)]
    wrap_faces = triangles(stage.scarf[0].evaluated_get(graph).data)
    inside,outside = wrap_ids(stage.scarf[0],graph)
    outer_tree = mesh_tree(end_meshes[0],wrap_faces[outside[wrap_faces].all(axis=1)])
    roots = [point_values(o,graph,'Hem distance')<=.05 for o in (main,secondary)]
    stage.root_counts = [int(mask.sum()) for mask in roots]
    assert min(stage.root_counts)>0 and int(inside.sum())==SECTORS*(2*ROLL+1)
    directions = list(sphere())
    rows, cloth, particles, frozen = [],[],[],{}
    clock = time.monotonic()
    for j,key in enumerate(stage.bake['samples']):
        i = j//3
        seek(key['src_frame'])
        graph = C.evaluated_depsgraph_get()
        cam = stage.cam.evaluated_get(graph)
        mat = cam.matrix_world
        assert S.camera==stage.cam and math.dist(mat.translation,key['camera_location'])<.00025
        assert Q(key['rotation_wxyz']).dot(cam.rotation_quaternion.normalized())>.999999
        assert cam.data.shift_x==cam.data.shift_y==0 and abs(cam.data.sensor_width-51.5)<.0001
        assert abs(cam.data.lens-key['lens_mm'])<.0001 and abs(cam.data.dof.aperture_fstop-key['fstop'])<.0001
        assert abs(cam.data.dof.focus_distance-key['focus_m'])<.002
        assert all(math.dist(O[name].evaluated_get(graph).rotation_euler,angles)<.0001
                   for name,angles in key['carrier_rotations'].items())
        pipeline.check_visibility(S,'S01',pipeline.L4,stage.rigs)
        ndc = project(cam,stage.root)
        meshes = [cloth_mesh(o,graph) for o in stage.scarf]
        endpoints = [pts[idx].mean(axis=0,dtype=float) for pts,idx in zip(meshes[1:],tip)]
        all_ndc = ndc(np.vstack(meshes))
        assert all_ndc[:,2].min()>0
        bounds = np.stack([all_ndc.min(axis=0)[:2],all_ndc.max(axis=0)[:2]],axis=1).ravel().tolist()
        assert within(bounds,(.01,.99),(.01,.99)),(i,bounds)
        frame = dict(sample_index=i,src_frame=key['src_frame'],offset=key['offset'],ndc=bounds,
                     main_tip_world=transform(stage.root.matrix_world,endpoints[0]).tolist(),
                     tip_ndc=ndc(np.asarray(endpoints)).tolist())
        frame['clearance'] = []
        neck,frame['inner_gaps'] = body.clearance(stage.root,meshes[0],wrap_faces,inside)
        frame['wrap_fit'] = fit_stats(frame['inner_gaps'])
        frame['clearance'].append(neck)
        frame['root_gaps_m'] = []
        for obj,v,mask in zip((main,secondary),meshes[1:],roots):
            f = triangles(obj.evaluated_get(graph).data)
            frame['clearance'].append(body.clearance(stage.root,v,f))
            frame['root_gaps_m'].append(max(outer_tree.find_nearest(p)[3] for p in v[mask]))
        for c in frame['clearance']:
            assert c['intersections']==0 and c['lower_m']>=CLEARANCE,(j,c)
        assert max(frame['root_gaps_m'])<=.003,(j,frame['root_gaps_m'])
        if key['offset']!=0.:
            # The opening and closing meshes must be distinct, evaluated GN results.
            if key['offset']<0:
                opening = [xyz(o.evaluated_get(graph).data).reshape(n,6,3).mean(axis=1) for o,n in zip(stage.snow,stage.counts)]
            else:
                closing = [xyz(o.evaluated_get(graph).data).reshape(n,6,3).mean(axis=1) for o,n in zip(stage.snow,stage.counts)]
                delta = [b-a for a,b in zip(opening,closing)]
                speed = np.linalg.norm(delta[0],axis=1)*STEP*FPS/SHUTTER
                particles[-1].update(crosswind_speed_mps=[float(speed.min()),float(speed.max())],
                                     spray_motion_m=float(np.max(np.linalg.norm(delta[1],axis=1))))
            cloth.append(frame)
            continue
        cloth.append(frame)
        rays = solid_rays(graph,frozen,weather)
        if not rows:
            solid_names = {o.name for o,_ in rays.items if o not in weather}
            assert {pipeline.RIDGE_MESH,GORGET,SCARF,main.name,secondary.name}<=solid_names
        ray = cast_camera(rays,cam,directions)
        crown = O[CROWN].evaluated_get(graph).matrix_world
        if i==N-1: stage.travel_test = reference_travel_test(stage,meshes,crown)
        def mark(pt): return list(world_to_camera_view(S,cam,pt))
        rows.append(dict(sample_index=i,src_frame=key['src_frame'],camera_location=list(mat.translation),
                         rotation_wxyz=list(cam.rotation_quaternion),lens_mm=cam.data.lens,
                         focus_m=cam.data.dof.focus_distance,diopter=1./cam.data.dof.focus_distance,
                         fstop=cam.data.dof.aperture_fstop,scarf_ndc=bounds,
                         head_ndc=mark(crown @ V((0,-.03,.168))),head_center_ndc=mark(crown.translation),
                         tower_ndc=mark(V((0,0,308))),**ray))
        snow = measure_snow(stage,graph,cam,ndc,rays)
        assert snow['visible_total']>=120 and snow['impact_visible']>0,(i,snow)
        particles.append(dict(sample_index=i,src_frame=key['src_frame'],**snow))
        del rays
        if i in (0,89,90,179): log('Head / tower',rows[-1]['head_ndc'],rows[-1]['tower_ndc'])
        if i%10==0 or i==N-1 or min(c['lower_m'] for c in frame['clearance'])<CLEARANCE:
            log('Frame',i+1,'BVH',[(round(c['lower_m'],5),(c['closest_pair'] or {}).get('object')) for c in frame['clearance']],
                'scarf NDC',np.round(bounds,3),'snow',snow['visible_total'],'nearest',round(ray['nearest']['distance_m'],4),
                'elapsed',round(time.monotonic()-clock,1))
    assert len(rows)==len(particles)==N and len(cloth)==3*N
    return rows,cloth,particles,body



def rates(rows,key):
    """Finite differences on the evaluated camera, including float32 world-coordinate quantization."""
    x = np.asarray([r[key] for r in rows],dtype=float).reshape(len(rows),-1)
    delta = np.diff(x,axis=0)
    span = x[-1]-x[0]
    length = float(np.linalg.norm(span))
    projected = delta @ (span/length)
    rates = np.linalg.norm(delta,axis=1)*FPS
    mean,peak = float(rates.mean()),float(rates.max())
    ratio = peak/mean
    # A step-to-step change larger than 16% of the average step rejects abrupt
    # transitions even when the single-frame peak remains below the speed cap.
    variation = float(np.linalg.norm(np.diff(delta,axis=0),axis=1).max()*FPS/mean)
    reverse = int((projected < 0).sum())
    result = dict(units='m/s' if key=='camera_location' else 'mm/s',samples=len(rows),intervals=len(delta),
                  endpoint_delta=span.tolist(),travel=length,mean=mean,peak=peak,peak_over_mean=ratio,
                  min_signed_step=float(projected.min()),max_step_change_over_mean=variation,
                  reverse_steps=reverse,threshold=1.18,no_jumps=variation<=.16,
                  passed=ratio<=1.18 and reverse==0 and variation<=.16)
    log(key,result)
    assert result['passed'],result
    return result


def camera_metrics(stage,rows,centers):
    speed = rates(rows,'camera_location')
    zoom = rates(rows,'lens_mm')
    keys = stage.bake['samples']
    rail = np.array(stage.bake['axes']) @ speed['endpoint_delta']
    assert np.allclose(rail,RAIL,atol=.0002),rail
    # Project all shutter samples along the rail as well as testing the frame centres.
    for label in ('camera_location','lens_mm'):
        x = np.array([k[label] for k in keys]).reshape(len(keys),-1)
        assert np.min(np.diff(x,axis=0) @ (x[-1]-x[0]))>=0,label
    diopters = 1./np.array([k['focus_m'] for k in keys])
    fstop = np.array([k['fstop'] for k in keys])
    clock = np.array([k['time_s'] for k in keys])
    monotone = bool((np.diff(diopters)<=0).all() and (np.diff(fstop)>=0).all())
    focus = dict(curve='Integrated cubic smoothstep velocity in diopters, 0.90 s ramps',
                 window_s=list(RACK),duration_s=round(RACK[1]-RACK[0],3),monotone=monotone,
                 start_diopter=float(diopters[0]),end_diopter=float(diopters[-1]),
                 max_diopter_step=float(np.abs(np.diff([r['diopter'] for r in rows])).max()),
                 passed=bool(monotone and (diopters[clock<=RACK[0]]==diopters[0]).all()
                             and (diopters[clock>=RACK[1]]==1./1280.).all()))
    assert focus['passed'],focus
    head,center,tower = [extrema(rows,k) for k in ('head_ndc','head_center_ndc','tower_ndc')]
    def inside(row,key,x,y):
        a,b,z=row[key]
        return x[0]<=a<=x[1] and y[0]<=b<=y[1] and z>0
    marks = [dict(frame=i+1,head_ndc=rows[i]['head_ndc'][:2],tower_ndc=rows[i]['tower_ndc'][:2],
                  scarf_xyxy=[centers[i]['ndc'][k] for k in (0,2,1,3)],
                  main_tip_ndc=centers[i]['tip_ndc'][0][:2],lens_mm=rows[i]['lens_mm'],focus_m=rows[i]['focus_m'])
             for i in (0,N//2-1,N//2,N-1)]
    assert all(r['head_ndc'][2]>0 and r['tower_ndc'][2]>0 for r in rows)
    tower_path = np.array([r['tower_ndc'][:2] for r in rows])
    head_path = np.array([r['head_ndc'][:2] for r in rows])
    tower_steps = np.diff(tower_path,axis=0)
    tower_step = float(np.linalg.norm(tower_steps,axis=1).max())
    head_step = float(np.linalg.norm(np.diff(head_path,axis=0),axis=1).max())
    composition = dict(head_ndc_range=head,head_center_ndc_range=center,tower_ndc_range=tower,
        keyframes=marks, max_tower_step=tower_step,max_head_step=head_step,
        reference_travel_test=stage.travel_test,
        head_passed=within(head,(.065,.26),(.60,.83)) and within(center,(.055,.30),(.48,.78))
            and inside(rows[0],'head_ndc',(.20,.24),(.72,.81)) and head_step<.005
            and head[0]<.15 and bool(head_path[-1,1]<head_path[0,1]),
        tower_passed=within(tower,(.52,.70),(.44,.56)) and tower_step<.002
            and inside(rows[0],'tower_ndc',(.52,.58),(.44,.50)) and inside(rows[-1],'tower_ndc',(.62,.70),(.50,.56)))
    log('Composition',composition)
    return speed,zoom,rail.tolist(),focus,composition


def fit_stats(gaps):
    median,p90 = np.percentile(gaps,[50,90])
    return dict(median_wrap_gap_m=float(median),p90_wrap_gap_m=float(p90),max_wrap_gap_m=float(gaps.max()))


def fit_audit(stage,cloth):
    limits = dict(median_wrap_gap_m=.0045,p90_wrap_gap_m=.0085,max_wrap_gap_m=.015)
    count = len(cloth)
    gaps = np.stack([row.pop('inner_gaps') for row in cloth])
    assert gaps.shape==(N*len(EDGES),SECTORS*(2*ROLL+1)) and np.isfinite(gaps).all()
    worst = {k:max(row['wrap_fit'][k] for row in cloth) for k in limits}
    fit = dict(**fit_stats(gaps),sample_count=count,inner_vertices_per_sample=gaps.shape[1],
               measured_distances=gaps.size,limits_m=limits,worst_sample=worst,
               method='All evaluated inner skin vertices to nearest body triangle at each shutter sample')
    fit['passed'] = all(max(fit[k],worst[k])<=v for k,v in limits.items())
    per_tail = np.array([row['root_gaps_m'] for row in cloth])
    assert per_tail.shape==(count,2) and np.isfinite(per_tail).all()
    worst_root = float(per_tail.max())
    seam = dict(tail_root_seam_m=worst_root,threshold_m=.003,max_s=.05,sample_count=count,
                main_max_m=float(per_tail[:,0].max()),secondary_max_m=float(per_tail[:,1].max()),
                vertices_per_tail=stage.root_counts,
                method='Maximum distance over both evaluated tail skins to exterior wrap triangles',
                passed=worst_root<=.003)
    log('Wrap fit',fit,'seams',seam)
    return fit,seam


def audit(stage):
    rows,cloth,particles,body = evaluate(stage)
    centers = cloth[1::3]
    values = np.array([r['ndc'] for r in cloth])
    bounds = dict(x=[float(values[:,0].min()),float(values[:,1].max())],
                  y=[float(values[:,2].min()),float(values[:,3].max())])
    tips = np.array([r['main_tip_world'] for r in centers])
    amplitude = float(np.linalg.norm(tips-tips[0],axis=1).max())
    peak = float(np.linalg.norm(np.diff(tips,axis=0),axis=1).max()*FPS)
    motion = [math.dist(a['main_tip_world'],b['main_tip_world']) for a,b in zip(cloth[::3],cloth[2::3])]
    distances = [d for r in cloth for d in r['clearance']]
    fit,seam = fit_audit(stage,cloth)
    clearance = dict(sample_count=len(cloth),min_clearance_m=min(d['lower_m'] for d in distances), threshold_m=CLEARANCE,
                     nearest_vertex_m=min(d['nearest_vertex_capped_m'] for d in distances),
                     collision_count=sum(d['intersections'] for d in distances),
                     bvh=[dict(frame=g.root.name,objects=g.names,triangles=g.count) for g in body.groups],
                     method='Evaluated rigid body BVHs vs solidified scarf triangles, triangle overlap and adaptive lower bound with 0.2 mm pad')
    clearance['passed'] = clearance['min_clearance_m']>=CLEARANCE and clearance['collision_count']==0
    assert clearance['passed'] and fit['passed'] and seam['passed'],(clearance,fit,seam)
    scarf = dict(objects=[o.name for o in stage.scarf],anchor=stage.root.name,wind_local=list(stage.wind),
                 main_tail_length_m=TAILS[0][0],main_tail_width_m=TAILS[0][1],secondary_tail_length_m=TAILS[1][0],
                 secondary_tail_width_m=TAILS[1][1],wrap_geometry=stage.wrap_info,wrap_fit=fit,tail_seam=seam,
                 tail_root_seam_m=seam['tail_root_seam_m'],
                 thickness_m=[stage.wrap_info['median_thickness_m'],*[o.modifiers[-1].thickness for o in stage.scarf[1:]]],
                 tail_subdivision=1,wave_frequencies_hz=[5.2,11.8,19.5],gust_pulses_s=list(PULSES),
                 endpoint_displacement_m=amplitude,endpoint_peak_speed_mps=peak,
                 min_open_close_delta_m=min(motion),clearance=clearance,ndc_bounds=bounds,
                 ndc_passed=within(bounds['x']+bounds['y'],(.01,.99),(.01,.99)),projected_samples=cloth)
    depths = np.array([r['live_depth_ranges_m'] for r in particles])
    speeds = np.array([r['crosswind_speed_mps'] for r in particles])
    live_range = [float(depths[:,:,0].min()),float(depths[:,:,1].max())]
    speed_range = [float(speeds.min()),float(speeds.max())]
    offset_range = [min(r['impact_offset_m'][0] for r in particles),max(r['impact_offset_m'][1] for r in particles)]
    attached = dict(sites=int(stage.adhered.sum()),total_sites=len(stage.adhered),steady_adhered=True,
                    spray_period_s=[2.4,4.2],
                    min_visible=min(r['adhered_visible'] for r in particles),
                    min_live=min(r['adhered_live'] for r in particles),
                    min_gap_m=min(r['adhered_gap_m'][0] for r in particles),
                    max_gap_m=max(r['adhered_gap_m'][1] for r in particles))
    attached['passed'] = (0<attached['sites']<attached['total_sites'] and attached['min_visible']>0
                          and .00025<=attached['min_gap_m']<=attached['max_gap_m']<=.00065)
    log('Snow adhesion',attached,'glancing travel',offset_range)
    snow = dict(layers=[dict(name=o.name,crystals=n,anchor=o.parent.name) for o,n in zip(stage.snow,stage.counts)],
                retained_layers=list(SPEC.snow),wind_world=list(WIND),wind_local=list(stage.flakes),
                impact_surfaces=stage.emitters,impact_offset_m=[.02,.30],adhesion=attached,
                impact_offset_scope='Airborne grains only',depth_m=[.85,3.2],live_depth_m=live_range,
                measured_shutter_speeds_mps=speed_range,measured_impact_offset_m=offset_range,
                contact_depth_band_m=list(BAND),frame_counts=particles,
                method='Centroids of nondegenerate ice crystals, camera frustum, axial depth, SolidRays line of sight',
                min_visible_particles=min(r['visible_total'] for r in particles),threshold_particles=120,
                stormlight_front_foehn_disconnected=all(storm_routes().values()))
    snow['passed'] = snow['min_visible_particles']>=120 and min(r['impact_visible'] for r in particles)>0
    nearest = min((dict(frame=r['sample_index']+1,**r['nearest']) for r in rows),key=lambda h:h['distance_m'])
    ray = dict(method='SolidRays / Fibonacci sphere',rays_per_frame=64,frames=len(rows),
               total_rays=sum(r['ray_count'] for r in rows),collision_count=sum(len(r['collisions']) for r in rows),
               radius_m=.45,threshold_m=.35,minimum_clearance_m=nearest['distance_m'],nearest=nearest)
    ray['passed'] = ray['total_rays']==N*64==11520 and ray['collision_count']==0 and ray['minimum_clearance_m']>.35
    speed,zoom,rail,focus,composition = camera_metrics(stage,rows,centers)
    angles = np.array([k['angles_deg'] for k in stage.bake['samples']])
    peaks = np.abs(angles).max(axis=0).tolist()
    handheld = dict(peak_angles_deg=dict(zip(('roll_deg','pitch_deg','yaw_deg'),peaks)),
                    gust_pulses_s=list(PULSES),gust_sigma_s=.48,breath_hz=[.173,.483,.239,.611,.197,.421],
                    keyframe_support=stage.bake,camera_clearance=ray)
    optics = [[rows[0][k],rows[-1][k]] for k in ('lens_mm','fstop','focus_m')]
    camera = dict(name=stage.cam.name,samples=rows,handheld=handheld,composition=composition,
                  speed_stats=speed,zoom_rate_stats=zoom,focus_pull=focus,
                  rail=dict(curve='C2 integrated smoothstep velocity',ease_s=EASE_S,cruise_s=DURATION-2*EASE_S,
                            right_forward_up_m=rail,start=rows[0]['camera_location'],end=rows[-1]['camera_location']),
                  output=dict(frames=N,source_range=[FIRST,LAST],fps=FPS,shutter=SHUTTER,sensor_width_mm=51.5,
                              shift=[0.,0.],lens_mm=optics[0],fstop=optics[1],focus_m=optics[2]))
    log('Scarf',bounds,amplitude,peak,'clearance',clearance['min_clearance_m'],clearance['nearest_vertex_m'])
    log('Contacts',snow['min_visible_particles'],live_range,speed_range,offset_range,'camera',ray,composition,peaks,optics)
    checks = dict(scarf_clearance=clearance['passed'],scarf_amplitude=amplitude>=.25,scarf_speed=peak>=2.5,
                  scarf_wrap_fit=fit['passed'],scarf_tail_seam=seam['passed'],
                  scarf_ndc=scarf['ndc_passed'],shutter_deformation=min(motion)>0,
                  snow_contact=snow['passed'],snow_depth=live_range[0]<1. and live_range[1]>3.05,
                  spray_offset=.02<=offset_range[0]<offset_range[1]<=.30,snow_adhesion=attached['passed'],
                  snow_flight=23.9<speed_range[0]<25 and 45<speed_range[1]<46.1 and all(r['spray_motion_m']>0 for r in particles),
                  composition=composition['head_passed'] and composition['tower_passed'],ray_clearance=ray['passed'],
                  handheld=all(0<peak<=hi for peak,hi in zip(peaks,(.35,.22,.25))),
                  speed=speed['passed'],zoom=zoom['passed'],focus=focus['passed'],source_survey=stage.survey['passed'],
                  optics=bool(np.allclose(optics[:2],[LENS,[2.2,3.2]],atol=.001) and 1.9<=optics[2][0]<=2.08
                              and optics[2][1]==1280.),
                  bake=len(stage.bake['samples'])==540 and stage.bake['quaternion_hemisphere_continuous'],
                  atmosphere=all(storm_routes().values()) and len(D.volumes)==17,
                  cpu=S.cycles.device=='CPU' and S.render.threads==2 and all(os.environ[k]==v for k,v in CPU_ENV.items()))
    result = dict(schema='s01-v3-6s-geometry-audit-v2',shot='S01',mode='check',gpu_used=False,rendered_frames=0,
                  source=str(MASTER),source_read_only=True,blender=bpy.app.version_string,threads=S.render.threads,
                  device=S.cycles.device,priority='BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW',
                  isolation={k:os.environ[k] for k in [*REDIRECT,*CPU_ENV]},resolution=[1280,720],frame_count=N,
                  duration_s=N/FPS,fps=FPS,shutter=SHUTTER,source_frames=[FIRST,LAST],key_frames=list(KEYS),
                  stormlight_routes=storm_routes(),volume_count=len(D.volumes),scarf=scarf,body_pelting=snow,
                  camera=camera,ray_clearance=ray,checks=checks,source_survey=stage.survey,source_step=STEP,
                  shutter_position='CENTER',speed_stats=speed,zoom_rate_stats=zoom)
    log('Geometry gates',checks)
    dump(TMP/'geometry.json',result)




def clay_materials(stage):
    import render_trailer_r22 as r22
    r22.look_functions(S).clay()
    porcelain = C.view_layer.material_override
    assert porcelain is not None
    for layer in S.view_layers:
        layer.material_override = None
        layer.samples = 0
    charcoal = surface('Clay / charcoal',(.029,.037,.052),plain=True)
    oxide = surface('Clay / oxide',(.76,.155,.035),plain=True)
    crystal = surface('Clay / ice',(.98,.99,1.),snow=True,plain=True,glow=2.8)
    frost_clay = surface('Clay / body frost',(.96,.97,.99),snow=True,plain=True,glow=.35)
    # Leave R21's transparent size/falloff shaders intact. Crosswind uses crisp snow streaks;
    # body frost/spray uses subtle low-glow matte snow so it never pops as bright LED dots.
    for obj in D.objects:
        if obj.type not in ('MESH','CURVE','FONT','SURFACE') or obj in stage.rigs: continue
        if (obj.get('r22_atmosphere') and obj not in stage.snow) or obj.name.startswith('R21 / OTS Ridge Spindrift'):
            obj.hide_render = obj.hide_viewport = True
            continue
        if obj in stage.scarf:
            obj.data.materials[0],obj.data.materials[1] = charcoal,oxide
        elif obj == stage.snow[0]: obj.data.materials[0] = crystal
        elif obj == stage.snow[1]: obj.data.materials[0] = frost_clay
        else:
            if not obj.material_slots: obj.data.materials.append(porcelain)
            for slot in obj.material_slots:
                slot.link = 'OBJECT'
                slot.material = porcelain
    pipeline.visibility(S,'S01',pipeline.L4)
    assert all(o.active_material==charcoal for o in stage.scarf)
    assert stage.snow[0].active_material==crystal and stage.snow[1].active_material==frost_clay


def render_pass(mode, stage):
    # Only reachable for an explicit, independently launched image job. Never choose a fallback GPU.
    import render_trailer_r22 as r22
    assert mode in MODES[1:] and sys.argv[-2:]==['--cycles-device','OPTIX']
    ref = read(AUDIT)
    assert ref['passed'] and ref['script']==fingerprint(SCRIPT) and ref['coordinates']==fingerprint(COORDS)
    assert ref['protected']['after'][str(MASTER)]==fingerprint(MASTER)
    assert ref['frame_count']==N and ref['key_frames']==list(KEYS)
    if mode in ('keys_clay','clay'):
        clay_materials(stage)
    else:
        grids = {v.name:[g.name for g in v.grids] if v.grids.load() else [] for v in D.volumes}
        assert len(grids)==17 and all('density' in names for names in grids.values())
        assert len(D.lights)==212 and not O['Stormlight · 10°'].hide_render
        assert all(layer.material_override is None for layer in S.view_layers)
    spp = 8 if mode in ('keys_clay','clay') else 12
    device = r22.configure(S,SimpleNamespace(backend='OPTIX',width=1280,height=720,batch_size=2,
                                             samples=spp,adaptive_threshold=.04,tile=512))
    r,cy = S.render,S.cycles
    r.use_motion_blur,r.motion_blur_shutter,r.use_persistent_data = True,SHUTTER,True
    r.image_settings.compression = 15
    cy.denoising_use_gpu = False
    if mode in ('keys_clay','clay'):
        cy.max_bounces,cy.diffuse_bounces,cy.glossy_bounces,cy.transmission_bounces,cy.volume_bounces=3,2,1,0,0
        cy.transparent_max_bounces=16
    for layer in S.view_layers: layer.samples=0
    assert '2070 SUPER' in device and 'OPTIX' in device and cy.device=='GPU' and cy.samples==spp
    assert cy.use_denoising and cy.denoiser=='OPENIMAGEDENOISE' and cy.denoising_prefilter=='FAST'
    assert all(k in cy.denoising_input_passes for k in ('ALBEDO','NORMAL')) and not cy.denoising_use_gpu
    assert os.environ['OIDN_DEFAULT_DEVICE']=='CPU' and r.threads==2
    log('Explicit render',mode,device,spp,cy.denoising_input_passes)
    frames = TMP/'frames720'
    frames.mkdir()
    schedule = KEYS if mode in ('keys_clay','keys') else range(1,N+1)
    for f in schedule:
        i = f-1
        expected = ref['camera']['samples'][i]
        seek(source(i))
        C.view_layer.update()
        pipeline.check_visibility(S,'S01',pipeline.L4,stage.rigs)
        assert all(storm_routes().values()) and all(not o.hide_render for o in stage.scarf+stage.snow)
        assert math.dist(stage.cam.matrix_world.translation,expected['camera_location'])<.00025
        assert abs(stage.cam.matrix_world.to_quaternion().dot(Q(expected['rotation_wxyz'])))>.999999
        assert abs(stage.cam.data.dof.focus_distance-expected['focus_m'])<.002
        assert abs(stage.cam.data.lens-expected['lens_mm'])<.0001
        path = frames/f'f{f:04d}.png'
        r.filepath = str(path)
        start = time.monotonic()
        status = bpy.ops.render.render(write_still=True)
        assert 'FINISHED' in status and r22.check_png(path,1280,720,full=True)
        log('Frame',f,'seconds',round(time.monotonic()-start,2))
    if mode in ('keys_clay','keys'):
        folder = OUT/('key_check_clay' if mode=='keys_clay' else 'key_check')
        assert folder.resolve()==folder and not folder.is_symlink()
        folder.mkdir(exist_ok=True)
        for f in KEYS:
            dest = folder/f'f{f:04d}.png'
            assert dest.resolve()==dest
            os.replace(frames/dest.name,dest)


def encode(mode):
    assert mode in ('clay','render')
    ffmpeg,ffprobe = map(shutil.which,('ffmpeg','ffprobe'))
    if not ffmpeg or not ffprobe: raise FileNotFoundError('ffmpeg and ffprobe required')
    name = 'clay' if mode=='clay' else 'lookdev'
    target = OUT/f'S01_v3_6s_{name}_720p_30fps.mp4'
    assert target.resolve()==target
    clip = TMP/target.name
    vf = 'scale=out_color_matrix=bt709:out_range=tv,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv'
    cmd = [ffmpeg,'-nostdin','-loglevel','error','-framerate','30','-start_number','1','-i',TMP/'frames720/f%04d.png',
           '-frames:v',str(N),'-an','-vf',vf,
           '-c:v','libx264','-threads','2','-crf','18','-pix_fmt','yuv420p',
           '-x264-params','colorprim=bt709:transfer=bt709:colormatrix=bt709',
           '-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',clip]
    subprocess.run(cmd,check=True,**host_options())
    meta = json.loads(subprocess.check_output([ffprobe,'-v','error','-show_streams','-count_frames','-of','json',clip],
                                              **host_options()))['streams']
    assert len(meta)==1
    video = meta[0]
    assert (video['width'],video['height'],video['codec_name'],video['pix_fmt'])==(1280,720,'h264','yuv420p')
    assert video['avg_frame_rate']=='30/1' and int(video['nb_read_frames'])==N and abs(float(video['duration'])-N/FPS)<.0001 and video['color_range']=='tv'
    assert all(video[k]=='bt709' for k in ('color_space','color_transfer','color_primaries'))
    os.replace(clip,target)
    log('Verified',target)


def worker():
    args = sys.argv[sys.argv.index('--')+1:]
    if args==['check']:
        assert '--cycles-device' not in sys.argv and all(os.environ[k]==v for k,v in CPU_ENV.items())
        S.cycles.device='CPU'
        stage = prepare()
        assert len(D.lights)==212 and not O['Stormlight · 10°'].hide_render
        assert all(layer.material_override is None for layer in S.view_layers)
        return audit(stage)
    assert args[0] in MODES[1:] and args[1:]==['--cycles-device','OPTIX']
    return render_pass(args[0],prepare())


if __name__=='__main__':
    if not __debug__: raise SystemExit('Run without -O. All safety assertions are required.')
    if 'bpy' in sys.modules: worker()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('mode',choices=MODES,nargs='?',default='check')
        run(parser.parse_args().mode)

