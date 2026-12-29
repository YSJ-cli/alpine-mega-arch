import bpy as b,math,json,sys,importlib.util
from pathlib import Path
from mathutils import Matrix
P=Path(__file__).resolve().parent
dest=Path('D:/巨构查阅/贴壁气流-V4-5857916')
dest.mkdir(exist_ok=True)
s=b.context.scene;D=b.data
V3='SL_AIR_01 | 贴壁流雾';V4='SL_AIR_04 | 横风 · 沿壁飞雪'
assert V4 not in D.collections
assert V3 in D.collections
assert Path(D.filepath).name=='雪线巨拱_贴壁气流01.blend'
ref=P.parent/'合片06'/'wind'
current=json.loads((ref/'axis.json').read_text('utf-8-sig'));assert current['axis']==json.loads((P/'axis.json').read_text('utf-8-sig'))['axis']
# Apply the specialist's vetted directional changes only to the independent V4 copy.
spec=importlib.util.spec_from_file_location('wind06',ref/'patch.py')
wind=importlib.util.module_from_spec(spec);spec.loader.exec_module(wind)
report=wind.apply(s)
(P/'wind-applied.json').write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding='utf8')
print('aligned',len(report['changed']),'unchanged',report['skipped'],flush=True)
old=D.collections[V3];old.hide_render=True;old.hide_viewport=True
with D.libraries.load(str(P/'雪线巨拱_横风V4_可追加.blend'),link=False) as (a,z):
 assert V4 in a.collections
 z.collections=[V4]
new=z.collections[0];s.collection.children.link(new)
assert len(new.all_objects)==69
s.cycles.transparent_max_bounces=max(128,s.cycles.transparent_max_bounces)
if hasattr(s.cycles,'transparent_min_bounces'):s.cycles.transparent_min_bounces=64
s['V4 · 贴壁横风']='独立工作副本。SL_AIR_04 已开，原 21 域已隐藏。风向对照合片06。总控在阵风积分与沿壁输运节点组。'
s['V4 · 来源']='5857916 · 贴壁气流01'
# Static review angles: selection via Numpad 0 and Ctrl+Numpad 0, not bound to the storyboard markers.
shots={'arch':'斜掠拱肋','waist':'双侧分流','flank':'侧看塔腰','crown':'塔冠与檐下','table':'承台','cross':'横风俯看','wide':'全桥'}
cc=D.collections.new('SL_AIR_04 · 试片机位');s.collection.children.link(cc)
for j,(k,name) in enumerate(shots.items()):
 data=json.loads((P/(k+'.json')).read_text())
 label='V4.%02d · '%(j+1)+name
 cam=D.objects.new(label,D.cameras.new(label));cc.objects.link(cam)
 cam.matrix_world=Matrix(data['matrix']);cam.data.lens=data['lens'];cam.data.sensor_width=36;cam.data.clip_end=60000.;cam.data.clip_start=.3
 cam.data.display_size=6
assert s.frame_current==752 and s.camera.name=='S04 | 拍摄机位'
b.context.view_layer.update()
info=D.texts.new('00 贴壁横风 V4 · 查阅')
info.write('''雪线巨拱 · 横风 V4
独立工程，未并入正片。752 帧保留原镜头。原气流 SL_AIR_01 及 21 个体积域在本副本内关闭，避免叠加。
SL_AIR_04 四个子集合可以单独开关。机位集合里的 7 个固定机位仅供试片，原有分镜绑定未动。
选中任一气流物体，进入几何节点编辑器。节点组最左侧的蓝色数值为总控。基准风向 −75°，速度 6，浓度 1，紊流 1，阵风 1。
与合片06采用同一风轴及 R2 阵风时钟，速度为可见雪丝的动画倍率。材质使用透明散射叠加，Cycles 透明反弹上限设为 128。
查阅时请用渲染预览。实体视图中的线框是雪丝载体，无法显示相位与透明度。播放建议先看随附的 30 fps 视频。
本工程沿用交接快照中的原始背景雪场。新风向只作用于贴壁流与可核对的静态横风体积、接触雾，未另行安装正片世界雪场。
''')
b.context.preferences.filepaths.save_version=0
outfile=dest/'雪线巨拱_贴壁横风V4.blend'
print('save',outfile,flush=True)
b.ops.wm.save_as_mainfile(filepath=str(outfile),compress=True,relative_remap=True)
print('saved',outfile.stat().st_size,len(D.objects),flush=True)
