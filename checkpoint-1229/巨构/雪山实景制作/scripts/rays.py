from core import *
from scipy.spatial import cKDTree
rec=json.loads((G/'probe.json').read_text(encoding='utf8'))
for k in ('near','low'):
 g,old=grids(k);tree=cKDTree(g[:,:,:2].reshape(-1,2));d=np.load(G/(k+'_diag.npz'));factors=[d[n].ravel() for n in ['slope','score','pocket','lee']]
 for f in ('313','420','474'):
  rows=np.array([r[:3]+r[4:] for r in rec[f]['rays'] if r[3]==k])
  if not len(rows):continue
  x,y,dist,X,Y,Z,nz=rows.T
  i=tree.query(rows[:,3:5])[1]
  slope,score,pocket,lee=[a[i] for a in factors]
  print(k,f,len(x),'coverage',(score>0).mean())
  for r in np.arange(.2,1,.1):
   j=(y>=r)&(y<r+.1)&(x<(.38 if f=='313' else .5))
   if j.any():
    print(round(r,2),int(j.sum()),'XYZ',np.median(np.c_[X,Y,Z][j],0).astype(int),'slope',int(np.median(slope[j])),'score',np.percentile(score[j],[10,25,50,75,90]).astype(int),'cov',round((score[j]>0).mean(),2))
  for a in [40,100,150,200,250,300,350,400]:
   j=(Z>=a)&(Z<a+50)&(x<.5)
   if j.any():print(a,int(j.sum()),'score',np.percentile(score[j],[10,25,50,75,90]).astype(int),'cov',round((score[j]>0).mean(),2))
 del tree
