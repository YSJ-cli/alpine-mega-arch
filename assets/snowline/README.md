# 雪线巨拱 · 交互机库

[打开机库](index.html)　·　[Blender 总览](Snowline_Catalog.blend)　·　[分场景数据](scenes.json)　·　[贴图检查](materials/贴图检查.html)

请先按[取回步骤](#仅取回本套资产)下载完整目录，再用近期版本的 Chrome 或 Edge 打开 **index.html**。整套文件可离线使用，移动时保留目录结构。立体展台使用 WebGL 2，设备不支持时自动打开影像审片。

## 浏览和操作

- 底栏有 10 组资产，带立方体标记的组可切换到立体展台。7 个可旋转模型包括 Atlas B、F-22、两辆履带车和 Kestrel、Tern、Pika 三架白模机。履带双车和飞行器白模可以直接点型号切换。其余资产可在影像审片里浏览。
- 拖动或单指滑动旋转，滚轮或双指捏合缩放。双击画布或按 R 复位。右侧工具依次控制自动环绕、夜灯、线框、复位及沉浸查看。点 Atlas 的圆点可聚焦探照灯、涵道风扇或尾部示廓灯，再点「看特写」对照渲染图。
- 审片模式包含 61 张图片（含一张动图）和 2 段无声视频。点图进入沉浸查看，左右滑动切换图片。按 F 进入或退出沉浸查看，Esc 返回。
- 按 / 搜索，数字键 1 至 9 和 0 对应前十组。左右方向键在展台切换组，在审片中切换画面。Shift 配合方向键可以跨组。
- 实时模型由原工程提取，使用简化材质与专用灯光。造型、视角和交互可在展台检查。颜色、反射、风动与动画请对照原始影像和 Blender 工程。立体展台里的夜灯调整展示环境，原有灯具动画保留在源工程。

## 换图与调整样式

1. 同路径换图时覆盖相应的预览副本，保留原稿，刷新页面。建议单张图片小于 1,000,000 字节。只更换预览不会修改 Blender 内嵌贴图或展台网格。
2. 增删机位或调整顺序时编辑 [assets.js](assets.js) 的对应组。每条 slides 记录使用 label 和 src，动图与视频可加 poster。路径相对 index.html，使用正斜线。留空数组时会显示「画面待更新」。
3. 封面默认取第一条预览，可用组内 cover 单独指定。下载、说明及对照页面记录在 links。热点用 pins 内的 slide 匹配预览名称，改名时请同步更新。
4. [界面样式](viewer/hangar.css) 管理颜色、字体与布局，[浏览逻辑](viewer/gallery.js) 管理搜索、审片与交互，均可直接编辑。只改图片、文字或样式时可跳过构建。
5. [三维源码](viewer/src/stage.js) 和 [灯光与地台](viewer/src/environment.js) 位于 viewer/src。修改后在该目录执行一次 npm install，再执行 npm run build。运行成品无需安装依赖。使用的 Three.js 许可见 [许可文件](viewer/three-LICENSE.txt)。
6. Windows 下使用的网格导出脚本为 [pack.py](viewer/src/pack.py)。只有在模型更新并需要重做实时代理时才运行。例如在机库根目录运行下面的命令会覆盖 Atlas 的网页预览，先备份已有预览。

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P viewer/src/pack.py -- atlas
```

## 使用原始工程

打开 **Snowline_Catalog.blend** 后在右上角场景列表切换机位。总览通过相对路径关联源文件，移动时请保留整个机库文件夹。修改模型、灯光或动画请打开表中的独立工程。总览默认实体模式，按 Z 选择「渲染」查看材质、折射和灯光。

本次归档包含 **16 项独立 3D 资产**，其中有 5 款飞行器、1 套驾驶舱、6 辆车、1 名人物和 3 组桥体结构。另附两辑片名字卡和十张共用材质底图。

| [Atlas B](atlas/Atlas_B_雪线夜航.blend) | [F-22 整机](f22/MX_f22_raptor_pbr.blend) | [独立驾驶舱](f22/D_磨砂座舱与凸透镜.blend) |
|---|---|---|
| ![夜航](atlas/C1_雪线夜航.jpg) | ![整机](f22/MX-22.jpg) | ![D1](f22/D_座舱全景.jpg) |
| [履带双车](tracked/Tracked_Pair_PBR.blend) | [轮式车队](convoy/Snowline_Surface.blend) | [极地探险者 V06](explorer/S01_Explorer_Storm_V06.blend) |
| ![履带双车](tracked/预览/Pair.jpg) | ![轮式车队](convoy/预览/车队总览.jpg) | ![探险者](explorer/01_Back.jpg) |

## 独立资产清单

以可以分开使用的车型、机型、座舱、角色和环境样段为单位。灯光版本、检视场景、白模副本、单车导出和同一车型的重复实例各自归入原资产。

| 序号 | 资产 | 工程与版本 | 取用位置或控制方式 |
|---|---|---|---|
| 01 | Atlas B 双涵道重型运输机 | [AX 218 夜航](atlas/Atlas_B_雪线夜航.blend) | R21.2 / Atlas Variant B，根对象 Atlas_Clay_B。双探照灯、翼尖灯和尾灯随动 |
| 02 | F-22 猛禽整机 | [原库 PBR 外观](f22/MX_f22_raptor_pbr.blend) | F22 / Raptor PBR，根对象 F22_Raptor_Root。第 1 至 5 帧为五个机位 |
| 03 | F-22 独立驾驶舱 | [D 版磨砂座舱与凸透镜](f22/D_磨砂座舱与凸透镜.blend) | D1 用于座舱镜头，D2 仅用于[折射检视](f22/D_凸透镜切换对照.gif) |
| 04 | SALVAGE-04 重型履带吊车 | [涂装 V02](tracked/Tracked_Pair_PBR.blend) · [单车 GLB](tracked/GLB/SALVAGE-04.glb) | SALVAGE-04.Root，工程黄、吊臂、吊钩和工作灯 |
| 05 | EXPLORER-07 极地履带探测车 | [涂装 V02](tracked/Tracked_Pair_PBR.blend) · [单车 GLB](tracked/GLB/EXPLORER-07.glb) | EXPLORER-07.Root，雪地迷彩、积碳和霜层 |
| 06 | 守望 SURV-08 | [车队 V03](convoy/Snowline_Surface.blend) · [V01 白模 GLB](convoy/White_V01/GLB/01_Surv.glb) | 01_Surv.Root |
| 07 | 开路 SALVAGE-03 | [车队 V03](convoy/Snowline_Surface.blend) · [V01 白模 GLB](convoy/White_V01/GLB/02_Salvage.glb) | 02_Salvage.Root |
| 08 | 极昼 ARCTIC-08 | [车队 V03](convoy/Snowline_Surface.blend) · [V01 白模 GLB](convoy/White_V01/GLB/03_Arctic.glb) | 03_Arctic.Root |
| 09 | 重载 TANKER-09 罐车 | [车队 V03](convoy/Snowline_Surface.blend) · [V01 白模 GLB](convoy/White_V01/GLB/04_Tanker.glb) | 04_Tanker.Root |
| 10 | S01 极地探险者 | [装备风动 V06](explorer/S01_Explorer_Storm_V06.blend) | S01_EXPLORER_STORM_V06，1.75 米，局部 +Y 朝前。围巾、天线、攀登绳、织带、衣摆共用 0–6 倍风速 |
| 11 | Kestrel 双发穿梭机 | [原库白模](studies/Kestrel_clay.blend) | Courier flight，根对象 Kestrel.0 |
| 12 | Tern 长翼测绘机 | [原库白模](studies/Tern_clay.blend) | 14 / Tern，根对象 Tern |
| 13 | Pika 四旋翼检修机 | [原库白模](studies/Pika_clay.blend) | 14 / Pika，根对象 Pika |
| 14 | 西跨路面、护栏与吊索 | [26 米近景样段](bridge/01_桥面护栏与吊索.blend) | BR / 西跨失修样段 26m，含湿黑车辙、路肩积雪、下锚座、上夹座 |
| 15 | 十字口四向洞壁 | [东西南北洞壁](bridge/02_十字口四向墙体.blend) | TW / 十字口 · 四向洞壁，保留主场景世界坐标 |
| 16 | 塔脚包边与主索支承 | [第 752 帧静态对位版](bridge/03_鸟瞰包边与主索支承.blend) | 追加 AV 新增集合。塔和道路的静态副本用于定位 |

## 接入镜头时

- **驾驶舱**单独保存机体姿态、双握把、手套和绿色仪表。通过「文件 → 追加 → Scene」读取完整 D1 可保留场景根层的对象。只追加 COCKPIT 集合会遗漏部分对象。D2 的桥梁和标杆仅供检查凸镜。外观与座舱分别交付，合入动画前请核对坐标、帧号与父级，避免重复叠加机体运动。
- **车队**按「文件 → 追加 → Collection」取用单车，车头朝 −X，Z 向上，移动对应的 .Root。[履带双车说明](tracked/使用说明.md)含四路灯控。[轮式车说明](convoy/使用说明.md)含雪量、雨刷、驾驶员、车灯和风向联动。轮式车的四个 GLB 为早期白模，V03 薄雪效果和动作在 Blender 工程内。
- **履带车贴图**已同时内嵌到工程和两份 GLB。在 tracked 目录执行 `python extract_textures.py` 可无损还原 12 张 4096 × 4096 原图。工具会保留本地修改。
- **人物**见[风动和材质说明](explorer/使用说明.md)、[6 倍整身动作](explorer/S01_Storm_V06_6x.mp4)和[背包装备近景](explorer/S01_Gear_V06_6x.mp4)。B02 为防撕裂布，B03 为羊毛。按目标镜头调整风动起始帧和倍率。
- **桥体**见[21 机位审片](bridge/雪线巨拱_资产审片.html)、[追加与替换说明](bridge/资产说明.md)和[原墙替换清单](bridge/墙体同名替换清单.json)。整桥仍保留原路网。26 米路面精修样段需要按实际机位复用，吊索接点须重新对位。三份工程均未写回主场景。
- **飞行器**可看 [Atlas 涂装与灯光对照](atlas/Atlas_灯光与涂装.html) 和[早期四机方案](studies/Flight_studies.jpg)。原库 Atlas 与 F-22 白模仍在原仓库，沿用各自的机型编号。

## 共用材质

十张基础色贴图按材质编号整理。轮式货车请从上方车队工程分车取用，贴图可按需单独加载。

[材质总览](materials/十张总览.jpg)　[来图检测](materials/来图检测.csv)

| 共用底图 | 材质 | 共用底图 | 材质 |
|---|---|---|---|
| [A01](materials/材质用图/A01_BaseColor.jpg) | 热浸镀锌钢 | [A06](materials/材质用图/A06_BaseColor.jpg) | 硫化橡胶 |
| [A02](materials/材质用图/A02_BaseColor.jpg) | 轻氧化轧制钢板 | [B01](materials/材质用图/B01_BaseColor.jpg) | 玄武岩骨料路面 |
| [A03](materials/材质用图/A03_BaseColor.jpg) | 发黑铸钢 | [B02](materials/材质用图/B02_BaseColor.jpg) | 防撕裂面料 |
| [A04](materials/材质用图/A04_BaseColor.jpg) | 机加工缎面钢 | [B03](materials/材质用图/B03_BaseColor.jpg) | 粗纺羊毛围巾 |
| [A05](materials/材质用图/A05_BaseColor.jpg) | 半哑光工业面漆 | [B04](materials/材质用图/B04_BaseColor.jpg) | 灰色片麻岩 |

Atlas 专用 [D01 底漆](atlas/贴图回传/D01_2K.jpg) 和 [D02 流痕](atlas/贴图回传/D02_2K.jpg)、座舱 [C01](f22/贴图回传/C01.png) 和 [C02](f22/贴图回传/C02.png)、桥体 [C01 掉漆钢板](bridge/材质用图/C01_BaseColor.jpg)、[C02 旧雪](bridge/材质用图/C02_BaseColor.jpg) 和 [C03 冻融混凝土](bridge/材质用图/C03_BaseColor.jpg) 归入各自目录。两组 C 编号分别属于座舱和桥体。驾驶员、手套、仪表、车灯、雨刷、吊臂等附属件随相应模型保存。

## 片名字卡与字体

[字卡 V01](titles/V01/00_字卡试排.html)包含钢拱、宋体、黑体。[字卡 V02](titles/V02/00_字卡试排.html)包含极昼、重载、风痕。两辑均附场景样张、透明 4K 图层、转曲 SVG 与可用字体。[V01 字体说明](titles/V01/04_字体/使用与许可.txt)与[V02 字体说明](titles/V02/04_字体/使用说明.txt)注明自绘字形、字库范围和第三方 SIL OFL 字体。试排画面供本项目预览。正式剪辑请参考[V02 的位置与时序说明](titles/V02/排版与剪辑说明.md)。

## 主工程与镜头制作

03 镜驾驶舱接入、外舱盖与撞雪倒流、全场风雪、灯光、远山、分镜和音乐由各制作任务另行管理。本分支收录可独立复用的模型、材质和字卡。F-22 座舱采用独立 D 版交付，03 镜成图和待验收的后续机位不纳入模型版本。分镜画面仅用作字卡试排底图，资产动作预览为无声视频。

## 仅取回本套资产

安装 Git LFS 后在空目录执行以下命令。稀疏检出可以跳过历史成片与主场景。

```sh
git lfs install
git clone --branch assets/snowline-art-20261228 --single-branch --depth 1 --filter=blob:none --sparse https://github.com/YSJ-cli/alpine-mega-arch.git SnowlineArt
cd SnowlineArt
git -c filter.lfs.smudge= -c filter.lfs.process= -c filter.lfs.required=false sparse-checkout set assets/snowline
git lfs pull --include="assets/snowline/**" --exclude=""
cd assets/snowline
```

双击 **index.html** 进入机库。在本目录运行 `python verify.py` 检查清单与文件内容。自行换图或修改样式后，校验会列出改动的文件。已安装 Blender 命令行的环境可运行 `blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P check_catalog.py`，核对源工程、场景、对象、相机和打包贴图。

总览在 Blender 5.2.4 LTS 制作。原库部分飞行器由较新的 Blender 5.3 写入，5.2 打开时可能显示版本提醒。保留原始工程字节，编辑这些飞行器建议使用 5.3 或更高版本。
