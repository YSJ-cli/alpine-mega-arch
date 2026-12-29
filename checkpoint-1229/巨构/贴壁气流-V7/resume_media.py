from pathlib import Path
import subprocess as sp, os, sys
from model import *
import ctypes
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x40)
def small(cmd,*args,**kw):
 if cmd[0]=='ffmpeg':
  cmd[1:1]=['-filter_threads','1','-filter_complex_threads','1']
  for i in range(len(cmd)-1):
   if cmd[i]=='-threads':cmd[i+1]='1'
 kw['creationflags']=sp.IDLE_PRIORITY_CLASS
 return raw(cmd,*args,**kw)
raw=sp.Popen
sp.Popen=small
target=DST/'V6B_与_V7_六档宽窄同帧对比.mp4'
if not target.exists():
 temp=DST/'_气流V7_合成中'
 temp.mkdir(exist_ok=True)
 import sync
 sync.DST=temp
 sync.movie()
 movie=temp/target.name
 meta=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,r_frame_rate,duration,nb_frames','-of','json',str(movie)])
 info=json.loads(meta)['streams'][0]
 assert info['nb_frames']=='885' and info['r_frame_rate']=='30/1'
 assert (info['width'],info['height'])==(1600,900)
 movie.rename(target)
 temp.rmdir()
 print('ready',info,flush=True)
import test_media
