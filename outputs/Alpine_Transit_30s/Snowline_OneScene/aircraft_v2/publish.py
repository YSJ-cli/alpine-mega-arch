from pathlib import Path
import json,hashlib,sys,datetime as dt,io,ctypes as c
import numpy as np
from PIL import Image
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583');W=R/'aircraft_v2';V=W/'review';sys.path.insert(0,str(R/'tools'));K=c.windll.kernel32;pm=c.c_size_t();sm=c.c_size_t();h=c.c_void_p(-1);assert K.GetProcessAffinityMask(h,c.byref(pm),c.byref(sm)) and pm.value.bit_count()==2 and K.GetPriorityClass(h)==64
job=sys.argv[1];assert job in ['S02B','S03']
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,obj):
 t=p.with_suffix('.part');t.write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf8');t.replace(p)
m=read(V/(job+'_rendered.json'));raw=Path(m['raw']);file=Path(m['file']);assert 0<raw.stat().st_size<1000000 and sha(raw)==m['raw_sha256']
if job=='S02B':
 import cockpit,glass_metrics
 assert m['frame']==474 and m['glass']['frame_faces']==884 and not file.exists()
 with Image.open(raw) as im:assert im.size==(1024,576);rgb=np.asarray(im.convert('RGB'))
 out,audit=cockpit.postprocess(rgb,dict(shot=job,F=234,G=474,postprocess=dict(state='pending')))
 assert audit['contacts']==294 and audit['bursts']==12 and audit['hud_leak']==audit['air_leak']==audit['protected_leak']==0 and audit['refraction_px']>0
 for q in (99,97,94,91,87):
  buf=io.BytesIO();Image.fromarray(out).save(buf,format='JPEG',quality=q,subsampling=0)
  if buf.tell()<1000000:break
 assert 0<buf.tell()<1000000;tmp=file.with_suffix('.part');tmp.write_bytes(buf.getvalue());tmp.replace(file);m['weather']=audit
 m['before']=read(V/'glass_before.json');m['after']={'dry':glass_metrics.scan(raw),'composite':glass_metrics.scan(file)}
assert 0<file.stat().st_size<1000000 and sha(file)!=m['reference']
with Image.open(file) as im:assert im.size==(1024,576) and im.mode=='RGB' and im.format=='JPEG';im.load();a=np.array(im,dtype='f')
y=a@np.array([.2126,.7152,.0722]);m.update(bytes=file.stat().st_size,sha256=sha(file),size=[1024,576],luma_percentiles=np.percentile(y,[5,50,95]).tolist(),clipped_pct=float((y>=250).mean()*100),visual='待用户审片',finished=dt.datetime.now().isoformat());save(V/(job+'.json'),m);print('VALID',m['sha256'],m['bytes'])


if job=='S02B':
 import seam_compare
 seam_compare.compare()
