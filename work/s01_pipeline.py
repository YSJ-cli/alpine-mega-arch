"""Shared S01 paths, isolated Blender startup, scene validation and fingerprints."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path('D:/alpine-mega-arch')
BASE = ROOT / 'outputs/Alpine_Transit_30s'
SOURCE = BASE / 'MX_assets_r21_storyboard.blend'
BLEND = BASE / 'MX_assets_r21_s01_4k30.blend'
OUT = BASE / 's01_4k30'
AUDIT = OUT / 's01_camera_design_audit.json'
GUARD = OUT / 's01_protected.json'
TMP = ROOT / '.tmp_s01'
EXE = Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
TOTAL = 75
CAM = 'S01 / OTS Explorer'
SNOW = ('R21 / Pelting S01 / Near', 'R21 / Pelting S01 / MidNear')
RIDGE = 'R21 / OTS Foreground Ridge'


def source_frame(i):
    assert 0 <= i < TOTAL
    return 642.0 + 60.0 * i / (TOTAL - 1)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path, obj):
    assert path.resolve() == path and path.is_relative_to(ROOT)
    TMP.mkdir(exist_ok=True)
    temp = TMP / (path.name + '.tmp')
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    temp.replace(path)


def environment():
    # Windows releases the process handle even when a scheduler is interrupted.
    import ctypes
    global _mutex
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    _mutex = kernel.CreateMutexW(None, False, 'AlpineTransit_S01_render_and_build')
    if not _mutex or ctypes.get_last_error()==183:
        raise RuntimeError('An S01 scheduler or build is already using .tmp_s01')
    sys.dont_write_bytecode = True
    assert TMP.resolve() == TMP and OUT.resolve() == OUT and not TMP.is_symlink()
    TMP.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    keys = ('TEMP TMP TMPDIR HOME USERPROFILE APPDATA LOCALAPPDATA XDG_CACHE_HOME '
            'XDG_CONFIG_HOME XDG_DATA_HOME XDG_STATE_HOME BLENDER_USER_RESOURCES '
            'BLENDER_USER_CONFIG BLENDER_USER_DATAFILES BLENDER_USER_SCRIPTS '
            'BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE CUDA_CACHE_PATH OPTIX_CACHE_PATH '
            'OIIO_CACHE_PATH PYTHONPYCACHEPREFIX NUMBA_CACHE_DIR __GL_SHADER_DISK_CACHE_PATH')
    for key in keys.split():
        folder = TMP if key in ('TEMP','TMP','TMPDIR') else TMP / key.lower()
        assert folder.resolve() == folder
        folder.mkdir(exist_ok=True)
        os.environ[key] = str(folder)
    os.environ.update(PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1', HOMEDRIVE=TMP.drive,
                      HOMEPATH=str(TMP)[2:], __GL_SHADER_DISK_CACHE='0')


def cleanup():
    assert TMP == ROOT / '.tmp_s01' and TMP.resolve() == TMP and not TMP.is_symlink()
    if TMP.exists():
        shutil.rmtree(TMP)
    assert not TMP.exists()


def launch(blend, script, *args):
    assert blend in (SOURCE, BLEND)
    cmd = [str(EXE), '-b', '--factory-startup', '--offline-mode', '--disable-autoexec',
           '--python-exit-code', '9', str(blend), '-P', str(Path(script).resolve()), '--', *args]
    with subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        for line in proc.stdout:
            print(line.decode('utf-8', 'replace').rstrip(), flush=True)
        status = proc.wait()
        if status:
            raise subprocess.CalledProcessError(status, cmd)


def check_blender(path):
    import bpy
    assert bpy.app.background and bpy.app.version == (5,3,1)
    assert Path(bpy.data.filepath).resolve() == path
    assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
    assert all(Path(os.environ[k]).resolve() == TMP for k in ('TEMP','TMP','TMPDIR'))
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    fp = bpy.context.preferences.filepaths
    fp.use_auto_save_temporary_files = False
    fp.save_version = 0
    fp.temporary_directory = str(TMP)
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    return bpy.context.scene


def isolate(scene):
    import bpy
    cam = bpy.data.objects[CAM]
    scene.timeline_markers.clear()
    scene.camera = cam
    rigs = [o for o in scene.objects if o.name.startswith(('R20 / Pelting', 'R21 / Pelting'))]
    assert len(rigs) == 18
    for obj in rigs:
        for prop in ('hide_viewport', 'hide_render'):
            obj.driver_remove(prop)
            setattr(obj, prop, obj.name not in SNOW)
    ridge = bpy.data.collections[RIDGE]
    ridge.hide_viewport = ridge.hide_render = False
    bpy.context.view_layer.update()
    verify_rigs(scene, rigs)
    return cam, rigs


def verify_rigs(scene, rigs):
    import bpy
    assert scene.camera == bpy.data.objects[CAM] and not scene.timeline_markers
    for prop in ('hide_viewport', 'hide_render'):
        assert {o.name for o in rigs if not getattr(o, prop)} == set(SNOW)
        assert not getattr(bpy.data.collections[RIDGE], prop)
    assert all(bpy.data.objects[name].parent == scene.camera for name in SNOW)


def grids():
    import bpy
    for name in ('Foehn', 'Front'):
        nodes = bpy.data.materials['R8 / Stormlight / ' + name].node_tree.nodes
        assert not nodes['Material Output'].inputs['Volume'].is_linked
    data = {v.name:[g.name for g in v.grids] if v.grids.load() else [] for v in bpy.data.volumes}
    assert len(data) == 17 and all('density' in x for x in data.values())
    return dict(vdb=len(data), grids=data, muted=['Foehn', 'Front'])


def fingerprint(path):
    st = path.stat()
    with path.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    return dict(sha256=digest, bytes=st.st_size, mtime_ns=st.st_mtime_ns,
                mtime_utc=datetime.datetime.fromtimestamp(st.st_mtime_ns / 1e9, datetime.timezone.utc).isoformat())


def protect(stage):
    tags = ('16 17_p0fix 18_atmo_turb 18_2_clouds 18_3_clouds_scale 19_step3_mats_cables '
            '19_step4_lights 19_final 20_blizzard 21_storyboard 21_2_atlas_b').split()
    paths = [BASE / f'MX_assets_r{tag}.blend' for tag in tags]
    paths += [ROOT / 'work' / f'render_angles_r{n}.py' for n in (17,19)]
    extra = BASE / 'MX_atlas_clay_compare.blend'
    snap = {str(p):fingerprint(p) for p in paths}
    assert len(snap) == 13
    current = fingerprint(extra)
    state = read(GUARD) if GUARD.exists() else {}
    before = state.get('before', snap)
    original_extra = state.get('additional', {}).get('before', current)
    if len(before) == 12:
        assert all(snap[k] == v for k,v in before.items())
        before = snap
    unchanged = snap == before and original_extra == current
    write(GUARD, dict(stage=stage, count=13, before=before, files=snap, after=snap, utc=utc(),
                      unchanged=unchanged, total_checked=14,
                      additional=dict(path=str(extra), before=original_extra, after=current,
                                      unchanged=original_extra == current)))
    assert unchanged, 'Protected source changed'
    print(stage, '13/13 protected sources + clay comparison unchanged', flush=True)
