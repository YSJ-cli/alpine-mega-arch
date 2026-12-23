"""Offline QC with FFmpeg. Original renders stay untouched, all review copies are <1 MB."""
from pathlib import Path
import sys,subprocess,struct,shutil
R=Path(__file__).resolve().parent
def check(path,width,height):
 with path.open('rb') as h:
  head=h.read(24);h.seek(-12,2);end=h.read(12)
 return (head[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>II',head[16:24])==(width,height) and end[4:8]==b'IEND')
def ff(args):
 subprocess.run(['ffmpeg','-v','error','-nostdin','-y',*map(str,args)],check=True)
def jpegs(src,dest,w=1440):
 dest.mkdir(parents=True,exist_ok=True)
 for path in src:
  out=dest/(path.stem+'.jpg')
  for q in (2,3,4,6,9):
   ff(['-i',path,'-frames:v','1','-vf',f'scale={w}:-2:flags=lanczos','-q:v',q,out])
   if 0<out.stat().st_size<1000000:break
  assert out.stat().st_size<1000000
def sheet(paths,out,w=640,tile='2x3'):
 files=R/'work'/'concat_images.txt'
 files.write_text(''.join("file '"+f.resolve().as_posix()+"'\n" for f in paths),encoding='utf8')
 for q in (2,3,4,6):
  ff(['-f','concat','-safe',0,'-i',files,'-vf',f'scale={w}:-2:flags=lanczos,tile={tile}','-frames:v',1,'-q:v',q,out])
  if out.stat().st_size<1000000:break
 assert out.stat().st_size<1000000
def motion():
 checkdir=R/'renders'/'motion'
 for shot in range(1,7):
  paths=sorted(checkdir.glob(f'shot{shot:02d}_*.png'))
  assert len(paths)>=4 and all(check(p,1280,720) for p in paths)
  sheet(paths,R/'work'/f'motion{shot}.jpg',544,'2x'+str((len(paths)+1)//2))
def stills(n):
 paths=sorted((R/'renders'/('check_round_'+str(n))).glob('shot*.png'))
 assert len(paths)==6 and all(check(p,1920,1080) for p in paths)
 jpegs(paths,R/'work'/f'review{n}',1440)
 sheet(paths,R/'work'/f'round_{n}.jpg',704)
def final():
 paths=[R/'renders'/'final'/f'frame_{f:04d}.png' for f in range(1,481)]
 assert len(list((R/'renders'/'final').glob('frame_*.png')))==480 and all(check(p,1920,1080) for p in paths)
 ff(['-xerror','-i',R/'outputs'/'final_alpine_mega_arch.mp4','-f','null','-'])
 sheet([paths[i-1] for i in range(40,481,80)],R/'outputs'/'Alpine_contact.jpg',768)
 jpegs([paths[439]],R/'outputs',1920)
if __name__=='__main__':
 if sys.argv[1]=='motion':motion()
 elif sys.argv[1]=='final':final()
 elif sys.argv[1]=='fleet':
  paths=[R/'outputs'/f'{n}_clay.jpg' for n in ('Kestrel','Atlas','Tern','Pika')]
  ff([arg for p in paths for arg in ['-i',p]]+['-filter_complex',';'.join(f'[{i}:v]scale=912:513,setsar=1[v{i}]' for i in range(4))+';[v0][v1][v2][v3]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0','-frames:v','1','-q:v','2',R/'outputs'/'Flight_studies.jpg'])
 else:stills(int(sys.argv[1]))
