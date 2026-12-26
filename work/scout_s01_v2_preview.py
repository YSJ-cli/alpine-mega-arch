"""S01 v2. python -B work/scout_s01_v2_preview.py [check|keys|clay|render].
Only check runs by default. All jobs rebuild the same in-memory scene from the
read-only master. The three explicit image jobs require an identical passed check.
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
TMP = ROOT / '.tmp_s01_v2'
BASE = ROOT / 'outputs/Alpine_Transit_30s'
MASTER = BASE / 'MX_assets_r22_1_master_30fps.blend'
TRAILER = BASE / 'trailer_r22'
OUT = TRAILER / 's01_v2_preview'
AUDIT = OUT / 's01_v2_geometry_audit.json'
COORDS = TRAILER / 'r22_3_overhaul_coords.json'
BLENDER = Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
MODES = ('check', 'keys', 'clay', 'render')
KEYS = (1, 18, 34, 46, 60, 75)
N, FPS, FIRST, LAST, SHUTTER = 75, 30, 642, 702, .21
STEP = (LAST-FIRST)/(N-1)
EDGES = (-SHUTTER/2, 0., SHUTTER/2)
PULSES = (.55, 1.35, 2.05)
FALLS = (.42, 1.16, 1.92)
BAND = (1.65, 2.35)
WIND = (.741797, -.670625, -.15)
TAILS = ((.90, .13), (.56, .09))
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
        assert TMP.resolve() == Path('D:/alpine-mega-arch/.tmp_s01_v2')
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
                keys_executed=False, clay_executed=False, render_executed=False,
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


def impulse(t):
    # A short kick and a smaller, delayed arrest. Non-harmonic breathing and tremor continue between gusts.
    shock = sum(sign*(pulse(t,c)-.37*pulse(t,c+.137,.089)) for sign,c in zip((1,-1,1), PULSES))
    wave = lambda hz, phase: math.sin(math.tau*hz*t+phase)
    roll = 1.15*shock + .07*wave(.28,.6) + .041*wave(4.2,.3)
    pitch = .695*shock + .068*wave(.62,.2) + .033*wave(1.75,.8) + .024*wave(8.8,.7)
    yaw = .812*shock + .047*wave(.39,.9) + .035*wave(6.1,.2) + .021*wave(8.8,1.8)
    sink = -.031*sum(pulse(t,c,.068)-.23*pulse(t,c+.119,.079) for c in FALLS)
    return (roll,pitch,yaw), (.009*wave(.74,.35)-.012*shock, .008*wave(1.08,1.1), sink+.003*wave(.48,.2))


def bake(cam):
    # Read the actual donor F-curves before clearing their animation in this disposable scene.
    data = cam.data
    carriers = [O['Whip'], O['Jacket hem']]
    assert not cam.parent and not cam.constraints and cam.rotation_mode=='QUATERNION'
    paths = {cam:('location','rotation_quaternion'), data:('lens','dof.aperture_fstop','dof.focus_distance'),
             **{o:('rotation_euler',) for o in carriers}}
    times = [source(i)+off for i in range(N) for off in EDGES]
    donor = {o:[{k:values_at(channels(o), k, f) for k in props} for f in times] for o,props in paths.items()}
    for block in paths: block.animation_data_clear()
    data.sensor_fit, data.sensor_width = 'HORIZONTAL', 51.5
    data.shift_x = data.shift_y = 0.
    data.dof.focus_object, data.dof.use_dof = None, True
    prev = None
    keys = []
    for j, f in enumerate(times):
        base, glass = donor[cam][j], donor[data][j]
        q = Q(base['rotation_quaternion']).normalized()
        lens = glass['lens'][0]
        t = seconds(f)
        angles, shift = impulse(t)
        roll,pitch,yaw = map(math.radians, angles)
        rot = (q @ Q(Z,roll) @ Q(X,pitch) @ Q(Y,yaw)).normalized()
        if prev is not None and prev.dot(rot)<0: rot.negate()
        prev = rot.copy()
        # Trim the lateral push at the long end so the entire wrap clears the left gate.
        trim = .243*(lens-38)/5
        pos = V(base['location']) + q @ V((shift[0]-trim, shift[2], -shift[1]))
        cam.location, cam.rotation_quaternion = pos, rot
        data.lens = lens
        data.dof.aperture_fstop = glass['dof.aperture_fstop'][0]
        data.dof.focus_distance = glass['dof.focus_distance'][0]
        kick = sum(pulse(t,c)-.34*pulse(t,c+.132,.077) for c in PULSES)
        for o, strength in zip(carriers, (.235,.145)):
            o.rotation_euler = V(donor[o][j]['rotation_euler']) + V((-.45,.89,.31))*(kick*strength)
        for o, props in paths.items():
            for k in props: assert o.keyframe_insert(data_path=k, frame=f)
        keys.append(dict(src_frame=f, offset=EDGES[j%3], time_s=t, camera_location=list(pos),
                         rotation_wxyz=list(rot), lens_mm=lens, fstop=data.dof.aperture_fstop,
                         focus_m=data.dof.focus_distance, angles_deg=list(angles), gust_response=kick,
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
    assert min(dots)>0
    log('Baked', len(keys), 'samples per channel', counts, 'minimum quaternion dot', min(dots))
    return dict(samples=keys, keys_per_channel=len(times), channels=counts, shutter_edges=list(EDGES),
                interpolation='LINEAR', quaternion_hemisphere_continuous=min(dots)>0, min_adjacent_q_dot=min(dots))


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


def surface(name, rgb, snow=False, plain=False):
    mat = D.materials.new(PREFIX+name)
    if not mat.node_tree: mat.use_nodes = True
    mat.node_tree.nodes.clear()
    g = Nodes(mat.node_tree)
    color = (*rgb,1.)
    opts = {'Base Color':color,'Roughness':.77}
    if snow:
        opts.update({'Emission Color':(.81,.92,1.,1.), 'Emission Strength':4.8 if plain else 1.55})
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
    sub.levels = sub.render_levels = 2
    thick = obj.modifiers.new('Wool / bound edges','SOLIDIFY')
    thick.thickness, thick.offset, thick.use_rim = thickness, 0., True
    thick.material_offset_rim = 1
    return obj


def wrap(root, mats, center, wind):
    # A closed, softly gathered neck band. Its wind-side pleat is the origin of both tails.
    verts, faces, orange = [], [], []
    count = 80
    start = math.atan2(wind.y,wind.x)
    for j, dz in enumerate((-.031,-.025,-.012,-.003,.007,.019,.027,.033)):
        for k in range(count):
            a = start+math.tau*k/count
            r = .167+.004*math.sin(3*a+j*.7)+.003*math.cos(8*a-j*.83)
            verts.append(center+V((r*math.cos(a),(r+.012)*math.sin(a),dz+.004*math.sin(4*a+j*.21))))
            if j:
                m = k+j*count
                n = (k+1)%count+j*count
                faces.append((m-count,n-count,n,m))
                orange.append(j in (1,6))
    return fabric(geometry(SCARF,root,verts,faces,mats,{}),orange,.004)


def ribbon(root, mats, center, wind, idx):
    length, width = TAILS[idx]
    side = Z.cross(wind).normalized()
    anchor = center+wind*.158+side*(-.023 if idx else .018)+Z*(-.009 if idx else .009)
    verts, faces, orange, along, across = [], [], [], [], []
    widths = (-.5,-.415,-.26,0.,.26,.415,.5)
    for j in range(41):
        s = j/40
        for k,w in enumerate(widths):
            along.append(s)
            across.append(w*width*(.30+.70*min(1.,s*4)))
            verts.append(anchor+wind*(s*length))
            m = len(verts)-1
            if j and k:
                faces.append((m-8,m-1,m,m-7))
                orange.append(k in (1,6) or j in (37,38))
    obj = geometry(SCARF+(' / secondary' if idx else ' / main'),root,verts,faces,mats,
                   {'Hem distance':along,'Weft':across})
    g = Motion(obj)
    s,w = g.attr('Hem distance'),g.attr('Weft')
    def wave(hz, cycles, phase):
        return g.mad(g.t,-math.tau*hz,g.mad(s,math.tau*cycles,phase+idx*.81))
    a,b,c = wave(5.2,.83,.2),wave(11.8,1.91,.73),wave(19.5,3.16,1.64)
    gust = g.gust()
    amp = g.mul(g.op('POWER',s,1.65),.62 if idx else 1.)
    # A taut spine, lateral running creases, a twisting weft and short high-frequency ripples.
    lean = g.mad(gust,.14,g.mad(g.sin(a),.089,g.mul(g.cos(b),.022)))
    lift = g.mad(gust,.070,g.mad(g.cos(a),.111,g.mad(g.sin(b),.026,g.mul(g.sin(c),.011))))
    twist = g.mad(s,g.mad(g.sin(a),.68,g.mul(g.sin(b),.33)),.54 if idx else 1.08)
    y = g.mad(amp,lean,g.mad(w,g.cos(twist),g.mul(s,-.10 if idx else .015)))
    z = g.mad(amp,lift,g.mad(w,g.sin(twist),g.mul(s,-.058 if idx else .061)))
    x = g.mul(amp,g.mad(g.cos(b),.012,g.mad(gust,-.036,-.027)))
    p = g.plus(g.plus(g.pos,g.scale(wind,x)),g.plus(g.scale(side,y),g.scale(Z,z)))
    g.finish(p)
    return fabric(obj,orange,.0027)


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


def make_scarf(root, wind, graph):
    mats = [surface('Weathered charcoal wool',(.046,.054,.067)), surface('Rescue oxide',(.95,.143,.022))]
    collar = O[GORGET].evaluated_get(graph)
    pts = transform(local_matrix(root,collar),xyz(collar.data))
    center = V((*(.5*(pts.min(axis=0)+pts.max(axis=0)))[:2],float(pts[:,2].max()-.032)))
    log('Gorget center at wrap',list(center),'local wind',list(wind))
    return [wrap(root,mats,center,wind), *(ribbon(root,mats,center,wind,i) for i in range(2))]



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
            kick = (normal*rng.uniform(.5,1.2)+tangent*.84+Z*rng.uniform(-.22,.72)).normalized()
            picks.append((list(hit),list(kick)))
            if len(picks)==48: break
        assert len(picks)==48,(name,len(picks))
        sources.append((name,np.asarray(picks),matrix))
    return sources


def crystal_mesh(name,root,vel,attrs,rng):
    # One complete, elongate octahedron per crystal. Opposite vertex pairs recover the
    # exact centroid and size of each live flake in the evaluated mesh, without proxy counts.
    count = len(vel)
    y = np.cross(vel,[0.,0.,1.])
    y /= np.linalg.norm(y,axis=1)[:,None]
    z = np.cross(vel,y)
    radius = rng.uniform(.00075,.0023,(count,1))
    x = vel*radius*rng.uniform(2.,5.,(count,1))
    y *= radius
    z *= radius*.79
    verts = np.stack((x,y,-x,-y,z,-z),axis=1).reshape(-1,3)
    shell = np.array([p for k in range(4) for p in ((k,(k+1)%4,4),((k+1)%4,k,5))])
    faces = (shell[None,:,:]+6*np.arange(count)[:,None,None]).reshape(-1,3)
    ice = surface(name.split(' / ')[-1]+' / ice',(.85,.925,1.),snow=True)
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
        # Touch the surface at the start of each cycle, kick outwards and arc down.
        flight = g.mad(g.gust(),.14,g.mad(g.sin(seed),.07,.79))
        reach = g.mad(g.mul(age,flight),.298,.022)
        p = g.plus(origin,g.scale(g.attr('Deflection','FLOAT_VECTOR'),reach))
        p = g.plus(p,g.scale(Z,g.mul(g.mad(g.cos(seed),.048,.086),g.mul(age,g.op('SUBTRACT',1.,age)))))
        gate = g.mul(g.ramp(age,0.,.085),g.ramp(age,.75,1.,1.,0.))
    # The camera only feathers opacity/size. It never transports the particles.
    camera = info(cam)
    axis = g.node('FunctionNodeRotateVector',{'Vector':(0.,0.,-1.),'Rotation':camera['Rotation']})[0]
    depth = g.vec('DOT_PRODUCT',g.vec('SUBTRACT',p,camera['Location']),axis)
    gate = g.mul(gate,g.mul(g.ramp(depth,.85,.99),g.ramp(depth,3.03,3.20,1.,0.)))
    g.finish(g.plus(p,g.scale(g.pos,gate)))


def make_snow(root, cam, wind, graph):
    rng = np.random.default_rng(220301)
    sources = impact_seeds(root,graph,wind,rng)
    n = 2400
    # Sweep broad crosswind lanes through, behind and in front of the subject in local space.
    side = np.asarray(Z.cross(wind).normalized())
    origin = (rng.uniform(-1.62,1.03,(n,1))*side + rng.uniform(-.32,.66,(n,1))*np.asarray(wind)
              + rng.uniform(.54,2.54,(n,1))*[0.,0.,1.])
    speeds = rng.uniform(24.,38.,n)
    phase = lambda count: (rng.integers(0,4,count)+rng.uniform(.26,.74,count))/4
    cross = crystal_mesh(CROSS,root,np.tile(np.asarray(wind),(n,1)),
                         {'Origin':origin,'Speed':speeds,'Phase':phase(n),'Eddy':rng.uniform(0.,math.tau,n)},rng)
    snow_flight(cross,cam,wind)
    sites, kicks, indices = [], [], []
    for index,(_,picks,matrix) in enumerate(sources):
        log('Strike surface', sources[index][0], 'scale',np.linalg.norm(matrix[:3,:3],axis=0))
        sites.extend(transform(np.linalg.inv(matrix),picks[:,0,:]))
        kicks.extend(picks[:,1,:])
        indices.extend([index]*len(picks))
    spray = crystal_mesh(SPRAY,root,np.asarray(kicks),
                         {'Site':sites,'Deflection':kicks,'Emitter':indices,'Phase':phase(len(sites)),
                          'Eddy':rng.uniform(0.,math.tau,len(sites))},rng)
    snow_flight(spray,cam,wind,sources)
    return [cross,spray],[n,len(sites)],[name for name,_,_ in sources],np.asarray(sites)


def storm_routes():
    routes = {}
    for part in ('Front','Foehn'):
        name = 'R8 / Stormlight / '+part
        outputs = [n for n in D.materials[name].node_tree.nodes if n.type=='OUTPUT_MATERIAL']
        routes[name] = bool(outputs) and all(not n.inputs['Volume'].is_linked for n in outputs)
    assert all(routes.values()),routes
    return routes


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
    S.frame_start,S.frame_end = FIRST,LAST
    cam = S.camera
    seek(FIRST)
    root = O[coords['explorer_root']['name']]
    bake_info = bake(cam)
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
    scarf = make_scarf(root,wind,graph)
    C.view_layer.update()
    snow, counts, emitters, sites = make_snow(root,cam,flakes,C.evaluated_depsgraph_get())
    seek(FIRST)
    pipeline.check_visibility(S,'S01',pipeline.L4,rigs)
    assert len(D.volumes)==17 and all(storm_routes().values())
    log('Constructed',len(body),'body parts,',len(scarf),'cloth objects and', counts,'crystals')
    return SimpleNamespace(cam=cam,rigs=rigs,root=root,body=body,scarf=scarf,snow=snow,counts=counts,
                           wind=wind,flakes=flakes,emitters=emitters,sites=sites,bake=bake_info)



class Body:
    """Cache evaluated triangles in rigid parent frames. Apply the actual parent pose at each exposure."""
    def __init__(self,stage,graph):
        self.groups = []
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
                               lo=vertices.min(axis=0),hi=vertices.max(axis=0),count=total))
        assert not left
        assert all(any(key in name for group in self.groups for name in group.names)
                   for key in (GORGET,'Hood / wind shell','Pack / waterproof canvas body','Shoulder / welded yoke'))
        log('Body BVHs', [(g.root.name,len(g.names),g.count) for g in self.groups])

    def clearance(self, root, verts, faces):
        # Distance to any closed triangle set is 1-Lipschitz. Every point in a scarf triangle
        # is at most 2/3 of its longest edge from one vertex (largest barycentric weight).
        # Refine ambiguous faces, so a near miss between sample points cannot silently pass.
        best, lower, witness, intersections = .055, .055, None, 0
        for group in self.groups:
            rel = local_matrix(group.root,root)
            assert np.allclose(rel[:3,:3].T @ rel[:3,:3],np.eye(3),atol=1.e-5),group.root.name
            coords = verts if group.root==root else transform(rel,verts)
            gap = np.maximum(group.lo-coords,coords-group.hi).max(axis=1)
            if gap.min()>.09: continue
            intersections += len(group.tree.overlap(mesh_tree(coords,faces)))
            ids = faces[np.min(gap[faces],axis=1)<.09]
            for level in range(5):
                used = np.unique(ids)
                dist = np.full(len(coords),.09)
                for k in used:
                    near,_,idx,d = group.tree.find_nearest(coords[k],.09)
                    if idx is None: continue
                    dist[k] = d
                    if d < best:
                        best = d
                        witness = dict(object=group.names[np.searchsorted(group.ends,idx,side='right')],
                                       scarf_world=list(group.root.matrix_world @ V(coords[k])),
                                       body_world=list(group.root.matrix_world @ near))
                tri = coords[ids]
                longest = np.linalg.norm(tri-tri[:,[1,2,0]],axis=2).max(axis=1)
                bound = dist[ids].min(axis=1)-(2./3)*longest
                refine = bound<.00525
                if level==4 or not refine.any() or best<.00525:
                    lower = min(lower,float(bound.min()))
                    break
                if not refine.all(): lower=min(lower,float(bound[~refine].min()))
                a,b,c = tri[refine].transpose(1,0,2)
                coords = np.stack((a,b,c,(a+b)*.5,(b+c)*.5,(c+a)*.5),axis=1).reshape(-1,3)
                ids = (np.array([[0,3,5],[1,4,3],[2,5,4],[3,4,5]])[None,:,:]
                       + 6*np.arange(len(a))[:,None,None]).reshape(-1,3)
        return dict(lower_m=max(0.,lower-.0002), nearest_vertex_capped_m=best, closest_pair=witness,
                    intersections=intersections)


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
            offsets = [float(gaps.min()),float(gaps.max())]
    return dict(crosswind_visible=visible[0],impact_visible=visible[1],visible_total=sum(visible),
                live_depth_ranges_m=limits,impact_offset_m=offsets,counts_before_occlusion=sample)


def cloth_mesh(obj, graph):
    mesh = obj.evaluated_get(graph).data
    co = xyz(mesh)
    assert np.isfinite(co).all() and len(co)>len(obj.data.vertices)
    return co


def tip_ids(obj,graph):
    mesh = obj.evaluated_get(graph).data
    s = np.empty(len(mesh.vertices),np.float32)
    mesh.attributes['Hem distance'].data.foreach_get('value',s)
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
    body = Body(stage,graph)
    _,main,secondary = stage.scarf
    tip = [tip_ids(o,graph) for o in (main,secondary)]
    faces = [triangles(o.evaluated_get(graph).data) for o in stage.scarf]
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
        frame = dict(sample_index=i,src_frame=key['src_frame'],offset=key['offset'],ndc=bounds,
                     main_tip_world=transform(stage.root.matrix_world,endpoints[0]).tolist(),
                     tip_ndc=ndc(np.asarray(endpoints)).tolist())
        frame['clearance'] = [body.clearance(stage.root,v,f) for v,f in zip(meshes,faces)]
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
        def mark(pt): return list(world_to_camera_view(S,cam,pt))
        rows.append(dict(sample_index=i,src_frame=key['src_frame'],camera_location=list(mat.translation),
                         rotation_wxyz=list(cam.rotation_quaternion),lens_mm=cam.data.lens,
                         focus_m=cam.data.dof.focus_distance,fstop=cam.data.dof.aperture_fstop,
                         head_ndc=mark(crown @ V((0,-.03,.168))),head_center_ndc=mark(crown.translation),
                         tower_ndc=mark(V((0,0,308))),**ray))
        snow = measure_snow(stage,graph,cam,ndc,rays)
        particles.append(dict(sample_index=i,src_frame=key['src_frame'],**snow))
        del rays
        if i%10==0 or i==N-1 or min(c['lower_m'] for c in frame['clearance'])<.005:
            log('Frame',i+1,'BVH',[(round(c['lower_m'],5),(c['closest_pair'] or {}).get('object')) for c in frame['clearance']],
                'scarf NDC',np.round(bounds,3),'snow',snow['visible_total'],'nearest',round(ray['nearest']['distance_m'],4),
                'elapsed',round(time.monotonic()-clock,1))
    return rows,cloth,particles,body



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
    clearance = dict(sample_count=len(cloth),min_clearance_m=min(d['lower_m'] for d in distances), threshold_m=.005,
                     nearest_vertex_m=min(d['nearest_vertex_capped_m'] for d in distances),
                     collision_count=sum(d['intersections'] for d in distances),
                     bvh=[dict(frame=g.root.name,objects=g.names,triangles=g.count) for g in body.groups],
                     method='Evaluated rigid body BVHs vs solidified scarf triangles, triangle overlap and adaptive lower bound with 0.2 mm pad')
    clearance['passed'] = clearance['min_clearance_m']>=.005 and clearance['collision_count']==0
    scarf = dict(objects=[o.name for o in stage.scarf],anchor=stage.root.name,wind_local=list(stage.wind),
                 main_tail_length_m=TAILS[0][0],main_tail_width_m=TAILS[0][1],secondary_tail_length_m=TAILS[1][0],
                 secondary_tail_width_m=TAILS[1][1],thickness_m=[o.modifiers[-1].thickness for o in stage.scarf],
                 subdivision=2,wave_frequencies_hz=[5.2,11.8,19.5],gust_pulses_s=list(PULSES),
                 endpoint_displacement_m=amplitude,endpoint_peak_speed_mps=peak,
                 min_open_close_delta_m=min(motion),clearance=clearance,ndc_bounds=bounds,
                 ndc_passed=within(bounds['x']+bounds['y'],(.10,.72),(.30,.85)),projected_samples=cloth)
    depths = np.array([r['live_depth_ranges_m'] for r in particles])
    speeds = np.array([r['crosswind_speed_mps'] for r in particles])
    live_range = [float(depths[:,:,0].min()),float(depths[:,:,1].max())]
    speed_range = [float(speeds.min()),float(speeds.max())]
    offset_range = [min(r['impact_offset_m'][0] for r in particles),max(r['impact_offset_m'][1] for r in particles)]
    snow = dict(layers=[dict(name=o.name,crystals=n,anchor=o.parent.name) for o,n in zip(stage.snow,stage.counts)],
                retained_layers=list(SPEC.snow),wind_world=list(WIND),wind_local=list(stage.flakes),
                impact_surfaces=stage.emitters,impact_offset_m=[.02,.32],depth_m=[.85,3.2],live_depth_m=live_range,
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
    ray['passed'] = ray['total_rays']==4800 and ray['collision_count']==0 and ray['minimum_clearance_m']>.35
    head,center,tower = [extrema(rows,k) for k in ('head_ndc','head_center_ndc','tower_ndc')]
    composition = dict(head_ndc_range=head,head_center_ndc_range=center,tower_ndc_range=tower,
                       head_passed=all(within(a,(.06,.30),(.58,.88)) for a in (head,center)),
                       tower_passed=within(tower,(.46,.78),(.38,.68)))
    angles = np.array([k['angles_deg'] for k in stage.bake['samples']])
    peaks = np.abs(angles).max(axis=0).tolist()
    handheld = dict(peak_angles_deg=dict(zip(('roll_deg','pitch_deg','yaw_deg'),peaks)),
                    gust_pulses_s=list(PULSES),footfalls_s=list(FALLS),breath_hz=[.28,.39,.62,1.75],
                    microtremor_hz=[4.2,6.1,8.8],keyframe_support=stage.bake,camera_clearance=ray)
    optics = [[rows[0][k],rows[-1][k]] for k in ('lens_mm','fstop','focus_m')]
    camera = dict(name=stage.cam.name,samples=rows,handheld=handheld,composition=composition,
                  output=dict(frames=N,source_range=[FIRST,LAST],fps=FPS,shutter=SHUTTER,sensor_width_mm=51.5,
                              shift=[0.,0.],lens_mm=optics[0],fstop=optics[1],focus_m=optics[2]))
    log('Scarf',bounds,amplitude,peak,'clearance',clearance['min_clearance_m'],clearance['nearest_vertex_m'])
    log('Contacts',snow['min_visible_particles'],live_range,speed_range,offset_range,'camera',ray,composition,peaks,optics)
    checks = dict(scarf_clearance=clearance['passed'],scarf_amplitude=amplitude>=.25,scarf_speed=peak>=2.5,
                  scarf_ndc=scarf['ndc_passed'],shutter_deformation=min(motion)>0,
                  snow_contact=snow['passed'],snow_depth=live_range[0]<1. and live_range[1]>3.05,
                  spray_offset=.02<=offset_range[0]<offset_range[1]<=.32,
                  snow_flight=23.9<speed_range[0]<25 and 45<speed_range[1]<46.1 and all(r['spray_motion_m']>0 for r in particles),
                  composition=composition['head_passed'] and composition['tower_passed'],ray_clearance=ray['passed'],
                  pulses=all(lo<=peak<=hi for peak,lo,hi in zip(peaks,(.75,.45,.5),(1.35,.85,.90))),
                  optics=bool(np.allclose(optics,[[38,43],[2.2,3.2],[1.983573,1280]],atol=.001)),
                  bake=len(stage.bake['samples'])==225 and stage.bake['quaternion_hemisphere_continuous'],
                  atmosphere=all(storm_routes().values()) and len(D.volumes)==17,
                  cpu=S.cycles.device=='CPU' and S.render.threads==2 and all(os.environ[k]==v for k,v in CPU_ENV.items()))
    result = dict(schema='s01-v2-geometry-audit-v2',shot='S01',mode='check',gpu_used=False,rendered_frames=0,
                  source=str(MASTER),source_read_only=True,blender=bpy.app.version_string,threads=S.render.threads,
                  device=S.cycles.device,priority='BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW',
                  isolation={k:os.environ[k] for k in [*REDIRECT,*CPU_ENV]},resolution=[1280,720],frame_count=N,
                  duration_s=N/FPS,fps=FPS,shutter=SHUTTER,source_frames=[FIRST,LAST],key_frames=list(KEYS),
                  stormlight_routes=storm_routes(),volume_count=len(D.volumes),scarf=scarf,body_pelting=snow,
                  camera=camera,ray_clearance=ray,checks=checks)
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
    oxide = surface('Clay / oxide',(1.,.108,.008),plain=True)
    crystal = surface('Clay / ice',(.98,.99,1.),snow=True,plain=True)
    # Leave R21's transparent size/falloff shaders intact. The two local layers use bright
    # emissive ice. The scene-wide override would otherwise erase both stripes and flakes.
    for obj in D.objects:
        if obj.type not in ('MESH','CURVE','FONT','SURFACE') or obj in stage.rigs: continue
        if (obj.get('r22_atmosphere') and obj not in stage.snow) or obj.name.startswith('R21 / OTS Ridge Spindrift'):
            obj.hide_render = obj.hide_viewport = True
            continue
        if obj in stage.scarf:
            obj.data.materials[0],obj.data.materials[1] = charcoal,oxide
        elif obj in stage.snow: obj.data.materials[0] = crystal
        else:
            if not obj.material_slots: obj.data.materials.append(porcelain)
            for slot in obj.material_slots:
                slot.link = 'OBJECT'
                slot.material = porcelain
    pipeline.visibility(S,'S01',pipeline.L4)
    assert all(o.active_material==charcoal for o in stage.scarf)
    assert all(o.active_material==crystal for o in stage.snow)


def render_pass(mode, stage):
    # Only reachable for an explicit, independently launched image job. Never choose a fallback GPU.
    import render_trailer_r22 as r22
    assert mode in MODES[1:] and sys.argv[-2:]==['--cycles-device','OPTIX']
    ref = read(AUDIT)
    assert ref['passed'] and ref['script']==fingerprint(SCRIPT) and ref['coordinates']==fingerprint(COORDS)
    assert ref['protected']['after'][str(MASTER)]==fingerprint(MASTER)
    assert ref['frame_count']==N and ref['key_frames']==list(KEYS)
    if mode=='clay':
        clay_materials(stage)
    else:
        grids = {v.name:[g.name for g in v.grids] if v.grids.load() else [] for v in D.volumes}
        assert len(grids)==17 and all('density' in names for names in grids.values())
        assert len(D.lights)==212 and not O['Stormlight · 10°'].hide_render
        assert all(layer.material_override is None for layer in S.view_layers)
    spp = 8 if mode=='clay' else 12
    device = r22.configure(S,SimpleNamespace(backend='OPTIX',width=1280,height=720,batch_size=2,
                                             samples=spp,adaptive_threshold=.04,tile=512))
    r,cy = S.render,S.cycles
    r.use_motion_blur,r.motion_blur_shutter,r.use_persistent_data = True,SHUTTER,True
    r.image_settings.compression = 15
    cy.denoising_use_gpu = False
    if mode=='clay':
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
    schedule = KEYS if mode=='keys' else range(1,N+1)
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
    if mode=='keys':
        folder = OUT/'key_check'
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
    target = OUT/f'S01_v2_{name}_720p_30fps.mp4'
    assert target.resolve()==target
    clip = TMP/target.name
    vf = 'scale=out_color_matrix=bt709:out_range=tv,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv'
    cmd = [ffmpeg,'-nostdin','-loglevel','error','-framerate','30','-start_number','1','-i',TMP/'frames720/f%04d.png',
           '-frames:v',str(N),'-an','-vf',vf,
           '-c:v','libx264','-threads','2','-crf','18','-pix_fmt','yuv420p',
           '-x264-params','colorprim=bt709:transfer=bt709:colormatrix=bt709',
           '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',clip]
    subprocess.run(cmd,check=True,**host_options())
    meta = json.loads(subprocess.check_output([ffprobe,'-v','error','-show_streams','-count_frames','-of','json',clip],
                                              **host_options()))['streams']
    assert len(meta)==1
    video = meta[0]
    assert (video['width'],video['height'],video['codec_name'],video['pix_fmt'])==(1280,720,'h264','yuv420p')
    assert video['avg_frame_rate']=='30/1' and int(video['nb_read_frames'])==N and abs(float(video['duration'])-2.5)<.0001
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

