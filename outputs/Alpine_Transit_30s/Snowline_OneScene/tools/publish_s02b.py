from pathlib import Path
import sys,os,json,hashlib,ctypes as c,io
from PIL import Image
import numpy as np
import cockpit
R=Path.cwd();assert R==cockpit.ROOT
K=c.windll.kernel32;h=c.c_void_p(-1);pm=c.c_size_t();sm=c.c_size_t()
assert K.GetProcessAffinityMask(h,c.byref(pm),c.byref(sm)) and pm.value.bit_count()==2 and K.GetPriorityClass(h)==64
p=R/'stage/S02B.dry.json';meta=json.loads(p.read_text('utf8'));src=R/'stage/S02B.dry.jpg';assert src.stat().st_size<1000000 and meta['dry_sha256']==hashlib.sha256(src.read_bytes()).hexdigest()
with Image.open(src) as im: rgb=np.asarray(im.convert('RGB'))
out,report=cockpit.postprocess(rgb,meta['source'])
for q in (99,97,95,92,88):
 buf=io.BytesIO();Image.fromarray(out).save(buf,format='JPEG',quality=q,subsampling=0)
 if buf.tell()<1000000:break
assert 0<buf.tell()<1000000
import datetime as dt
assert meta['project_sha256']==json.loads((R/'review/priority_S02B.json').read_text('utf8'))['project_sha256'] and meta['blender_frame']==474
assert 'S02B' not in json.loads((R/'review/scope.json').read_text('utf8'))['held']
assert not (R/'stage/S02B.jpg').exists()
file=R/'stage/S02B.jpg';tmp=file.with_suffix('.part');tmp.write_bytes(buf.getvalue());tmp.replace(file)
meta.update(bytes=file.stat().st_size,sha256=hashlib.sha256(file.read_bytes()).hexdigest(),finished=dt.datetime.now().isoformat(),encoder_quality=q,post_script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
with Image.open(file) as check:assert check.size==(1024,576) and check.format=='JPEG';check.load()
tmp=R/'stage/S02B.tmp';tmp.write_text(json.dumps(meta,ensure_ascii=False,indent=1),'utf8');tmp.replace(R/'stage/S02B.json');print('CANOPY',report,flush=True)
