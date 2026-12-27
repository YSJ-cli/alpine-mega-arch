r"""Run one heavy Snowline job at a time. Usage: python -B ..\PV_Control_R4\slot.py python -B script.py"""
import ctypes as c, os, subprocess as sp, sys, time, datetime as dt, pathlib, msvcrt
root=pathlib.Path(__file__).resolve().parent
os.environ.update({k:"1" for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS')})
k=c.WinDLL('kernel32',use_last_error=True)
k.GetCurrentProcess.restype=c.c_void_p
h=c.c_void_p(k.GetCurrentProcess())
k.OpenProcess.restype=c.c_void_p
def earlier_waiter():
    # Keep short jobs from repeatedly overtaking a long-waiting scene.
    waiting={}
    for line in (root/'queue.log').read_text(encoding='utf8',errors='replace').splitlines():
        parts=line.split(' | ',3)
        if len(parts)!=4 or not parts[2].isdigit():continue
        pid=int(parts[2])
        waiting.pop(pid,None)
        if parts[-1].startswith('WAIT '):waiting[pid]=parts[0]
    for pid,stamp in waiting.items():
        if pid==os.getpid():break
        handle=k.OpenProcess(0x100000|0x1000,False,pid)
        if not handle:continue
        ptr=c.c_void_p(handle)
        try:
            times=(c.c_ulonglong*4)()
            if k.GetProcessTimes(ptr,*(c.byref(times,8*i) for i in range(4))):
                created=times[0]/1e7-11644473600
                if created>dt.datetime.fromisoformat(stamp).timestamp()+1:continue
            if k.WaitForSingleObject(ptr,0)==258:return True
        finally:k.CloseHandle(ptr)
    return False
def avail():
    m=(c.c_ulonglong*8)()
    m[0]=64
    if not k.GlobalMemoryStatusEx(c.byref(m)):raise c.WinError(c.get_last_error())
    return m[2]/(1024**3)
def run():
    if len(sys.argv)<2:raise SystemExit('slot.py <program> [args...]')
    args=sys.argv[1:]
    if args[0].lower() in ('python','python.exe'): args[0]=sys.executable
    pm,sm=c.c_size_t(),c.c_size_t()
    if not k.GetProcessAffinityMask(h,c.byref(pm),c.byref(sm)):raise c.WinError(c.get_last_error())
    mask=pm.value
    cores=[n for n in range(64) if mask & (1<<n)]
    use=sum(1<<n for n in cores[-2:])
    if not k.SetProcessAffinityMask(h,c.c_size_t(use)):raise c.WinError(c.get_last_error())
    def log(msg):
        line=f"{dt.datetime.now().isoformat(timespec='seconds')} | {pathlib.Path.cwd().name} | {os.getpid()} | {msg}\n"
        with (root/'queue.log').open('a',encoding='utf8') as f:f.write(line)
        print(line.strip(),flush=True)
    log('WAIT '+pathlib.Path(args[0]).name)
    with (root/'slot.lock').open('a+b') as f:
        while True:
            if avail() < 6.0 or earlier_waiter():
                time.sleep(5)
                continue
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
                break
            except OSError:
                time.sleep(3)
        try:
            log(f'RUN available={avail():.1f}GiB cores={cores[-2:]}')
            r=sp.run(args,stdin=sp.DEVNULL,stdout=sys.stdout,stderr=sys.stderr,
                     creationflags=sp.IDLE_PRIORITY_CLASS|sp.CREATE_NO_WINDOW)
            log(f'EXIT {r.returncode}')
            return r.returncode
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
if __name__=='__main__':sys.exit(run())
