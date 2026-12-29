from pathlib import Path
import shutil,subprocess as sp,json,hashlib
P=Path(__file__).resolve().parent
out=Path('D:/巨构查阅/贴壁气流-V4-5857916')
clips=out/'分镜';clips.mkdir(exist_ok=True)
shots=[('arch','斜掠拱肋',150),('waist','双侧分流',165),('flank','侧看塔腰',150),('crown','塔冠上下',150),('table','承台',120),('cross','横风俯视',150),('wide','全桥',150)]
for i,(tag,title,num) in enumerate(shots):
 src=P/('V4_'+tag+'.mp4')
 shutil.copy2(src,clips/('%02d_%s.mp4'%(i+1,title)))
def build(name,ids):
 seq=[shots[i] for i in ids]
 (P/'sequence.txt').write_text(''.join("file 'V4_%s.mp4'\n"%t[0] for t in seq))
 target=out/(name+'.mp4')
 sp.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',str(P/'sequence.txt'),'-c','copy','-movflags','+faststart',str(target)],check=True)
 data=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,r_frame_rate,duration,nb_frames','-of','json',str(target)]))['streams'][0]
 print(name,data,flush=True)
 assert int(data['nb_frames'])==sum(e[2] for e in seq)
 assert data['r_frame_rate']=='30/1' and data['width']==1600 and data['height']==900
 return target
preview=build('雪线巨拱_横风V4_七镜联看',range(7))
tower=build('横风V4_塔腰与塔冠',[1,2,3])
for path in [preview,tower]:
 r=sp.run(['ffmpeg','-threads','3','-v','error','-i',str(path),'-an','-vf','scale=400:224:flags=area','-threads','2','-f','framemd5','-'],capture_output=True,check=True)
 a=[v.split(',')[-1].strip() for v in r.stdout.decode().splitlines() if not v.startswith('#')]
 print('decode check',path.name,len(a),len(set(a)),flush=True)
 assert len(a)==len(set(a))
 assert not r.stderr,r.stderr[:250]
