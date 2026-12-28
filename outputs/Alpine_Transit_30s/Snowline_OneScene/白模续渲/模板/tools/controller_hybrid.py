"""Only one lightweight controller may submit jobs. Each heavy job uses the shared CPU slot exactly once."""
import sys, os, subprocess as sp, time, datetime as dt, json, ctypes as c, hashlib, msvcrt, traceback, shutil
from pathlib import Path
W=Path(__file__).resolve().parents[1]
assert Path.cwd()==W==Path(str(Path(__file__).resolve().parents[1]))
slot=Path(str(Path(__file__).resolve().parents[3] / 'tools/slot.py'))
def read(p):return json.loads(p.read_text('utf-8-sig'))
def now():return dt.datetime.now().isoformat(timespec='seconds')
plan=read(W/'review/plan.json');jobs=plan['shots']
lock=(W/'tmp/controller.lock').open('a+b');lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
for k in 'TEMP TMP TMPDIR BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE XDG_CACHE_HOME OIIO_CACHE_PATH OPTIX_CACHE_PATH CUDA_CACHE_PATH PYTHONPYCACHEPREFIX'.split():os.environ[k]=str(W/'tmp')
os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1',ROCR_VISIBLE_DEVICES='-1',OIDN_DEVICE_CUDA='0',OIDN_DEVICE_SYCL='0',OIDN_DEFAULT_DEVICE='CPU',ONEAPI_DEVICE_SELECTOR='*:cpu',CUDA_CACHE_DISABLE='1')
def folder(k):return W/jobs[k]['group']/k
def frames(k):return range(jobs[k]['start'],jobs[k]['end']+1)
def present(k,f):
 p=folder(k)/('%04d.jpg'%f);doc=p.with_suffix('.json')
 if not p.exists() and not doc.exists():return False
 if not p.exists() or not doc.exists():raise RuntimeError('Incomplete pair, inspect before retry: '+str(p))
 meta=read(doc)
 assert meta['frame']==f and meta['shot']==k and meta['project']==plan['sha256'] and meta['camera']==jobs[k]['camera'] and p.stat().st_size==meta['bytes']<1000000 and p.stat().st_size>0,str(p)
 return True
backend=sys.argv[1] if len(sys.argv)>1 else 'OPTIX+CPU'
assert backend in ('OPTIX+CPU','CUDA+CPU','CPU')
first=sys.argv[2] if len(sys.argv)>2 else next(iter(jobs))
order=list(jobs);i=order.index(first);order=order[i:]+order[:i]
pm=c.c_size_t();sm=c.c_size_t()
assert c.windll.kernel32.GetProcessAffinityMask(c.c_void_p(-1),c.byref(pm),c.byref(sm)) and pm.value.bit_count()>=4
os.environ['CLAY_PARENT_MASK']=str(pm.value)
assert not (W/'PAUSE').exists()
state=dict(device=backend,threads=4,pid=os.getpid(),started=now(),errors={},total=plan['frames'])
def status(phase,key=None,**kwargs):
 counts={k:sum(1 for p in folder(k).glob('[0-9][0-9][0-9][0-9].json')) for k in jobs}
 d=dict(**state,updated=now(),phase=phase,shot=key,counts=counts,produced=sum(counts.values()),**kwargs)
 tmp=W/'review/status.part';tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8');tmp.replace(W/'review/status.json');print(now(),phase,key,d['produced'],kwargs,flush=True)
def paused():return (W/'PAUSE').exists()
def available():
 mem=(c.c_ulonglong*8)();mem[0]=64;assert c.windll.kernel32.GlobalMemoryStatusEx(c.byref(mem))
 return mem[2]>=8.5*2**30 and mem[4]>=12*2**30
def run(key,args,**extras):
 log=W/'logs'/(key+'_'+dt.datetime.now().strftime('%m%d_%H%M%S_%f')+'.log')
 status('submitted',key,log=log.name,**extras)
 with log.open('xb') as out:
  code=sp.call([sys.executable,'-B',slot,*args],stdout=out,stderr=sp.STDOUT,stdin=sp.DEVNULL)
 print(now(),key,'exit',code,flush=True)
 if code:state['errors'][key]=dict(code=code,log=log.name)
 return code
def encode(key):
 task=W/'tools/assemble.py'
 if not task.is_file():return
 if (W/'review'/(key+'.checked.json')).exists():return
 run('encode_'+key,[sys.executable,'-B',task,key])
def work():
 failed=set();diagnostics='--diagnose' in sys.argv
 while True:
  any_missing=False
  for k in order:
   if k in failed:continue
   if paused():status('paused');return
   gaps=[f for f in frames(k) if not present(k,f)]
   if not gaps:
    if 'encode_'+k not in state['errors']:encode(k)
    continue
   any_missing=True
   start=gaps[0];end=start
   for f in gaps[1:]:
    if f!=end+1:break
    end=f
   if not available():status('waiting_memory',k,start=start,end=end)
   while not available():
    if paused():status('paused');return
    time.sleep(15)
   if shutil.disk_usage(W).free<5*2**30:raise RuntimeError('Low disk space')
   args=[sys.executable,'-B',W/'tools/clay_four.py',__import__('os').environ['WHITE_RENDER_BIN'],'-b','--factory-startup','--disable-autoexec','--offline-mode','--threads','4','--python-exit-code','9','-P',W/'tools'/('render_clay_fast.py' if '--verify-clay' in sys.argv else 'render_hybrid.py'),'--',k,str(start),str(end),'--cycles-device',state['device']]
   if diagnostics:
    args[args.index('-P'):args.index('-P')]=['--debug-cycles','--log','cycles','--log-level','debug']
    diagnostics=False
   rc=run(k,args,start=start,end=end)
   if paused():status('paused');return
   if rc and state['device']!='CPU':
    log=W/'logs'/state['errors'][k]['log']
    with log.open('rb') as f:
     f.seek(max(0,f.seek(0,2)-131072));tail=f.read().lower()
    if any(tag in tail for tag in (b'out of memory',b'out of gpu memory',b'cuda error',b'optix error',b'clay_gpu_unavailable',b'failed to allocate gpu',b'cuda_error_')):
     state['gpu_failure']=dict(device=state['device'],shot=k,**state['errors'].pop(k))
     state['device']='CPU'
     status('retry_four_thread_cpu',k)
     # Recompute gaps. A fully written frame is never rendered twice.
     break
   if rc or not present(k,start):
    state['errors'].setdefault(k,dict(code=rc,frame=start));failed.add(k)
    if len(failed)>=2:status('needs_review',k);return
    continue
   if all(present(k,f) for f in frames(k)):encode(k)
  if not any_missing:break
 if state['errors']:status('needs_review');return
 if not (W/'tools/assemble.py').is_file():status('frames_done');return
 code=run('final',[sys.executable,'-B',W/'tools/assemble.py','final'])
 status('needs_review' if code else 'complete')
try:
 status('starting');work()
except Exception as e:
 state['errors']['controller']=str(e);status('needs_review');traceback.print_exc();sys.exit(1)
