from review import *
from PIL import Image
for file in P.glob('biased-*.exr'):
 try:channels=OpenEXR.File(str(file)).channels()
 except Exception:continue
 q=list(channels.values())[0].pixels
 _,k,f=file.stem.split('-')
 camera(k)
 ztex.write(np.ones((H,W),'f').__mul__(60000).tobytes())
 draw(int(f))
 ref=1-np.exp(-alpha())
 ref=np.asarray(Image.fromarray(ref).resize((256,144),resample=Image.Resampling.BOX))
 print(k,f,q.shape,'ours',ref.mean(),np.percentile(ref,99),ref.max(),flush=True)
 for j in (2,3):
  if q.shape[-1]<=j:continue
  arr=q[:,:,j]/(ice[-1] if j==2 else 1.)
  print(j,'avg/p99/max/error/corr',np.round([arr.mean(),np.percentile(arr,99),arr.max(),np.abs(ref-arr).mean(),np.corrcoef(arr.ravel(),ref.ravel())[0,1]],4),flush=True)
