from pathlib import Path
import zipfile,hashlib,json,io
from PIL import Image
r=Path(__file__).parent
shots=[210,313,474]
imgs=[]
for f in shots:
 p=r/('联合08B_210.jpg' if f==210 else '联合09B_313.jpg' if f==313 else '联合09_474.jpg');info=json.loads(p.with_suffix('.json').read_text(encoding='utf8'));data=p.read_bytes()
 assert (p.name,len(data),hashlib.sha256(data).hexdigest(),f)==(info['file'],info['bytes'],info['sha256'],info['frame'])
 assert Path(info['source']).name==('雪线巨拱_联合08B_雪山.blend' if f==210 else '雪线巨拱_联合09B_高低雪线.blend' if f==313 else '雪线巨拱_联合09_高低雪线.blend')
 assert 0<len(data)<1000000 and info['device']=='OPTIX' and info['threads']==16 and info['samples']==8
 assert abs(info['shutter']-(.045 if f==474 else .21))<1e-5
 with Image.open(io.BytesIO(data)) as im:
  assert im.size==(info['width'],info['height']) and im.size==((1920,1080) if f==474 else (2560,1440));im.load()
 print('PASS',f,len(data),info['width'],info['height'],info['seconds']);imgs.append((p,data))
out=r/'雪线巨拱_09B_三个角度.zip'
with zipfile.ZipFile(out,'w',zipfile.ZIP_STORED) as z:
 for p,data in imgs:z.writestr(p.name,data)
with zipfile.ZipFile(out) as z:
 assert len(z.namelist())==3 and z.testzip() is None and all(z.read(p.name)==data for p,data in imgs)
print(out,out.stat().st_size)
