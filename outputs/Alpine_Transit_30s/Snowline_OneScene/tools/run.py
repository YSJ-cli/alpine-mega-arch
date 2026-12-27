"""One shared queue entry per job. No detached or nested queues."""
import os,sys,subprocess as sp,datetime as dt,pathlib,hashlib,json
R=pathlib.Path(__file__).resolve().parents[1]
assert R==pathlib.Path.cwd()==pathlib.Path('D:/Snowline-Final-1K-8101583')
slot='D:/Snowline-S02B-8101583/tools/slot.py'
for n in ('TEMP TMP TMPDIR BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE XDG_CACHE_HOME OIIO_CACHE_PATH OPTIX_CACHE_PATH CUDA_CACHE_PATH PYTHONPYCACHEPREFIX').split():os.environ[n]=str(R/'tmp')
os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1',ROCR_VISIBLE_DEVICES='-1',OIDN_DEVICE_CUDA='0',OIDN_DEVICE_SYCL='0',OIDN_DEVICE_HIP='0',OIDN_DEFAULT_DEVICE='CPU',ONEAPI_DEVICE_SELECTOR='*:cpu',CUDA_CACHE_DISABLE='1')
for job in sys.argv[1:]:
 assert job.isalnum()
 if job=='finishcanopy':raise RuntimeError('S02B uses publish_s02b.py in the same CPU slot')
 if job=='S02B' and (R/'stage/S02B.jpg').exists():raise RuntimeError('already rendered S02B')
 if job in ('T09','T05','T06','T08','T12','S03','S04','S05','S06'):
  import time
  while not (R/'review/one_ready.json').exists():
   if job in json.loads((R/'review/scope.json').read_text('utf8'))['held']:sys.exit(0)
   time.sleep(5)
 scope=json.loads((R/'review/scope.json').read_text('utf8'))
 if job.upper() in scope['held'] or (job.lower()=='finishcanopy' and 'S02B' in scope['held']):
  print('HOLD',job,flush=True);continue
 if job in scope['retained']:
  assert hashlib.sha256((R/'stage'/(job+'.jpg')).read_bytes()).hexdigest()==scope['retained'][job]
  print('KEEP',job,flush=True);continue
 if job in ('T06','T08','T12'):
  import time,ctypes as c
  def wait_priority():
   if (R/'stage/S02B.json').exists():return False
   k=c.windll.kernel32;k.OpenProcess.restype=c.c_void_p;h=k.OpenProcess(0x100000|0x1000,False,24888)
   if not h:return False
   handle=c.c_void_p(h)
   try:
    times=(c.c_ulonglong*4)()
    if not k.GetProcessTimes(handle,*(c.byref(times,8*i) for i in range(4))):return False
    start=dt.datetime.fromtimestamp(times[0]/1.e7-11644473600)
    return abs((start-dt.datetime(2026,12,27,9,18,53)).total_seconds())<3 and k.WaitForSingleObject(handle,0)==258
   finally:k.CloseHandle(handle)
  if wait_priority():print('Giving priority to S02B',flush=True)
  while wait_priority():time.sleep(5)
 if job[0] in 'ST':
  import ctypes as ct,time
  # Leave headroom for shader compilation and the peak Cycles acceleration structure.
  while True:
   mem=(ct.c_ulonglong*8)();mem[0]=64
   assert ct.windll.kernel32.GlobalMemoryStatusEx(ct.byref(mem))
   ram,commit=mem[2]/2**30,mem[4]/2**30
   if ram>=8.5 and commit>=12:break
   if job in json.loads((R/'review/scope.json').read_text('utf8'))['held']:sys.exit(0)
   print('Waiting for memory',job,round(ram,1),round(commit,1),flush=True);time.sleep(20)
 args=['D:/Apps/Blender/blender.exe','-b','--factory-startup','--disable-autoexec','--offline-mode','--threads','2','--python-exit-code','9','-P',str(R/'tools/scene.py'),'--',job,'--cycles-device','CPU'] if job[0] in 'ST' else [sys.executable,'-B',R/'tools'/(job+'.py')]
 log=R/'logs'/(job+'-'+dt.datetime.now().strftime('%m%d-%H%M%S-%f')+'.log')
 print('Running',job,log,flush=True)
 with log.open('wb') as f: ret=sp.run([sys.executable,'-B',slot,*args],stdout=f,stderr=sp.STDOUT)
 print(log.read_text('utf8',errors='replace')[-1400:],flush=True)
 if ret.returncode:sys.exit(ret.returncode)

