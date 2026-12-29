import review as R
from PIL import Image
import numpy as np
for k in ('flank','arch','waist'):
 R.camera(k);R.ztex.write(np.full((900,1600),1e5,'f').tobytes());R.draw(752,1.)
 preview=np.asarray(Image.frombytes('RGB',(R.W,R.H),R.get(1)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).resize((960,540)))[:,:,1]
 real=np.asarray(Image.open('cycles-'+k+'.png'))[:,:,3]; print(k,preview.mean(),real.mean(),np.corrcoef(preview.ravel(),real.ravel())[0,1],np.mean(abs(preview.astype('f')-real)))
