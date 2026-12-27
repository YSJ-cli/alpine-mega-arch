from pathlib import Path
import os,sys,subprocess as sp,ctypes as c
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583')
K=c.windll.kernel32;h=c.c_void_p(-1);pm=c.c_size_t();sm=c.c_size_t()
assert K.GetProcessAffinityMask(h,c.byref(pm),c.byref(sm)) and pm.value.bit_count()==2 and K.GetPriorityClass(h)==64
sys.exit(sp.call(['node',str(R/'tools/webcheck.cjs')],creationflags=sp.IDLE_PRIORITY_CLASS|sp.CREATE_NO_WINDOW))
