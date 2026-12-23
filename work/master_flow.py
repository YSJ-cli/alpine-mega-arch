from pathlib import Path
import numpy as np,openvdb as vdb
work=Path(__file__).resolve().parent
for name,scale in [('jetstream',8.),('summit',5.),('cornice',.43)]:
 a=np.load(work/(name+'.npy'))
 g=vdb.FloatGrid();g.name='density';g.gridClass=vdb.GridClass.FOG_VOLUME;g.saveFloatAsHalf=True;g.transform=vdb.createLinearTransform(.5*scale)
 g.copyFromArray(a,tolerance=.0012);g.pruneInactive();vdb.write(str(work/(name+'.vdb')),g)
 print('GRID',name,g.evalActiveVoxelBoundingBox(),g.activeVoxelCount())
 del g,a
