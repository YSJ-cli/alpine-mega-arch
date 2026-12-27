import os,sys,subprocess as sp,datetime as dt,pathlib,ctypes as c,time
R=pathlib.Path.cwd();assert R==pathlib.Path('D:/Snowline-Final-1K-8101583');W=R/'aircraft_v2';V=W/'review';slot='D:/Snowline-S02B-8101583/tools/slot.py'
for k in 'TEMP TMP TMPDIR BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE XDG_CACHE_HOME OIIO_CACHE_PATH OPTIX_CACHE_PATH CUDA_CACHE_PATH PYTHONPYCACHEPREFIX'.split():os.environ[k]=str(W/'tmp')
os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1',ROCR_VISIBLE_DEVICES='-1',OIDN_DEVICE_CUDA='0',OIDN_DEVICE_SYCL='0',OIDN_DEVICE_HIP='0',OIDN_DEFAULT_DEVICE='CPU',ONEAPI_DEVICE_SELECTOR='*:cpu',CUDA_CACHE_DISABLE='1')
job=sys.argv[1];assert job in ('probe','build','S02B','S03','check')
if job in ('S02B','S03','build'):
 while True:
  mem=(c.c_ulonglong*8)();mem[0]=64;assert c.windll.kernel32.GlobalMemoryStatusEx(c.byref(mem))
  if mem[2]>=8.5*2**30 and mem[4]>=12*2**30:break
  time.sleep(10)
args=['D:/Apps/Blender/blender.exe','-b','--factory-startup','--disable-autoexec','--offline-mode','--threads','2','--python-exit-code','9','-P',str(W/('b_probe.py' if job=='probe' else 'b_make.py')),'--',job,'--cycles-device','CPU'] if job!='check' else [sys.executable,'-B',str(W/'check.py')]
log=V/(job+'_'+dt.datetime.now().strftime('%H%M%S')+'.log');print(log,flush=True)
with log.open('xb') as f:ret=sp.call([sys.executable,'-B',slot,*args],stdout=f,stderr=sp.STDOUT)
print(log.read_text('utf8',errors='replace')[-1250:]);sys.exit(ret)
