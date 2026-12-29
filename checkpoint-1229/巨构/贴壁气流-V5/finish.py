from model import *
import hashlib,subprocess as sp, shutil
from PIL import Image
pre=read(P/'reopen-full.json');other=read(P/'reopen-kit.json')
assert pre['checksum']==other['checksum']
data=read(P/'check.json');ratio=data['overall']['ratio'][0]
assert abs(ratio-.5)<.005
entries=[]
for f in sorted(DST.rglob('*')):
 if not f.is_file() or f.suffix not in ('.mp4','.jpg','.blend'):continue
 row={'path':f.relative_to(DST).as_posix(),'bytes':f.stat().st_size}
 if f.suffix=='.mp4':
  item=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,r_frame_rate,duration,nb_frames','-of','json',str(f)]))['streams'][0]
  assert item['r_frame_rate']=='30/1'
  if f.parent.name=='分镜':
   idx=int(f.name[:2])-1
   assert int(item['nb_frames'])==shots[idx][2]
  if '动态对比' in f.name:assert int(item['nb_frames'])==450
  row.update(item)
 if f.suffix=='.jpg':Image.open(f).verify()
 entries.append(row)
assert len(entries)==20,len(entries)
(DST/'文件清单.json').write_text(json.dumps(entries,ensure_ascii=False,indent=1),encoding='utf8')
print('files checked',len(entries))
doc="""# 雪线巨拱 · 全景雪雾 V5

[新增五镜](雪雾V5_新增五镜.mp4)　[十二镜](雪线巨拱_全景雪雾V5_十二镜.mp4)　[左右对照](雪雾V5_同帧动态对比.mp4)　[近景图](雪雾V5_近景与环境.jpg)　[同帧图](雪雾V5_同帧对比.jpg)

## 这一版的要求

保持 V4 的风速、横风方向和阵风节奏。密度按后续指令调到 V4 的 50%。去掉发丝般的窄条，在桥体、低空、山脊、山谷、车旁、探险者附近随机分布雪雾。桥体 48 处风口。其他区域另有 135 处，按区域与高度错开。11 个区域各自的水平平均朝向与桥纵轴的夹角均为 75°。每处实际形态随时间变化。

## 观看顺序

十二镜共 56 秒，1600 × 900，30 fps。前五镜共 21.5 秒，后七镜与 V4 原顺序及帧号对应。单镜在「分镜」文件夹，编号与 Blender 固定机位一致。15 秒动态对照按塔腰、拱肋、塔冠排列，两侧为同帧同位置的局部裁切。

| 十二镜起点（秒） | 机位 | 内容 | 气流帧 |
| --- | --- | --- | --- |
"""
elapsed=0
for i in [11,10,9,7,8,0,1,2,3,4,5,6]:
 k,st,num,name=shots[i]
 doc+=f'| {elapsed/30:g} | {i+1:02d} | {name} | {st}–{st+num-1} |\n'
 elapsed+=num
doc+="""
试片用原场景的 Cycles 固定底图和深度，逐帧积分三维雾量再合成，另有远处空气透视。场景和车队底图固定在第 752 帧，只有雪雾在运动。关闭了原主背景体积和密集近镜雪花，以便单独看风。人物附近的气流保持原速，近景掠过很快。底图深度按相机前向距离换算为视线距离，修正 V4 边缘遮挡偏差。

## 工程

- [完整场景](雪线巨拱_贴壁雪雾V5.blend) 是独立 V4 的另存副本。保留分镜 13 个标记、原相机绑定、灯光、车队与环境雪场。V3、V4 贴壁层隐藏，SL_AIR_05 启用。未并入正片或改动其他分支。
- [可追加组件](雪线巨拱_雪雾V5_可追加.blend) 里选择 Collection 下的「SL_AIR_05 | 横风 · 贴壁雪雾」。使用 30 fps，Cycles 体积设置选有偏光线步进，步长倍率 0.75，最大步数建议至少 384。原有气流另行关闭以免叠加。纹理与路径表已内嵌，无需外部缓存或启动脚本。
- 单独的 11 个分区可切换。每块封闭雾域都使用材质「SL05 · 雪雾 | 三维消光」。材质节点组「SL05 · 横风积分与总控」提供密度、速度、阵风、环境风速和卷吸调节。实体视图里只显示雾域线框。以 Cycles 渲染查看。
- 原景桥下是云海。新增低空水雾已启用，完整场景另含「SL05 · 水面试镜底板（独立开关）」。水面本身默认关闭，试片的水面与山谷角度启用了水面。需要复现时，在完整场景启用该集合的视口与渲染开关。试镜水面为带波纹的静态表面。追加气流不带水面模型。
- 车队区域的风口位于世界空间，横扫两条车道。营地按两辆车及人物的世界坐标、实测雪面高度布置。原场景车队动画未改动。装入其他场景时需要保持相同坐标系。
- 雪雾以连续弧长、三维卷吸纹理、消光及冷色补光近似，未求解全场流体。风轴沿世界 (0.258819, −0.965926, 0)，速度总控为 6，环境风速为 31 m/s，阵风峰值 46 m/s，6 秒内峰值时刻保持 0.85、2.25、3.75、5.15 秒。桥体沿用对应风口的原输运基速。

## 核验记录

以 V4 七个固定机位各取 713、752、800 帧，对比全幅雪雾蒙版。21 张的平均不透明度从 5.317% 降至 2.653%，比例 49.89%。局部浓淡随阵风波动。此项只衡量气流层，独立于环境雪和光线。
Blender 5.3.1 关闭脚本自动运行重开两个工程。183 个雾域参数及内嵌纹理指纹一致，无外链库或缺失文件。完整场景含 218 张打包图像与 17 份打包体积。Cycles 独立雾层在塔腰 752、765 帧，探险者 87 帧，水面 760 帧，与试片同条件下的遮罩相关系数均大于 0.99。十二镜 1,680 帧、新增五镜 645 帧、原七镜 1,035 帧，逐帧解码通过，无重复帧。

制作与校验脚本位于本机「巨构/贴壁气流-V5」。该目录的 check.json、native-compare.log、reopen-full.json、reopen-kit.json、decode.json 与 unchanged.txt 记录了核验结果。V4 原工程及可追加组件的 SHA-256 复查相同。
"""
for folder in [P,DST]:(folder/'气流查阅断点-V5.md').write_text(doc,encoding='utf8')
print('ok',elapsed/30)

