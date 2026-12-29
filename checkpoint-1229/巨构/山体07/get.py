from test import *
import cv2,numpy as np,json
v=cv2.imread(str(r/'2025.tif'),-1);print('image',None if v is None else (v.shape,v.dtype,v.min(),v.max()),flush=True)
for nt in ('test1.json','test2.json'):
 if (r/nt).exists():
  j=json.loads((r/nt).read_text('utf8'));print([k['id'] for k in j['features']]);print(list(j['features'][0]['assets'].keys())[:5])
urls={f'{x}-{y}.tif':asset(2025,x,y) for x in range(2640,2647) for y in range(1156,1162)}
urls.update({'rock.json':'https://api.polyhaven.com/files/rock_face_03','rocktypes.json':'https://api.polyhaven.com/assets?t=textures&c=rock','swiss.json':base+'api/stac/v0.9/collections/ch.swisstopo.swissalti3d','rocktest.jpg':'https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/rock_face_03/rock_face_03_diff_2k.jpg'})
with fut.ThreadPoolExecutor(6) as ex:list(ex.map(get,urls.items()))
