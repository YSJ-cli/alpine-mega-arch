import bpy as b,sys, math,json
from pathlib import Path
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).parent))
from model import *
from water import water
d=b.data;s=b.context.scene
assert Path(d.filepath).name=='雪线巨拱_贴壁横风V4.blend'
assert len(d.scenes)==1 and s.frame_current==752
camera=s.camera.name
markers=[(m.name,m.frame,m.camera.name if m.camera else '')for m in s.timeline_markers]
v4=d.collections['SL_AIR_04 | 横风 · 沿壁飞雪']
v4.hide_viewport=v4.hide_render=True
cams=d.collections['SL_AIR_04 · 试片机位']
cams.name='SL05 · 十二处试片机位'
for o in cams.objects:o.name=o.name.replace('V4.','V5.')
for i,(k,st,num,name) in enumerate(shots[7:],8):
 info=shot(k)
 label='V5.%02d · '%i+name
 cam=d.objects.new(label,d.cameras.new(label));cams.objects.link(cam)
 cam.matrix_world=Matrix(info['matrix']);cam.data.lens=info['lens'];cam.data.sensor_width=36
 cam.data.clip_end=60000.;cam.data.clip_start=.3;cam.data.display_size=.32 if k in ('explorer','camp','convoy') else 6
with d.libraries.load(str(DST/kit),link=False) as (a,z):z.collections=[root]
layer=z.collections[0];s.collection.children.link(layer)
assert len(layer.all_objects)==len(items)
water(s,off=True)
s.cycles.volume_biased=True
s.cycles.volume_step_rate=.75
s.cycles.volume_max_steps=max(384,s.cycles.volume_max_steps)
s['V5 · 全景雪雾']='SL_AIR_05 已启用。原 SL_AIR_04 与 SL_AIR_01 已关闭。集合中 11 个区域可分开显隐。水面试镜默认关闭。'
assert s.camera.name==camera and [(m.name,m.frame,m.camera.name if m.camera else '')for m in s.timeline_markers]==markers
b.context.view_layer.update()
intro=d.texts.new('00 雪雾 V5 · 查阅')
intro.write("""《雪线巨拱》全景雪雾 V5   /   30 fps
从独立横风 V4 制作，保留原分镜、车队动画、灯光、雪粒、环境体积及合片 06 横风校正。
集合 SL_AIR_05 含 11 个分区。V3 和 V4 层已隐藏。视口为雾域外框，实际形态请用 Cycles。
材质 SL05 · 雪雾 | 三维消光 中打开节点组「横风积分与总控」。默认密度 0.50，原有沿程速度为 6 倍，阵风强度 1。
共享材质读取每个雾域的路径、风速与涡纹初相位。贴地飞雪既有窄范围的脚边掠流，也有远处横风吹开的片状雾。
沿用原场景云海。在约 −405 m 水位处另放了一块独立试镜水面，默认不显示。启用该集合的视口和渲染开关可查看第八个机位。
试片机位独立于正片时间标记，原正片机位未改。参考视频固定底图，车队为 752 帧位置。影片只用于气流审看。
""")
b.context.preferences.filepaths.save_version=0
print('saving',len(d.objects),len(d.images),len(d.volumes),flush=True)
b.ops.wm.save_as_mainfile(filepath=str(DST/full),compress=True,relative_remap=True)
print('saved', (DST/full).stat().st_size,flush=True)
