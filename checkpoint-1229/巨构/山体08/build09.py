import bpy,runpy,numpy as np,json,sys,os,hashlib
from pathlib import Path
r=Path(__file__).parent;s=bpy.context.scene
path=r/'雪线巨拱_联合09_高低雪线.blend';name='09 / 西侧低脊 · 薄雪与裸岩'
assert not path.exists() and name not in s.objects
mod=runpy.run_path(str(r/'detail.py'));src=mod['src'];fn=src['geom'];fn.__globals__['r']=r
ob=s.objects[mod['NEAR']];arr=np.load(r/'high09.npy');a=ob.data.attributes['S02_snow'];orig=np.empty(len(a.data),'f');a.data.foreach_get('value',orig);assert np.array_equal(orig,np.load(r/'near_data.npz')['snow'].ravel());a.data.foreach_set('value',arr.ravel());ob.data.update()
mat=ob.active_material.copy();mat.name='09 / 谷口片麻岩 · 风积薄雪';ns=mat.node_tree.nodes
find=lambda x:next(n for n in ns if n.label.startswith(x))
find('暗部反照率下限').inputs[2].default_value=(.11,.124,.145,1.);find('局部岩缝').inputs[0].default_value=.36;find('雪面对天光').inputs[1].default_value=.032;find('雪面对天光').inputs[2].default_value=.079
find('留雪量').inputs['From Min'].default_value=.82;find('留雪量').inputs['From Max'].default_value=1.16
find('08B / 雪壳').inputs[2].default_value=(1.22,1.16,1.10,1);assert runpy.run_path(str(r/'art.py'))['verify'](mat)==2
low=fn(name,'low09',mat);s.collection.objects.link(low);low['镜头内设置']='世界坐标西侧山谷。保留原云层，岩脊起伏来自叠加的实测高程差。03 与 13 可见。';low['来源']='© swisstopo swissALTI3D 2025 + 用户岩壁与硬雪原图 + Poly Haven'
for f,show in [(1,False),(240,False),(241,True),(600,True),(601,False),(1632,False),(1633,True),(2082,True),(2083,False)]:
 for field in ['hide_viewport','hide_render']:
  setattr(low,field,not show);low.keyframe_insert(data_path=field,frame=f,group='西侧飞行地形')
for la in low.animation_data.action.layers:
 for st in la.strips:
  for cb in st.channelbags:
   for fc in cb.fcurves:
    for k in fc.keyframe_points:k.interpolation='CONSTANT'
s['联合09']='第313帧低脊穿云。前坡积雪按海拔、坡度和岩沟逐渐加厚。保留原光、风、相机和云。';mod['check']();s.frame_set(313);assert not low.hide_render and not low.hide_viewport;bpy.context.preferences.filepaths.save_version=0
assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=True);print('SAVED09',path.stat().st_size,flush=True)
