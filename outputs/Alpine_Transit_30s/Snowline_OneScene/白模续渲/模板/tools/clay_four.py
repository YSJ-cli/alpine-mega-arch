"""Child of the original queue. Only this clay renderer runs on four separate cores."""
import os, sys, ctypes as c, subprocess as sp
from pathlib import Path
W=Path(__file__).resolve().parents[1]
args=sys.argv[1:]
assert Path.cwd()==W==Path(str(Path(__file__).resolve().parents[1]))
assert Path(args[0])==Path(__import__('os').environ['WHITE_RENDER_BIN'])
assert Path(args[args.index('-P')+1])in (W/'tools/render_hybrid.py',W/'tools/render_clay_fast.py')
assert args[args.index('--threads')+1]=='4' and args[-2]=='--cycles-device'
assert args[-1] in ('OPTIX+CPU','CUDA+CPU','CPU')
k=c.WinDLL('kernel32',use_last_error=True)
h=c.c_void_p(-1)
pm=c.c_size_t();sm=c.c_size_t()
assert k.GetProcessAffinityMask(h,c.byref(pm),c.byref(sm))
assert k.GetPriorityClass(h)==64 and pm.value.bit_count()==2
# Select one logical processor from each of four physical cores on this machine.
allowed=int(os.environ.pop('CLAY_PARENT_MASK'))
n=c.c_ulong()
k.GetLogicalProcessorInformationEx(0,None,c.byref(n))
buf=c.create_string_buffer(n.value)
assert k.GetLogicalProcessorInformationEx(0,buf,c.byref(n))
offset=0; mask=0; cores=[]
while offset<n.value:
    size=int.from_bytes(buf[offset+4:offset+8],'little')
    assert size>=48 and offset+size<=n.value
    choices=int.from_bytes(buf[offset+32:offset+40],'little') & allowed & sm.value
    if choices:cores.append(choices & -choices)
    offset+=size
mask=sum(cores[-4:])
assert mask.bit_count()==4 and k.SetProcessAffinityMask(h,c.c_size_t(mask))
assert k.GetProcessAffinityMask(h,c.byref(pm),c.byref(sm)) and pm.value==mask
os.environ['CLAY_MASK']=str(mask)
if args[-1]!='CPU':
    os.environ['CUDA_VISIBLE_DEVICES']='0'
    os.environ.pop('CUDA_CACHE_DISABLE',None)
print('CLAY WORKER',args[-1], 'threads=4', 'cores=4', 'priority=Idle',flush=True)
sys.exit(sp.call(args,stdin=sp.DEVNULL,creationflags=sp.IDLE_PRIORITY_CLASS|sp.CREATE_NO_WINDOW))
