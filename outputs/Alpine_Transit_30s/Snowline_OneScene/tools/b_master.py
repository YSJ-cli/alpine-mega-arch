import os,sys,time,ctypes,json,hashlib
from pathlib import Path
import bpy
R=Path.cwd();sys.dont_write_bytecode=True;sys.path.insert(0,str(R/'tools'))
assert R==Path('D:/Snowline-Final-1K-8101583') and os.environ['CUDA_VISIBLE_DEVICES']=='-1' and bpy.app.background
for file in ('one_traffic.py','one_flight.py','one_master.py'):
 if not (R/'tools'/file).is_file():raise RuntimeError('Build pending module '+file)
import one_master
one_master.run()

