from pathlib import Path
import os,subprocess as sp,sys,datetime as dt
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583')
mode=sys.argv[1];assert mode in ('probe','attach','verify')
for k in 'TEMP TMP TMPDIR BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE XDG_CACHE_HOME OIIO_CACHE_PATH OPTIX_CACHE_PATH CUDA_CACHE_PATH PYTHONPYCACHEPREFIX'.split():os.environ[k]=str(R/'tmp')
os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1',ROCR_VISIBLE_DEVICES='-1',OIDN_DEVICE_CUDA='0',OIDN_DEVICE_SYCL='0',OIDN_DEVICE_HIP='0',OIDN_DEFAULT_DEVICE='CPU',ONEAPI_DEVICE_SELECTOR='*:cpu',CUDA_CACHE_DISABLE='1')
log=R/'logs'/('v5_'+mode+'_'+dt.datetime.now().strftime('%H%M%S')+'.log');print(log,flush=True)
with log.open('xb') as f:
 ret=sp.call([sys.executable,'-B','D:/Snowline-S02B-8101583/tools/slot.py','D:/Apps/Blender/blender.exe','-b','--factory-startup','--disable-autoexec','--offline-mode','--threads','2','--python-exit-code','9','-P',str(R/'tools/b_v5_attach.py'),'--',mode,'--cycles-device','CPU'],stdout=f,stderr=sp.STDOUT)
print(log.read_text('utf8',errors='replace')[-5000:]);sys.exit(ret)
