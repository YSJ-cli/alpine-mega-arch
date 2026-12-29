"""Continue serially with the two additional exposures, then verify the new copy."""
import subprocess, sys, time
from pathlib import Path

here = Path(__file__).resolve().parent
blender = Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
source = here.parent/'山体08'/'雪线巨拱_联合08_雪山.blend'
copy = here/'雪线巨拱_联合08_塔后暮光_1至10倍.blend'
def run(name, filename, *flags):
    command = [str(blender),'-b','--factory-startup','--disable-autoexec','-t','10',str(filename),'--python-exit-code','23',*flags]
    print(time.ctime(), name, flush=True)
    with (here/(name+'.log')).open('wb') as out, (here/(name+'.err')).open('wb') as err:
        ret = subprocess.run(command,cwd=here,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
        ret.check_returncode()

if __name__=='__main__':
    if len(sys.argv)>1:
        import ctypes as ct
        kernel=ct.WinDLL('kernel32',use_last_error=True)
        kernel.OpenProcess.restype=ct.c_void_p
        handle=kernel.OpenProcess(0x00100000,0,int(sys.argv[1]))
        if handle:
            print('Waiting for initial batch',sys.argv[1],flush=True)
            rc=kernel.WaitForSingleObject(ct.c_void_p(handle),ct.c_ulong(0xffffffff))
            kernel.CloseHandle(ct.c_void_p(handle))
            assert rc==0
    do_save=[] if copy.exists() else ['-P','scene_copy.py']
    run('extended',source,'--log','render,cycles','--log-level','info',*do_save,'-P','render.py','--','CPU','1280','4','10,8,1,2,3,5','build')
    run('check10',copy,'-P','scene_copy.py','--','check')
    print('COMPLETE',flush=True)
