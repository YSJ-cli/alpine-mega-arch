"""Create silent review clips and audit the frame sequence, strictly inside the CPU slot."""
from pathlib import Path
import json,sys,hashlib,ctypes as c,os,subprocess as sp,datetime as dt,math,csv
from fractions import Fraction
from PIL import Image, ImageStat, ImageChops
W=Path(__file__).resolve().parents[1]; V=W/'review';out=W/'delivery';clips=out/'shots';clips.mkdir(exist_ok=True)
assert W==Path.cwd()==Path(str(__import__('pathlib').Path(__file__).resolve().parents[2] / 'work'))
K=c.windll.kernel32;pm=c.c_size_t();sm=c.c_size_t()
assert K.GetProcessAffinityMask(c.c_void_p(-1),c.byref(pm),c.byref(sm)) and pm.value.bit_count()==2 and K.GetPriorityClass(c.c_void_p(-1))==64
def read(p):return json.loads(p.read_text('utf-8-sig'))
def write(p,d):
 t=p.with_suffix('.part');t.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False),'utf8');t.replace(p)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
plan=read(V/'plan.json');jobs=plan['shots'];option=plan['standalone'][0]
ff=['ffmpeg','-hide_banner','-nostdin','-v','error','-xerror','-threads','2','-filter_threads','1','-hwaccel','none']
def check(path,count):
 raw=sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,codec_name,width,height,nb_frames,avg_frame_rate,duration,pix_fmt,time_base:packet=pts,duration','-of','json',path])
 d=json.loads(raw);s,=d['streams'];p=d['packets'];fps=plan['fps']
 assert s['codec_type']=='video' and s['codec_name']=='h264' and s['pix_fmt']=='yuv420p' and [s['width'],s['height']]==plan['size']
 assert int(s['nb_frames'])==len(p)==count and Fraction(s['avg_frame_rate'])==fps and abs(float(s['duration'])-count/fps)<.001
 unit=Fraction(s['time_base'])*fps
 assert all(t['pts']*unit==i and t['duration']*unit==1 for i,t in enumerate(sorted(p,key=lambda t:t['pts'])))
 sp.run(ff+['-i',path,'-map','0:v:0','-an','-f','null','-'],check=True)
 return dict(file=path.name,frames=count,seconds=count/fps,bytes=path.stat().st_size,sha256=sha(path),decode=True,timestamps=True)
def segment(k):
 row=jobs[k];d=W/row['group']/k;start,end=row['start'],row['end'];count=end-start+1
 target=(out/'Snowline_V5_450f.mp4') if k==option else (clips/(k+'.mp4'))
 assert len(list(d.glob('????.jpg')))==count
 prev=None;prev_meta=None;stats=[];flags=[];hashes=[]
 for n in range(start,end+1):
  p=d/('%04d.jpg'%n);m=read(p.with_suffix('.json'))
  assert 0<p.stat().st_size==m['bytes']<1000000 and m['sha256']==sha(p)
  assert m['camera']==row['camera'] and m['frame']==n and m['project']==plan['sha256'] and m['shot']==k
  assert abs(sum(q*q for q in m['q'])-1)<.0001 and m['lens']>0
  with Image.open(p) as im:
   assert list(im.size)==plan['size'] and im.format=='JPEG' and im.mode=='RGB'
   im.draft('RGB',(320,180));im.load();gray=im.convert('L')
  lev=ImageStat.Stat(gray);avg=lev.mean[0];sd=lev.stddev[0]
  assert 2<avg<253 and sd>1,(n,avg,sd)
  delta=ImageStat.Stat(ImageChops.difference(prev,gray)).mean[0] if prev is not None else 0
  if prev_meta:
   if delta<.02:flags.append([n,'small_change',round(delta,4)])
   if delta>50:flags.append([n,'large_change',round(delta,2)])
   if m['sha256']==prev_meta['sha256']:flags.append([n,'exact_duplicate'])
  stats.append([n,round(avg,2),round(sd,2),round(delta,3),m['bytes'],m['sha256']])
  prev=gray;prev_meta=m;hashes.append(m['sha256'])
 with (V/(k+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.writer(f);writer.writerow(['frame','luma','stddev','delta','bytes','sha256']);writer.writerows(stats)
 tmp=W/'tmp'/(k+'.partial.mp4')
 sp.run(ff+['-y','-framerate','30','-start_number',str(start),'-i',d/'%04d.jpg','-frames:v',str(count),'-an','-c:v','libx264','-preset','fast','-crf','16','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-threads','2','-g','30','-bf','0','-video_track_timescale','15360','-movflags','+faststart',tmp],check=True)
 data=check(tmp,count);data.update(shot=k,file=target.relative_to(out).as_posix(),start=start,end=end,source=plan['sha256'],distinct=len(set(hashes)),flags=flags)
 tmp.replace(target);write(V/(k+'.checked.json'),data);print('verified',k,count,len(flags),flush=True)
def finish():
 assert sha(Path(plan['source']))==plan['sha256']
 cuts=[];records={};summary=[]
 for k,j in jobs.items():
  d=read(V/(k+'.checked.json'));p=out/d['file']
  assert sha(p)==d['sha256'] and d['source']==plan['sha256'] and d['frames']==j['end']-j['start']+1
  records[k]=d
  if k!=option:cuts.append(d)
 assert [f for d in cuts for f in range(d['start'],d['end']+1)]==list(range(1,1633))
 assert records[option]['frames']==450 and len(cuts)==12
 manifest=clips/'cuts.ffconcat';manifest.write_text('ffconcat version 1.0\n'+''.join("file '"+d['shot']+".mp4'\n" for d in cuts),'ascii')
 # Demuxer concatenation uses microsecond edit durations. Reassign one 1/30-second tick per packet.
 tmp=W/'tmp/complete.partial.mp4';target=out/'Snowline_12_1632f.mp4'
 sp.run(ff+['-y','-f','concat','-safe','1','-i',manifest,'-map','0:v:0','-c:v','copy','-bsf:v','setts=pts=N*512:dts=N*512:duration=512:time_base=1/15360','-video_track_timescale','15360','-movflags','+faststart',tmp],check=True)
 master=check(tmp,1632);master['file']=target.name;tmp.replace(target)
 summary=[master]+list(records.values())
 (out/'SHA256SUMS.txt').write_text(''.join(d['sha256']+'  '+d['file']+'\n' for d in summary),'utf8')
 write(V/'complete.json',dict(checked=dt.datetime.now().isoformat(),master=master,clips=records,frames=2082,visual=False))
 lines=['# 雪线巨拱 · 白模运镜预览，未定稿','','[正式十二镜](Snowline_12_1632f.mp4)　·　[独立 V5 座舱加长版](Snowline_V5_450f.mp4)','','正式片 54.4 秒，V5 另计 15 秒。两片均为 854 × 480，30 帧每秒，无音轨。镜头按主工程的切点排列，未插入过渡或增删帧。','',
 '本轮保留三维动画、摄影机、构图与原始时序。采用白模统一照明，座舱仅打开透明面，去掉单帧用雪片、体积云、景深和运动模糊。材质、风雪与反射以独立的带材质候选为准。运动与构图待用户确认。','',
 '|镜号|工程帧|帧数|时长（秒）|待复核变化数|','|---|---|---:|---:|---:|']
 for k,d in records.items():lines.append(f"|[{k}]({d['file']})|{d['start']}–{d['end']}|{d['frames']}|{d['seconds']:.3f}|{len(d['flags'])}|")
 lines+=['','已逐帧核验源图、时间戳、文件摘要和视频解码。变化数包含镜头内相邻帧的近静止、完全相同及大幅变化提示，需结合实际动作判断。详见 [实测记录](../review/complete.json)。']
 (out/'README.md').write_text('\n'.join(lines),'utf8');print('complete',master['frames'],records[option]['frames'],flush=True)
if __name__=='__main__':
 job=sys.argv[1]
 if job=='final':finish()
 else:segment(job)
