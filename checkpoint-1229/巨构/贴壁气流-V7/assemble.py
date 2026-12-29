import bpy as b,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from model import *
s=b.context.scene;d=b.data
assert Path(d.filepath).name=='雪线巨拱_贴壁雪雾V5.blend'
assert s.frame_current==752 and len(d.scenes)==1
def scene_info():
 return dict(camera=s.camera.name,markers=[(m.name,m.frame,m.camera.name if m.camera else '') for m in s.timeline_markers],
             lights=sorted([o.name for o in d.lights]),actions=sorted([a.name for a in d.actions]),render=[s.render.resolution_x,s.render.resolution_y,s.render.fps],
             actors={n:[list(r) for r in d.objects[n].matrix_world] for n in ['SL 313 / 02_Salvage.Root','Explorer | 1.75 m | +Y','EXPLORER-07.Root','SALVAGE-04.Root']})
saved=scene_info()
(P/'scene-v5.json').write_text(json.dumps(saved,ensure_ascii=False,indent=1),encoding='utf8')
prev=d.collections['SL_AIR_05 | 横风 · 贴壁雪雾']
prev.hide_viewport=prev.hide_render=True
cams=d.collections['SL05 · 十二处试片机位']
cams.name='SL07 · 十二处试片机位'
for ob in cams.objects:ob.name=ob.name.replace('V5.','V7.')
with d.libraries.load(str(DST/kit),link=False) as (a,z):z.collections=[root]
layer=z.collections[0]
s.collection.children.link(layer)
assert len(layer.all_objects)==len(items)
s.cycles.volume_biased=True
s.cycles.volume_step_rate=.75
s.cycles.volume_max_steps=max(384,s.cycles.volume_max_steps)
if 'V5 · 全景雪雾' in s:del s['V5 · 全景雪雾']
s['V7 · 雪雾']='当前启用 SL_AIR_07。SL_AIR_05、04、01 关闭。15 个分区可单独显隐。'
b.context.view_layer.update()
assert saved==scene_info()
if d.texts.get('00 雪雾 V5 · 查阅'):d.texts['00 雪雾 V5 · 查阅'].name='旧版 V5 · 查阅（已停用）'
intro=d.texts.new('00 雪雾 V7 · 查阅')
intro.write("""《雪线巨拱》雪雾 V7    /    30 fps
这是 V5 的独立另存副本。正片相机、13 个时间线标记、灯光、车辆人物动画与背景雪保持原设。
当前开启 SL_AIR_07 | 横风 · 贴壁雪雾，共 15 个分区。旧的 V5、V4 与 V3 集合均已关闭。
控制节点在材质「SL07 · 雪雾 | 三维消光」的「横风积分与总控」，密度 0.50、输运 6、横风 75°。
沿用 V6B 的 287 个雾域及其路径。雾带分为六档宽窄，每股雾的属性记录宽度档、sl_width、sl_height。塔腰留 7 股，塔冠留 6 股。8 股仍在外移位置。桥间散雾和横风散片分开开关。近景保留只在营地及车道附近生效。
近景保护按相机位置平滑恢复营地周围与车道近景中的 V5 雾层。该节点不依赖启动脚本。
试片机位另置于 SL07 · 十二处试片机位。参考试片只让雾运动，底图固定于 752 帧。
试镜水面沿用 SL05 的独立开关，默认关闭。原背景雪和体积在本工程中保留。
视口的雾域线框仅代表体积边界。请使用 Cycles 有偏光线步进查看实际雾层。
""")
s.render.resolution_x=1600;s.render.resolution_y=900;s.render.resolution_percentage=100
s.render.filepath='//V7_render/frame_'
b.context.preferences.filepaths.save_version=0
print('saving',len(d.objects),len(d.images),len(d.volumes),saved['render'],flush=True)
b.ops.wm.save_as_mainfile(filepath=str(DST/full),compress=True,relative_remap=True)
print('saved', (DST/full).stat().st_size,flush=True)

