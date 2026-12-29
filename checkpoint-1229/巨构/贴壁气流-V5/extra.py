from pathlib import Path
p=Path('../贴壁气流-V4/cross.py')
s=p.read_text('utf8')
s=s[:s.index('shots=[')]+"""shots=[
 ('explorer',(-1236.56,-655.15,407.16),(-1233.10,-652.80,407.19),39),
 ('camp',(-1232.8,-666.9,409.85),(-1240.6,-653.55,407.34),25),
 ('convoy',(-400.3,-19.65,105.19),(-385.,-15.30,104.25),39),
 ('basin',(-761.,-444.,137.),(-275.,-370.,-39.),39),
]
if '--' in sys.argv:shots=[s for s in shots if s[0] in sys.argv[sys.argv.index('--')+1:]]
""" +s[s.index('# No changes'):]
s=s.replace("'SL_AIR_01'","'SL_AIR_0'").replace('V4 · review','V5 · review')
s=s[:s.index('prefs=b.context')]+"""c.device='CPU';s.render.threads_mode='FIXED';s.render.threads=5;c.samples=5;s.cycles.use_denoising=True
s.render.use_persistent_data=True
import numpy as np
from mathutils.bvhtree import BVHTree
if not (P/'cloud.npy').exists():
 for nam,filename in [('Stratocumulus · opaque multiple scatter core','cloud'),('Snow range  /  42 km','ridge'),('R21 / OTS Sastrugi Ridge','lip'),('Traverse / wind cornice','campbase'),('East cut','east'),('Northern abutment','north'),('Foreground nunatak · cornice','crag')]:
  o=D.objects[nam];me=o.data
  a=np.empty((len(me.vertices),3),'f');me.vertices.foreach_get('co',a.ravel())
  m=np.asarray(o.matrix_world);a=(a@m[:3,:3].T+m[:3,3]).astype('f')
  np.save(P/filename,a)
  print(nam,me.materials.keys()[:3],a.shape,'limits',a.min(0),a.max(0),flush=True)
 def getSurface(k,xx,yy):
  ob=D.objects[k];g=b.context.evaluated_depsgraph_get()
  tree=BVHTree.FromObject(ob,g)
  v=ob.matrix_world.inverted()
  hit=lambda x,y:tree.ray_cast(v@Vector((x,y,2000.)),Vector((0,0,-1)),5000)[0]
  return np.array([[float((ob.matrix_world@r).z)if (r:=hit(x,y)) is not None else -3000 for x in xx]for y in yy],dtype='f')
 for k,n in [('Stratocumulus · opaque multiple scatter core','sea'),('Snow range  /  42 km','rock')]:
  grid=np.arange(-1740,1741,10)
  np.save(P/n,getSurface(k,grid,grid))
  print('sampled',k,flush=True)
 grid=[np.arange(-1258,-1223,.125),np.arange(-672,-638,.125)]
 tops=np.maximum(*[getSurface(k,*grid) for k in ['Traverse / wind cornice','R21 / OTS Sastrugi Ridge']])
 np.save(P/'campground',tops)
 print('camp heights',tops.min(),tops.max(),flush=True)
""" +s[s.index('for label,eye,target,lens in shots:'):]
Path('plates.py').write_text(s,encoding='utf8')
