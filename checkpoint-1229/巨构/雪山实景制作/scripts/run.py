import os,sys,subprocess as sp,ctypes,time
from pathlib import Path
D=Path(__file__).resolve().parents[1];os.chdir(D)
exe=Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
base=D.parent/'山体08'/'雪线巨拱_联合09B_高低雪线.blend'
dst=D/'雪线巨拱_实景10A_风积雪.blend'
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='3',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1')
def check_resources(gb,commit):
 if (D/'暂停.txt').exists():raise SystemExit('已暂停，未排队。长渲染须先确认范围、耗时和验收方式。')
 m=(ctypes.c_ulonglong*8)();m[0]=64
 assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
 if m[2]/2**30<=gb or m[4]/2**30<=commit:raise SystemExit('资源不足，退出，不排队。')
def run(job,src='-',args=[],gb=0.5,commit=4,threads=6):
 check_resources(gb,commit)
 cmd=[str(exe),'--factory-startup','-b','--disable-autoexec','--offline-mode','-t',str(threads)]
 if src!='-':cmd+=['--disable-depsgraph-on-file-load',str(base if src=='base' else dst)]
 if job=='render':cmd+=['--log','render','--log-level','info']
 cmd+=['--python-exit-code','9','-P',str(D/'scripts'/(job+'.py')),'--']+args
 print(job,src,args,time.strftime('%H:%M:%S'),flush=True)
 with open(D/'logs'/(job+'_'+src+'_'+'_'.join(args)+'.log'),'wb') as f:
  sp.run(cmd,stdout=f,stderr=sp.STDOUT,check=True,creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS)
if __name__=='__main__':
 job,src,gb,commit,threads,*args=sys.argv[1:];run(job,src,args,float(gb),float(commit),int(threads))

