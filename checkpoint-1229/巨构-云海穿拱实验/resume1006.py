"""Render only the missing cloud still. Run from Windows Python, outside Blender."""
import ctypes as ct
from ctypes import wintypes as wt
import hashlib, os, time, subprocess as sp
from contextlib import contextmanager
from pathlib import Path
import random, sys
ROOT=Path(__file__).resolve().parent
SCENE=ROOT/'雪线巨拱_联合08_云海穿拱_07.blend'
BLENDER=Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
LOCK=Path('C:/Users/83871/Documents/ChatGPT/巨构/.git/jugou-render.lock')
os.chdir(ROOT)
k=ct.WinDLL('kernel32',use_last_error=True)
k.CreateFileW.argtypes=[wt.LPCWSTR,wt.DWORD,wt.DWORD,ct.c_void_p,wt.DWORD,wt.DWORD,wt.HANDLE]
k.CreateFileW.restype=wt.HANDLE
k.CloseHandle.argtypes=[wt.HANDLE]
@contextmanager
def exclusive(path):
    # Win32 OPEN_ALWAYS and share mode zero (FileShare.None). Never delete the shared lock.
    handle=k.CreateFileW(str(path),0xc0000000,0,None,4,0x80,None)
    if handle==wt.HANDLE(-1).value:
        code=ct.get_last_error()
        if code not in (32,33):raise ct.WinError(code)
        yield False
        return
    try:yield True
    finally:k.CloseHandle(handle)
def note(*parts):
    msg=time.strftime('%Y-%m-%d %H:%M:%S')+'   '+' '.join(map(str,parts))
    print(msg,flush=True)
    with open('resume1006.log','a',encoding='utf-8') as f:print(msg,file=f)
class Memory(ct.Structure):
    _fields_=[('length',wt.DWORD),('load',wt.DWORD)]+[(key,ct.c_uint64) for key in ('total','free','commit','available','vtotal','vfree','extended')]
def output(args):
    return sp.check_output(args,creationflags=sp.CREATE_NO_WINDOW,timeout=20).decode('utf-8','replace')
def check():
    tasks=output(['tasklist.exe','/FI','IMAGENAME eq blender.exe','/FO','CSV','/NH'])
    ids=[ln.split('","')[1] for ln in tasks.splitlines() if ln.lower().startswith('"blender.exe"')]
    m=Memory()
    m.length=ct.sizeof(m)
    if not k.GlobalMemoryStatusEx(ct.byref(m)):raise ct.WinError(ct.get_last_error())
    ram,commit=m.free//2**20,m.available//2**20
    free,busy=map(int,output(['nvidia-smi','--query-gpu=memory.free,utilization.gpu','--format=csv,noheader,nounits']).splitlines()[0].split(','))
    return (not ids and ram>=25500 and commit>=28000 and free>=5200 and busy<=35,
            f'Blender={ids}, RAM={ram} MiB, commit available={commit} MiB, GPU free={free} MiB busy={busy}%')
def render():
    log=Path('过程记录')/time.strftime('1006-%Y%m%d-%H%M%S.log')
    opts=[str(BLENDER),'--factory-startup','-b','--disable-autoexec','--offline-mode','-t','4',str(SCENE),'--python-exit-code','7','--log','render','--log-level','info','-P',str(ROOT/'plate.py'),'--','1280','6','OPTIX','实验']
    env=dict(os.environ,OMP_NUM_THREADS='4',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONUTF8='1')
    with log.open('xb') as handle:
        with sp.Popen(opts,stdout=handle,stderr=sp.STDOUT,env=env,creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS|sp.CREATE_NO_WINDOW) as proc:
            note('START',proc.pid,'BelowNormal threads=4',log)
            code=proc.wait()
    note('EXIT',code,log)
    if code or not Path('实验.png').exists():raise RuntimeError('Read render log '+str(log))
def main():
    assert BLENDER.exists() and SCENE.stat().st_size==1697787272
    assert hashlib.sha256(Path('原版.png').read_bytes()).hexdigest()=='708ac0765217ba0ed328ae9f146ace07ad18f58770b1fbc90bfcb5798a6e5f79'
    with exclusive(ROOT/'过程记录'/'queue1006.log') as only:
        if not only:note('Another 1006 queue is active.');return
        note('Queue',os.getpid())
        while not Path('实验.png').exists():
            with exclusive(LOCK) as owned:
                if owned:
                    try:ready,status=check()
                    except (sp.SubprocessError,ValueError) as err:ready,status=False,str(err)
                    if ready:
                        note('LOCKED',status)
                        if not Path('实验.png').exists():render()
                        break
                else: status='shared lock busy'
            note('WAIT',status)
            time.sleep(random.uniform(60,87))
        note('No shared lock held. Comparing stills.')
        sp.run([sys.executable,'compare.py'],check=True,creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS|sp.CREATE_NO_WINDOW,env=dict(os.environ,OPENBLAS_NUM_THREADS='1',PYTHONUTF8='1'))
        note('Paired stills ready')
if __name__=='__main__':main()
