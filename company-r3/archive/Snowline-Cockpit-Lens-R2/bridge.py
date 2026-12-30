"""Import only the 09B geometry review code in a private namespace."""
import csv, hashlib, importlib.util, json, os, sys
from pathlib import Path
sys.dont_write_bytecode=True
import bpy
ROOT=Path(__file__).resolve().parent
REC=ROOT.parent/'Snowline-Receipt'
SOURCE=ROOT.parent/'Snowline-Cockpit-Review-01'
def check(ok,detail):
    if not ok:raise ValueError(detail)
def load(name,file):
    spec=importlib.util.spec_from_file_location(name,file)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
host=load('_r2_host',SOURCE/'inspect_host.py')
previous=sys.modules.get('inspect_host')
try:
    sys.modules['inspect_host']=host
    base=load('_r2_legacy',SOURCE/'cockpit_review.py')
finally:
    if previous is not None:sys.modules['inspect_host']=previous
    else:sys.modules.pop('inspect_host')
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for blk in iter(lambda:f.read(2**22),b''):h.update(blk)
    return h.hexdigest()
def validate():
    check(Path.cwd().resolve()==ROOT and ROOT.drive.upper()=='D:','working directory')
    check(all(Path(os.environ[k]).resolve()==REC/'Control/Temp' for k in ('TEMP','TMP','TMPDIR')),'temp')
    check(all(Path(os.environ[k]).resolve().is_relative_to(ROOT) for k in ('BLENDER_USER_CONFIG','BLENDER_USER_CACHE','BLENDER_USER_SCRIPTS','BLENDER_USER_RESOURCES','APPDATA','LOCALAPPDATA','USERPROFILE')),'private profile')
    src=host.ORIG
    with (REC/'Control'/src.relative_to(REC).parts[0].removeprefix('received-')/'工程接收.csv').open(encoding='utf-8-sig') as f:
        row,=[r for r in csv.DictReader(f) if r['文件名']==src.name]
    check(src.stat().st_size==int(row['字节']) and digest(src)==row['SHA256'].lower(),'09B digest')
    manifest=json.loads((host.R1/'manifest.json').read_text('utf-8-sig'))
    files=manifest['files']
    check(len(files)==30 and manifest['ready']=='numerical_component_only','manifest')
    for name,item in files.items():
        p=(host.R1/name).resolve()
        check(p.parent==host.R1 and p.stat().st_size==item['bytes'] and digest(p)==item['sha256'],'R1 digest')
    return dict(source_verified=True,verified_files=len(files),source_size=src.stat().st_size)
def open_source():
    check(bpy.app.background and bpy.app.version[:3]==(5,3,1) and '--disable-autoexec' in sys.argv,'Blender safety')
    pref=bpy.context.preferences
    pref.use_preferences_save=False
    pref.filepaths.use_auto_save_temporary_files=False
    pref.filepaths.file_preview_type='NONE'
    pref.filepaths.save_version=0
    pref.filepaths.temporary_directory=str(ROOT/'runtime/temp')
    if hasattr(pref.system,'use_gpu_subdivision'):pref.system.use_gpu_subdivision=False
    if hasattr(pref.filepaths,'use_load_ui'):pref.filepaths.use_load_ui=False
    for k in ('use_scripts_auto_execute','use_file_compression'):
        if hasattr(pref.filepaths,k):setattr(pref.filepaths,k,False)
    for k in ('show_splash','show_statusbar_version','show_tooltips'):
        if hasattr(pref.view,k):setattr(pref.view,k,False)
    bpy.ops.wm.open_mainfile(filepath=str(host.ORIG),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    s.render.threads_mode='FIXED'
    s.render.threads=4
    s.cycles.device='CPU'
    for name in ('use_preview','use_preview_range'):
        if hasattr(s.render,name):setattr(s.render,name,False)
    check(pref.filepaths.file_preview_type=='NONE' and not pref.use_preferences_save,'no thumbnails')
    return s
base.validate_files=validate
base.readonly_open=open_source