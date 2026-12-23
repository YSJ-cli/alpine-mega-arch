import openvdb as vdb,numpy as np
from pathlib import Path
root=Path(__file__).resolve().parent
a=np.load(root/'work'/'moisture.npy',mmap_mode='r')
g=vdb.FloatGrid();g.gridClass=vdb.GridClass.FOG_VOLUME;g.name='density';g.saveFloatAsHalf=True
g.transform=vdb.createLinearTransform(3060./a.shape[1])
g.copyFromArray(np.ascontiguousarray(a.transpose(2,1,0)),tolerance=.001)
g.pruneInactive();print(g.activeVoxelCount(),g.evalActiveVoxelBoundingBox())
vdb.write(str(root/'work'/'Alpine_Convection.vdb'),g)
