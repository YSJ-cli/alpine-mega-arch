from pathlib import Path
import numpy as np, json,hashlib, math
from PIL import Image
from scipy.ndimage import gaussian_filter
from glass_metrics import z
R=Path.cwd();W=R/'aircraft_v2';V=W/'review'
def load(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def measure(p):
 assert 0<p.stat().st_size<1000000
 with Image.open(p) as im:
  assert im.size==(1024,576) and im.format=='JPEG';im.load();a=np.asarray(im,dtype='f')
 b=a[:,:,2]-a[:,:,0];l=a@np.array([.2126,.7152,.0722]);mask=((z&16383)>0)&((z&49152)==0)&(l>28)&(l<230);blue=gaussian_filter(b,2.2);lum=gaussian_filter(l,2.2);g=load(V/'glass_hits.json');critical=math.sqrt(1-1/1.46**2);rows=[]
 for j,row in enumerate(g):
  y=16+36*j;cross=[4*i-2 for i in range(1,len(row)) if row[i] and row[i-1] and (row[i][3]<critical)!=(row[i-1][3]<critical)]
  if len(cross)==1 and 25<cross[0]<995:rows.append((y,cross[0]))
 yp,xp=zip(*rows);ys=np.arange(min(yp),max(yp)+1);xs=np.rint(np.interp(ys,yp,xp)).astype(int);xgrid=xs[:,None]+np.arange(-24,25);ygrid=ys[:,None];good=mask[ygrid,xgrid].mean(axis=1)>.85
 def stats(field):
  strip=field[ygrid,xgrid][good];jump=np.abs(strip[:,8:]-strip[:,:-8]);return dict(median_max_8px=float(np.median(jump.max(axis=1))),p90_max_8px=float(np.percentile(jump.max(axis=1),90)),median_cross_24px=float(np.median(np.abs(strip[:,36]-strip[:,12]))))
 left=mask.copy();left[:,512:]=False;right=mask.copy();right[:,:512]=False
 return dict(path=p.as_posix(),sha256=sha(p),bytes=p.stat().st_size,seam_probe_rows=int(good.sum()),critical_track=rows,chroma=stats(blue),luma=stats(lum),blue_medians=[float(np.median(b[m])) for m in (left,right)],warm_fraction=[float((b[m]<-6).mean()) for m in (left,right)])
def compare():
 paths={'old_dry':R/'stage/S02B.dry.jpg','old':R/'S/S02B_F234_1K.jpg','new_dry':W/'tmp/S02B_F234_dry.jpg','new':W/'S02B_F234_blue_1K.jpg'}
 reports={k:measure(p) for k,p in paths.items() if p.exists()};out=V/'seam_comparison.json';tmp=out.with_suffix('.tmp');tmp.write_text(json.dumps(reports,indent=2),'utf8');tmp.replace(out);print({k:[x['chroma'],x['blue_medians']] for k,x in reports.items()},flush=True)
if __name__=='__main__':compare()

