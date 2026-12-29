from pathlib import Path
import bpy
r=Path(__file__).parent
for k in ['rock','snow']:
 p=r/f'artist_{k}.webp';img=bpy.data.images.load(str(p));print(img.name,list(img.size),img.colorspace_settings.name);img.pack();print('PACKED',img.packed_file.size)

