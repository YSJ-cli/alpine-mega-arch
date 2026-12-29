from pathlib import Path
import json,numpy as np,collections,math
r=Path(__file__).parent
h=json.loads((r/'hits.json').read_text('utf8'))
for f in ['181','193','210','228','240']:
 for a,b in [(0,.46),(.46,1)]:
  q=[k for x,y,k in h[f] if a<=x<b and k];print(f,a,collections.Counter(k[1] for k in q))
  for n in set(k[1] for k in q):
   sel=[k for k in q if k[1]==n];print(n,np.percentile(np.array([[k[0],*k[2],k[3][2]] for k in sel]),[0,25,50,75,100],axis=0).round(2).T)
for y in [10,13,16,19,22,26,32]:print(y,' / '.join('---' if k is None else ('%s %.0f %.0f %.0f'%(k[1][:2],*k[2])) for x,z,k in h['210'][y*64:y*64+64:4]))
co=np.load(r/'xyz.npy'); print('steps',np.unique(np.diff(co[0,:,0]).round(1),return_counts=True))
