"""Clear the entire swept track envelope; lower the substrate, raise the blind roof.
All changes stay behind the portal views; dimensions and coordinates in metres.
"""
import numpy as np,bpy,math
from pathlib import Path
def correct():
 s=bpy.context.scene
 for o in s.objects:
  if o.type!='MESH':continue
  under=o.name.startswith(('Snow range','East cut','Traverse / wind','Shelf · protected'))
  over=o.name.startswith(('Gneiss ·','Western schist','Eastern schist','Overcut cornice'))
  if not (under or over):continue
  m=o.data;v=m.vertices
  a=np.empty(len(v)*3,'f');v.foreach_get('co',a);a=a.reshape(-1,3)
  x,y,z=a.T
  d=np.abs(x)
  offset=np.sign(x)*.00151*np.clip(d-1120.,0,255)**2
  delta=np.abs(y-offset)
  if under:
   edge=np.maximum(0.,delta-56.)
   limit=71.-o.location.z+edge*1.13+np.maximum(0,d-1399.)*1.22+np.maximum(0,813.-d)*1.45
   zz=np.minimum(z,limit)
  if over:
   # Protect the 43m half bore with a 9m horizontal safety margin and a 12m roof blanket.
   edge=np.maximum(0.,delta-52.)
   floor=159.+.631*np.sin(x*.081)+.547*np.cos(y*.113)-o.location.z-edge*.96-np.maximum(0,d-1389.)*.94-np.maximum(0,1119.-d)*1.14
   zz=np.maximum(z,floor)
  cnt=np.count_nonzero(np.abs(zz-z)>.001)
  if cnt:
   print('RELIEF',o.name,cnt,flush=True)
   a[:,2]=zz;v.foreach_set('co',a.ravel());m.update()
 s.frame_set(440)
if __name__=='__main__':
 correct()
 bpy.context.preferences.filepaths.save_version=0
 bpy.ops.wm.save_as_mainfile(filepath=str(Path(__file__).resolve().parent/'wind'/'bore_clear.blend'),compress=True)
