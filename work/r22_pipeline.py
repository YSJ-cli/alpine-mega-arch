"""R22 edit, protected inputs and isolated Windows Blender host."""
import contextlib
import ctypes
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import NamedTuple

sys.dont_write_bytecode = True
ROOT = Path('D:/alpine-mega-arch')
BASE = ROOT/'outputs/Alpine_Transit_30s'
OUT = BASE/'trailer_r22'
TMP = ROOT/'.tmp_r22'
WORK = ROOT/'work'
SOURCE = BASE/'MX_assets_r21_3_s05_pullback.blend'
DONOR = BASE/'MX_assets_r21_s01_4k30.blend'
R19 = BASE/'MX_assets_r19_final.blend'
R22 = BASE/'MX_assets_r22_master_30fps.blend'
MASTER = BASE/'MX_assets_r22_1_master_30fps.blend'
S01_AUDIT = BASE/'s01_4k30/s01_camera_design_audit.json'
R22_AUDIT = OUT/'r22_master_audit.json'
AUDIT = OUT/'r22_1_s04_audit.json'
GUARD = OUT/'r22_1_protected.json'
EXE = Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
MUTEX = 'AlpineTransit_R22_render_and_build'
RIDGE = 'R21 / OTS Foreground Ridge'
RIDGE_MESH = 'R21 / OTS Sastrugi Ridge'
L1,L2,L3,L4 = LAYERS = ('L1_clay','L2_pbr_lights','L3_r19_sunset','L4_r20_blizzard')
WIPE = {L1:(0,44), L2:(30,82), L3:(68,119), L4:(105,149)}
FPS = 30


class Shot(NamedTuple):
    camera: str
    first: int
    last: int
    count: int
    shutter0: float
    shutter1: float
    rig: str
    ridge: bool

    @property
    def snow(self):
        if self.rig == 'S04':
            return ('R22 / Pelting S04 / Near','R22 / Pelting S04 / MidNear')
        prefix = 'R21' if self.rig.startswith('S') else 'R20'
        return tuple(f'{prefix} / Pelting {self.rig} / {part}' for part in ('Near','MidNear'))

    def source(self, i):
        if not 0 <= i < self.count:
            raise ValueError(i)
        return self.first + (self.last-self.first)*i/(self.count-1)

    def shutter(self, i):
        return self.shutter0 + (self.shutter1-self.shutter0)*(self.source(i)-self.first)/(self.last-self.first)


SHOTS = {
    'S01':Shot('S01 / OTS Explorer',642,702,75,.21,.21,'S01',True),
    'S02':Shot('M02  /  High wire',160,208,60,.24,.24,'M02',False),
    'S03':Shot('S03 / N02B Underarch',262,310,60,.32,.32,'S03',False),
    'S04':Shot('S04 / Deck Chase 30fps',256,300,68,.29,.30,'S04',False),
    'S05':Shot('S05 / N04 Atlas Nacelle',414,592,150,.26,.22,'S05',False),
    'S06':Shot('M06  /  The crossing',601,720,150,.21,.21,'M06',True),
}
PRODUCTION = tuple(SHOTS)[1:]


def layers(shot):
    return WIPE if shot=='S06' else {L4:(0,SHOTS[shot].count-1)}


def jobs(shot, start=0, end=None):
    for layer,(a,b) in layers(shot).items():
        for i in range(max(start,a),min(b,end if end is not None else b)+1):
            yield (shot,layer,i)


def edit():
    table = {}
    offset = rendered = 0
    for key,spec in SHOTS.items():
        seq = list(jobs(key))
        assert {i for _,_,i in seq} == set(range(spec.count))
        assert (spec.source(0),spec.source(spec.count-1)) == (spec.first,spec.last)
        table[key] = dict(**spec._asdict(),snow=spec.snow,output_start=offset,
                          output_end=offset+spec.count-1,render_count=len(seq),layers=layers(key))
        offset += spec.count
        rendered += len(seq)
    assert offset==563 and rendered==608 and len(list(jobs('S06')))==195
    assert [b-c+1 for (_,b),(c,_) in zip(WIPE.values(),list(WIPE.values())[1:])] == [15]*3
    return dict(shots=table,output_frames=offset,render_frames=rendered,fps=FPS,
                seconds=offset/FPS,source_fps=24,external_s01_frames=75,scheduled_frames=rendered-75)


def source_for(layer):
    assert layer in LAYERS
    return R19 if layer==L3 else MASTER


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def safe(path):
    if (not path.is_absolute() or path.resolve()!=path or
            not (path.is_relative_to(TMP) or path.is_relative_to(OUT) or path==MASTER)):
        raise ValueError(f'Unsafe R22 destination {path}')
    return path


def atomic(path,data):
    safe(path)
    tmp = safe(TMP/(path.name+'.partial'))
    tmp.write_bytes(data)
    os.replace(tmp,path)


def write(path,data):
    atomic(path,(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8'))


def fingerprint(path):
    stat = path.stat()
    with path.open('rb') as stream:
        sha = hashlib.file_digest(stream,'sha256').hexdigest()
    assert path.stat().st_mtime_ns == stat.st_mtime_ns
    return dict(bytes=stat.st_size,mtime_ns=stat.st_mtime_ns,sha256=sha)


def protect(stage):
    tags = ('16 17_p0fix 18_atmo_turb 18_2_clouds 18_3_clouds_scale 19_step3_mats_cables '
            '19_step4_lights 19_final 20_blizzard 21_storyboard 21_2_atlas_b 21_3_s05_pullback 21_s01_4k30')
    paths = [BASE/f'MX_assets_r{tag}.blend' for tag in tags.split()]
    paths += [BASE/'MX_atlas_clay_compare.blend',WORK/'render_angles_r17.py',WORK/'render_angles_r19.py']
    paths.append(R22)
    current = {str(path):fingerprint(path) for path in paths}
    assert len(current)==17
    expected = read(OUT/'r22_protected.json')['before']
    expected[str(R22)] = read(R22_AUDIT)['master_fingerprint']
    state = read(GUARD) if GUARD.exists() else dict(count=len(expected),before=expected,before_utc=utc())
    assert state['before']==expected and state['count']==len(expected)==17
    changed = sorted(k for k in set(current)|set(state['before']) if current.get(k)!=state['before'].get(k))
    state.update(stage=stage,after=current,checked_utc=utc(),changed=changed,unchanged=not changed)
    write(GUARD,state)
    if changed:
        raise RuntimeError(f'Protected files changed: {changed}')
    print(stage,'17/17 unchanged',flush=True,file=sys.stderr)


def memory_gib():
    class Memory(ctypes.Structure):
        _fields_ = [('length',ctypes.c_uint32),('load',ctypes.c_uint32)] + [
            (name,ctypes.c_uint64) for name in ('total','free','page','avail','virtual','vfree','extended')]
    mem = Memory()
    mem.length = ctypes.sizeof(mem)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
        raise ctypes.WinError()
    return mem.free/2**30


@contextlib.contextmanager
def isolated(stage, gpu=False, guard=True):
    if not __debug__ or 'bpy' in sys.modules:
        raise RuntimeError('Run with standard Python -B, without -O')
    kernel = ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel.CreateMutexW(None,False,MUTEX)
    if not handle or ctypes.get_last_error()==183:
        if handle:
            kernel.CloseHandle(ctypes.c_void_p(handle))
        raise RuntimeError('Another R22 scheduler/build holds '+MUTEX)
    env = os.environ.copy()
    try:
        assert ROOT==Path(__file__).resolve().parents[1] and TMP==ROOT/'.tmp_r22'
        safe(TMP).mkdir(exist_ok=True)
        safe(OUT).mkdir(exist_ok=True)
        for key in ('TEMP TMP TMPDIR HOME USERPROFILE APPDATA LOCALAPPDATA XDG_CACHE_HOME XDG_CONFIG_HOME '
                    'XDG_DATA_HOME XDG_STATE_HOME BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES '
                    'BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE CUDA_CACHE_PATH OPTIX_CACHE_PATH '
                    'OIIO_CACHE_PATH PYTHONPYCACHEPREFIX NUMBA_CACHE_DIR __GL_SHADER_DISK_CACHE_PATH').split():
            folder = TMP if key in ('TEMP','TMP','TMPDIR') else TMP/key.lower()
            safe(folder).mkdir(exist_ok=True)
            os.environ[key] = str(folder)
        os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',HOMEDRIVE=TMP.drive,
                          HOMEPATH=str(TMP)[2:],__GL_SHADER_DISK_CACHE='0',OPENBLAS_NUM_THREADS='1',
                          OMP_NUM_THREADS='2',MKL_NUM_THREADS='1',R22_HOST=str(os.getpid()))
        if not gpu:
            os.environ.update(CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1',ROCR_VISIBLE_DEVICES='-1',
                              ONEAPI_DEVICE_SELECTOR='*:cpu',CUDA_CACHE_DISABLE='1')
        if guard:
            protect('before_'+stage)
        try:
            yield
        finally:
            if guard:
                protect('after_'+stage)
    finally:
        try:
            if TMP.exists() and TMP==ROOT/'.tmp_r22' and safe(TMP) and not TMP.is_symlink():
                shutil.rmtree(TMP)
            assert not TMP.exists()
        finally:
            os.environ.update(env)
            for key in os.environ.keys()-env.keys():
                del os.environ[key]
            kernel.CloseHandle(ctypes.c_void_p(handle))


def launch(blend, script, *args, gpu=False):
    assert blend in (SOURCE,DONOR,R19,R22,MASTER) and blend.resolve()==blend
    assert os.environ['R22_HOST']==str(os.getpid())
    assert gpu == (Path(script).name=='render_trailer_r22.py')
    free = memory_gib()
    if free < 12:
        raise RuntimeError(f'Suspended before Blender startup: {free:.2f} GiB available, require 12 GiB')
    cmd = [str(EXE),'-b','--factory-startup','--offline-mode','--disable-autoexec',
           '--disable-crash-handler','--disable-abort-handler','--python-exit-code','9']
    if not gpu:
        assert os.environ['CUDA_VISIBLE_DEVICES']=='-1'
        cmd += ['--threads','2']
    cmd += [str(blend),'-P',str(Path(script).resolve()),'--',*args]
    flags = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS
    with subprocess.Popen(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=flags) as proc:
        print('R22 start',proc.pid,blend.name,args,round(free,2),'GiB available',flush=True)
        for line in proc.stdout:
            print(line.decode('utf-8','replace').rstrip(),flush=True)
        status = proc.wait()
        print('R22 exited',proc.pid,status,flush=True)
        if status:
            raise subprocess.CalledProcessError(status,cmd)
        return dict(pid=proc.pid,exit_code=status,source=blend.name,available_gib=free)


def check_blender(path):
    import bpy
    assert __debug__ and bpy.app.background and bpy.app.version==(5,3,1)
    assert Path(bpy.data.filepath).resolve()==path and os.environ.get('R22_HOST')
    assert all(Path(os.environ[k]).resolve()==TMP for k in ('TEMP','TMP','TMPDIR'))
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    fp = bpy.context.preferences.filepaths
    assert not fp.use_scripts_auto_execute
    fp.use_auto_save_temporary_files = False
    fp.save_version = 0
    fp.temporary_directory = str(TMP)
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    return bpy.context.scene


def pelting(scene):
    return [o for o in scene.objects if o.name.startswith(('R20 / Pelting ','R21 / Pelting ','R22 / Pelting '))]


def check_rigs(rigs,layer):
    # L3 is the separate, snow-free R19 file. Every other worker opens R22.1.
    expected = {f'R20 / Pelting M{i:02d} / {band}' for i in range(1,7) for band in ('Near','MidNear')}
    expected.update(n for shot in SHOTS.values() for n in shot.snow)
    assert len(expected)==20
    names = {o.name for o in rigs}
    assert names==(set() if layer==L3 else expected), (layer,sorted(names ^ expected))


def match_r19_terrain(scene):
    """Bring only the embedded snow surface into the disposable R19 layer."""
    import bpy
    data = bpy.data
    assert Path(data.filepath)==R19 and not pelting(scene) and len(data.volumes)==17
    if RIDGE_MESH not in scene.objects:
        with data.libraries.load(str(MASTER),link=False) as (src,dst):
            assert RIDGE_MESH in src.objects
            dst.objects = [RIDGE_MESH]
        mesh = dst.objects[0]
        assert mesh.type=='MESH' and not mesh.parent and not mesh.hide_render
        collection = data.collections.new(RIDGE)
        scene.collection.children.link(collection)
        collection.objects.link(mesh)
        bpy.context.view_layer.update()
    assert not pelting(scene) and len(data.volumes)==17 and len(data.lights)==212


def visibility(scene,shot,layer):
    import bpy
    spec = SHOTS[shot]
    assert layer in layers(shot)
    scene.timeline_markers.clear()
    scene.camera = bpy.data.objects[spec.camera]
    rigs = pelting(scene)
    check_rigs(rigs,layer)
    for obj in rigs:
        for prop in ('hide_render','hide_viewport'):
            obj.driver_remove(prop)
            setattr(obj,prop,layer!=L4 or obj.name not in spec.snow)
    if layer==L3:
        match_r19_terrain(scene)
    ridge = bpy.data.collections[RIDGE]
    ridge.hide_render = ridge.hide_viewport = not spec.ridge
    return rigs


def check_visibility(scene,shot,layer,rigs):
    import bpy
    spec = SHOTS[shot]
    assert scene.camera.name==spec.camera and not scene.timeline_markers
    check_rigs(rigs,layer)
    for prop in ('hide_render','hide_viewport'):
        active = [o for o in rigs if not getattr(o,prop)]
        assert {o.name for o in active} == (set(spec.snow) if layer==L4 else set())
        assert all(o.parent==scene.camera for o in active)
        if shot!='S04' or layer!=L4:
            assert all(getattr(o,prop) for o in rigs if o.name in SHOTS['S04'].snow)
        assert getattr(bpy.data.collections[RIDGE],prop)==(not spec.ridge)


def set_time(scene,shot,i):
    src = SHOTS[shot].source(i)
    scene.frame_set(int(src),subframe=src-int(src))
    assert abs(scene.frame_current_final-src)<1e-4
    scene.render.motion_blur_shutter = SHOTS[shot].shutter(i)
    return src
