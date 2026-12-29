import bpy as b,numpy as np
from pathlib import Path
s=b.context.scene
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast';s.view_settings.exposure=.08
s.render.image_settings.file_format='PNG';s.render.image_settings.color_depth='8'
N=64
grid=((np.arange(N,dtype='f')/(N-1))**3*6.)
x=np.ones((N,N,N,4),'f')
x[:,:,:,0]=grid[None,None,:];x[:,:,:,1]=grid[None,:,None];x[:,:,:,2]=grid[:,None,None]
im=b.data.images.new('V4 LUT',width=512,height=512,float_buffer=True)
im.pixels.foreach_set(x.ravel());im.update()
im.save_render(str(Path(__file__).parent/'lut.png'),scene=s)
