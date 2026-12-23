"""Lossless PNG renders stay in renders/Daylight. Presentation copies are limited to <1 MB."""
from pathlib import Path
from review import check,ff,sheet
from base64 import b64encode,b64decode
import sys,struct,zipfile,json,subprocess,shutil
root=Path(__file__).resolve().parent;out=root/'outputs';dst=out/'Daylight';dst.mkdir(exist_ok=True)
raw=root/'renders'/'Daylight';stills=out/'stills'
def path(i):
 return raw/f'shot{i:02d}_f{i*80-40:04d}.png'
def publish(i):
 p=path(i);jpg=dst/(p.stem+'.jpg')
 if not p.exists():return False
 assert check(p,1920,1080)
 with p.open('rb') as h:h.seek(24);assert h.read(1)==bytes([16])
 if not jpg.exists() or jpg.stat().st_mtime<p.stat().st_mtime:
  for q in (1,2,3,4,5,7,9):
   ff(['-i',p,'-vf','scale=in_range=full:out_range=full:flags=lanczos+accurate_rnd+full_chroma_int,format=yuvj444p','-frames:v',1,'-q:v',q,jpg])
   if 0<jpg.stat().st_size<1000000:break
  assert 0<jpg.stat().st_size<1000000
  data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(jpg)]))['streams'][0]
  assert (data['width'],data['height'])==(1920,1080)
 print(i,jpg.stat().st_size)
 return True
def data(p):
 assert 0<p.stat().st_size<1000000
 return 'data:image/jpeg;base64,'+b64encode(p.read_bytes()).decode()
def finish():
 pts=[dst/(path(i).stem+'.jpg') for i in range(1,7)]
 full=out/'Daylight_contact.jpg'
 sheet(pts,full,768)
 with zipfile.ZipFile(out/'Daylight_1080p.zip','w',zipfile.ZIP_STORED) as z:
  for p in pts:z.write(p,p.name)
 with zipfile.ZipFile(out/'Daylight_1080p.zip') as z:
  assert z.testzip() is None and len(z.infolist())==6 and all(k.file_size<1000000 for k in z.infolist())
 pairs=[[data(stills/p.name),data(p)] for p in pts]
 src=(root/'work'/'compare_template.html').read_text('utf8')
 page=src.replace('@@DATA@@',json.dumps(pairs))
 assert page.count('data:image/jpeg;base64,')==12
 (out/'Daylight_compare.html').write_text(page,encoding='utf8')
 print('All six verified')
if __name__=='__main__':
 ok=[publish(i) for i in range(1,7)]
 if all(ok) and 'finish' in sys.argv:finish()
