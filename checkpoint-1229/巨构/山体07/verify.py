from pathlib import Path
import json, hashlib, os, numpy as np
from PIL import Image
r=Path(__file__).parent
cs={c['f']:c for c in json.loads((r/'cam.json').read_text('utf8'))}; p1=np.array(cs[1]['p']);p2=np.array(cs[210]['p']);print('hood',np.linalg.norm(p1-np.array([-1233.16235,-652.89471,407.81418])),'anchor',np.linalg.norm(p2-np.array([0.,-32.,308.])))
info=json.loads((r/'rock.json').read_text()); materials={}
for t in ['Diffuse','Displacement','Rough','AO']:
 d=info[t]['2k']['jpg'];fname=d['url'].split('/')[-1];path=r/fname;assert hashlib.md5(path.read_bytes()).hexdigest()==d['md5'];materials[t]=d
sources=[]
for p in sorted(r.glob('264?-????.tif')):
 with Image.open(p) as im:
  E,N=[int(z)*1000 for z in p.stem.split('-')];assert im.size==(500,500);assert tuple(im.tag_v2[33550][:2])==(2,2); e,n=im.tag_v2[33922][3:5];assert E==e and N+1000==n
 sources.append(dict(file=p.name,url=Path(str(p)+'.url').read_text(),sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
print('verified survey',len(sources));assert len(sources)==42
(r/'sources.json').write_text(json.dumps(dict(credit='© swisstopo, swissALTI3D (2025) · 2 m · EPSG:2056. Adapted elevation and orientation for S02. Rock Face 03, by Dario Barresi & Rico Cilliers / Poly Haven (CC0).',terrain=sources,materials=materials),indent=2,ensure_ascii=False),encoding='utf8')
for f in [r/'机位.jpg',r.parent/'合片06/final/0210.jpg',r/'北壁_210.jpg']:
 if not f.exists():continue
 with Image.open(f) as im:
  print(f.name,im.size,f.stat().st_size);im.verify()
 if f==r/'北壁_210.jpg':
  j=json.loads(f.with_suffix('.json').read_text(encoding='utf8'));assert 0<f.stat().st_size<1000000 and hashlib.sha256(f.read_bytes()).hexdigest()==j['sha256']
  assert (j['width'],j['height'])==(2560,1440)
