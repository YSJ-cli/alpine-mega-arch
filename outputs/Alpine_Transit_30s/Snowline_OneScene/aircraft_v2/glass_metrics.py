from pathlib import Path
import numpy as np, json,hashlib
from PIL import Image
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583');W=R/'aircraft_v2';V=W/'review'
mask=Path('D:/alpine-mega-arch-backup-20261227-023304/outputs/Alpine_Transit_30s/S01B_Cockpit/V5/_work/storm/masks/Z0234.bin')
z=np.fromfile(mask,dtype='<u2').reshape(720,1280);z=z[(np.arange(576)*1.25+.625).astype(int)[:,None],(np.arange(1024)*1.25+.625).astype(int)]
def scan(p):
 assert 0<p.stat().st_size<1000000
 im=Image.open(p);assert im.size==(1024,576);a=np.array(im).astype('f');b=a[:,:,2]-a[:,:,0];y=a.mean(2);ok=((z&16383)>0)&((z&32768)==0)&(y>28)&(y<230);q={}
 for name,g in [('left',ok[:,:512]),('right',ok[:,512:])]:
  t=a[:,:512] if name=='left' else a[:,512:];m=t[g];v=m[:,2]-m[:,0];q[name]=dict(median=np.median(m,axis=0).tolist(),blue_minus_red=np.percentile(v,[5,50,95]).tolist(),warm_pct=round(100*float((v< -6).mean()),2))
 print(p.name,q)
 for j in range(0,576,64):
  print(j,' '.join('%3d'%np.median(b[j:j+64,k:k+64][ok[j:j+64,k:k+64]]) if ok[j:j+64,k:k+64].sum()>180 else '  .' for k in range(0,1024,64)))
 for label,t,m in [('X',b,ok),('Y',b.T,ok.T)]:
  score=np.abs(t[:,4:]-t[:,:-4])*(m[:,4:]&m[:,:-4]);indices=np.argsort(-(score>14).sum(0))[:8];q[label]=[(int(k+2),int((score[:,k]>14).sum())) for k in indices];print(label,q[label])
 return q
if __name__=='__main__':
 d={p.name:scan(p) for p in [R/'stage/S02B.dry.jpg',R/'S/S02B_F234_1K.jpg']};(V/'glass_before.json').write_text(json.dumps(d,indent=2),'utf8')
