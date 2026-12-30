"""Manual, background-only geometry checks. No image generation or file save."""
import sys
sys.dont_write_bytecode = True
import os, ctypes as ct, subprocess as sp, json, time, hashlib
from pathlib import Path
from ctypes import wintypes as w

ROOT = Path(__file__).resolve().parent
WD = ROOT.parent / 'Snowline-Receipt'
EXE = Path(__import__('os').environ.get('SNOWLINE_BLENDER', 'D:/Apps/Blender/blender.exe'))
RUN = ROOT/'runtime'
TEMP = WD/'Control/Temp'
FOLDERS = dict(HOME='home',USERPROFILE='home',APPDATA='app',LOCALAPPDATA='local',
               BLENDER_USER_RESOURCES='resources',BLENDER_USER_CONFIG='config',
               BLENDER_USER_SCRIPTS='scripts',BLENDER_USER_CACHE='cache',
               BLENDER_USER_EXTENSIONS='extensions',BLENDER_USER_DATAFILES='datafiles',
               XDG_CONFIG_HOME='config',XDG_CACHE_HOME='cache',XDG_DATA_HOME='datafiles',
               PYTHONPYCACHEPREFIX='pycache',CUDA_CACHE_PATH='cuda',OPTIX_CACHE_PATH='optix',
               OIIO_CACHE_DIR='cache',TEMP='tmp',TMP='tmp',TMPDIR='tmp')
K = ct.WinDLL('kernel32',use_last_error=True)

def demand(ok,reason):
    if not ok:
        raise RuntimeError(reason)

def resources():
    class Stat(ct.Structure):
        _fields_=[('len',w.DWORD),('load',w.DWORD)]+[(k,ct.c_ulonglong) for k in 'all free page pf va vf ext'.split()]
    stat=Stat()
    stat.len=ct.sizeof(stat)
    demand(K.GlobalMemoryStatusEx(ct.byref(stat)), 'memory query')
    return round(stat.free/2**30,3)

def cpu_mask():
    p=ct.c_size_t()
    a=ct.c_size_t()
    demand(K.GetProcessAffinityMask(w.HANDLE(-1),ct.byref(p),ct.byref(a)), 'affinity query')
    return p.value

def limit():
    mask=cpu_mask()
    cpus=sum([1<<i for i in range(mask.bit_length()) if mask>>i & 1][:4])
    demand(K.SetProcessAffinityMask(w.HANDLE(-1),ct.c_size_t(cpus)), 'affinity limit')
    demand(K.SetPriorityClass(w.HANDLE(-1),sp.IDLE_PRIORITY_CLASS),'priority limit')
    demand(cpu_mask().bit_count()<=4, 'cpu check')

def no_concurrent():
    raw=sp.check_output(['tasklist.exe','/FI','IMAGENAME eq blender.exe','/FO','CSV','/NH'],
                        creationflags=sp.CREATE_NO_WINDOW,cwd=WD)
    demand(b'blender.exe' not in raw.lower(), 'Blender busy, no job started')
    demand(resources()>=12,'insufficient memory, no job started')

def manual(mode):
    demand(mode in ('inspect','verify'), 'manual mode required')
    demand(ROOT==Path(__file__).resolve().parent and Path.cwd().resolve()==WD,'scope')
    demand(all(Path(os.environ[k]).resolve()==TEMP for k in ['TMP','TMPDIR','TEMP']), 'parent temp')
    demand(sys.flags.utf8_mode and sys.dont_write_bytecode and EXE.is_file(),'python or binary')
    limit()
    no_concurrent()
    env=os.environ.copy()
    for k in list(env):
        if k.startswith(('BLENDER_','PYTHON')):env.pop(k)
    env.update(PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',
               OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',NUMEXPR_NUM_THREADS='2')
    for k,f in FOLDERS.items():
        p=RUN/f
        demand(p.resolve().is_relative_to(ROOT),'folder escaped')
        p.mkdir(parents=True,exist_ok=True)
        env[k]=str(p)
    demand(sp.check_output([EXE,'--version'],cwd=WD,env=env,creationflags=sp.CREATE_NO_WINDOW).splitlines()[0]==b'Blender 5.3.1','binary version')
    no_concurrent()
    stamp=time.strftime('%Y%m%d-%H%M%S')
    report=ROOT/(mode+'-'+stamp+'.json')
    demand(not report.exists(),'report exists')
    cmd=[EXE,'-b','--factory-startup','--disable-autoexec','--offline-mode','-noaudio','-t','4',
         '--python-exit-code','27','--python-expr','import sys;sys.dont_write_bytecode=True',
         '--python',ROOT/'check.py','--',mode,stamp]
    print('manual',mode,'free_GiB',resources(),flush=True)
    # Only allow phase counters through. Keep trace locations, never source lines, paths or media.
    with report.with_suffix('.log').open('x',encoding='utf8') as log:
        with sp.Popen(cmd,cwd=WD,env=env,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,
                      creationflags=sp.CREATE_NO_WINDOW|sp.IDLE_PRIORITY_CLASS) as b:
            for raw in b.stdout:
                msg=raw.decode('utf8','replace').strip()
                if msg.startswith('CHECK '):
                    print(msg,flush=True)
                elif 'File "' in msg and 'line ' in msg:
                    msg='line '+msg.split('line ')[-1][:32]
                elif msg.startswith(('RuntimeError:', 'KeyError:', 'ValueError:', 'IndexError:', 'AttributeError:',
                                      'TypeError:', 'ImportError:', 'NameError:', 'ReferenceError:')):
                    msg=msg[:120]
                elif 'warning' in msg.lower():
                    msg='warning'
                else:continue
                print(msg,file=log,flush=True)
            rc=b.wait()
    print('exit',rc,'free_GiB',resources())
    demand(rc==0 and report.is_file() and json.loads(report.read_text('utf8'))['complete'],'check incomplete')

def inside():
    import bpy
    sys.path.insert(0,str(ROOT))
    import combined
    mode,stamp=sys.argv[sys.argv.index('--')+1:]
    demand(len(stamp)==15 and stamp.replace('-','').isdigit() and mode in ('inspect','verify'),'stage')
    report=ROOT/(mode+'-'+stamp+'.json')
    start=time.monotonic()
    result={'mode':mode,'complete':False,'free_GiB':resources()}
    try:
        if mode=='inspect':
            combined.inspect_host(result)
        else:
            select=combined.attach_once(result=result)
            combined.verify_scene(select,result)
        result['complete']=True
    finally:
        result.update(seconds=round(time.monotonic()-start,3),end_free_GiB=resources())
        with report.open('x',encoding='utf8') as f:
            json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)

if __name__=='__main__':
    if 'bpy' in sys.modules:inside()
    elif len(sys.argv)==2:manual(sys.argv[1])
    else:raise SystemExit('explicit inspect or verify required')
