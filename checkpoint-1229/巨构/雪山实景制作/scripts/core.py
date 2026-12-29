from pathlib import Path
import sys,os,json,hashlib
import numpy as np
D=Path(__file__).resolve().parents[1];A=D.parent/'山体07';B=D.parent/'山体08'
SRC=B/'雪线巨拱_联合09B_高低雪线.blend';DST=D/'雪线巨拱_实景10A_风积雪.blend'
SHA='37e66032742117696d61a07616f8acd48eaaecbfb65be237c02ef296fbb50f40'
G=D/'data';I=D/'原图';P=D/'对照';V=D/'连续';L=D/'logs'
for p in [G,I,P,V,L]:p.mkdir(exist_ok=True)
names=dict(near='Traverse / wind cornice',low='09 / 西侧低脊 · 薄雪与裸岩',far='Snow range  /  42 km',wall='S02  /  艾格峰 · 北壁',foot='S02  /  北侧前坡',east='East cut',over='Overcut cornice',nun='Foreground nunatak · cornice',north='Northern abutment',west='Gneiss · west avalanche roof',roof='Gneiss · east avalanche roof',shelf='Shelf · protected approach',camp='R21 / OTS Sastrugi Ridge')
cloud='Stratocumulus · opaque multiple scatter core'
cam='S02B | 舱内参考 · 停渲'
sides=list(names)[5:-1]
frames=[313,420,474,210,1486,1723]
cuts=[180,181,240,241,600,601,1632,1633,2082,2083]
def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding='utf8')
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def world(o):
 xyz=np.empty((len(o.data.vertices),3),'f');o.data.vertices.foreach_get('co',xyz.ravel())
 m=np.array(o.matrix_world,'f')
 return xyz@m[:3,:3].T+m[:3,3]
def field(m,key):
 a=np.empty(len(m.vertices),'f');m.attributes[key].data.foreach_get('value',a);return a
def grids(k):
 if k in ('near','far','low','wall','foot'):
  with np.load(dict(near=B/'near_data.npz',low=B/'low09.npz',far=B/'far_data.npz',wall=A/'dem.npz',foot=A/'lower.npz')[k]) as d:
   xyz=d['xyz'];attr=d['snow']
  if k=='near':attr=np.load(B/'high09.npy')
  if k=='low':
   z=xyz[:,:,2];avg=z.copy()
   for _ in range(15):avg[1:-1,1:-1]=.25*(avg[1:-1,:-2]+avg[1:-1,2:]+avg[:-2,1:-1]+avg[2:,1:-1])
   z+=(avg-z)*.54*np.clip((z-25.)/55.,0.,1.)
  return xyz,attr
 d=np.load(G/(k+'_base.npz'));return d['xyz'],d['attr']
def log(*a): print(*a,flush=True)
def progress(t):
 with (D/'进度.md').open('a',encoding='utf8') as f:f.write('\n- '+t+'\n')

