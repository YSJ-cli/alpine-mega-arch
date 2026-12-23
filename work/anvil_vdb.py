from pathlib import Path
import openvdb as vdb,numpy as np
work=Path(__file__).resolve().parent
a=np.load(work/'anvil.npy',mmap_mode='r')
g=vdb.FloatGrid();g.gridClass=vdb.GridClass.FOG_VOLUME;g.name='density';g.saveFloatAsHalf=True
g.transform=vdb.createLinearTransform(4.)
g.copyFromArray(np.ascontiguousarray(a.transpose(2,1,0)),tolerance=.0017)
g.pruneInactive();print(g.activeVoxelCount(),g.evalActiveVoxelBoundingBox())
vdb.write(str(work/'EveningReef.vdb'),g)
del a,g
