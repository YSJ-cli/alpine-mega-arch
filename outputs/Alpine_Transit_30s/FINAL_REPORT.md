# 雪线巨拱 · 电影质感审片与资产规范化报告

## 最终状态

最终交付版本为 MX_assets_r16.blend。包含 30 秒进港运镜、混凝土与钢构混合材质、Atlas/Pika/Tern/Hauler/B07 资产细化、风雪与尘粒动画、LOD1、Atlas 高低模法线烘焙、CC0 PBR 贴图和最终 Cycles 交付配置。

最终全景图为 final_delivery_f0666.jpg。

## 完成的五轮主修正

1. 主塔、巨拱、中心平台、四向桥网和 B07 完成混凝土与金属混合材质。
2. 修正塔脚与中心平台接触，加入承台、承压翼、滑移支座、伸缩缝、斜撑和排水槽。
3. 细化 Atlas、Pika、Tern、Hauler 和 B07 的机体、发动机、进气环、舱口、轮组、履带、灯具和湿雪表面。
4. 建立分层雪粒、雪晶、尘粒和下洗雾，统一风向和动画漂移。
5. 修复 Atlas 细节层级、起落架承力路径、轮胎接触、粗糙度变化和切线法线接线。

## 后续十轮审片修正

完成了 PBR 贴图接入、LOD1、灯光变化、拉索夹具、迎风积霜、景深、体积云密度调整、最终交付参数和资源审计。

## 资产规范化

Atlas 主壳、座舱、背脊、Pika avionics、Tern hull 和 sensor hood 保留 Subdivision。Atlas 进气 bellmouth 增加 Bevel 和 Weighted Normal。建立 6 个隐藏 LOD1 对象。Atlas 高低模烘焙完成，Atlas_Normal_Bake 为 1024×1024 切线空间法线图。Atlas 主壳拥有 Atlas_Bake UV 层。

## CC0 贴图来源

Metal 064 https://ambientcg.com/a/Metal064

Concrete 049 https://ambientcg.com/a/Concrete049

许可 https://ambientcg.com/license

两套资源均按 CC0 1.0 使用，贴图已打包进 Blend。颜色贴图为 sRGB，粗糙度、金属度、位移和法线贴图为 Non-Color。

## 最终渲染设置

Blender 5.3.1，Cycles，RTX 4070 Laptop GPU，OptiX Denoising，192 samples，最大光线弹射 14，体积弹射 5，Volume Step Rate 1.25，Motion Blur 开启，Shutter 0.28，1920×1080，AgX，AgX - Medium High Contrast。17 个体积数据块已打包。

## 验收结论

巨拱、主塔、索网和中心平台关系清晰。主塔混凝土和金属叠层降低了塑料感。夕照暖光、深钴蓝冷光、红色信标和蓝白尾焰保持平衡。Atlas 细节随根节点运动，轮组和支柱在停泊帧中形成明确接触关系。近景金属拥有粗糙度、锈蚀、磨损、法线和贴图层次。

## 已知限制

本轮完成了代表帧和工程化审片，480 帧完整终版电影没有全部渲完。LOD1 已建立并隐藏，离线电影仍使用高模。最终文件应使用 Blender 5.3.1 打开。

## 最终文件

MX_assets_r16.blend

final_delivery_f0666.jpg

final_qa.json

MX_assets_r14.json



第十五轮补充

- 修正 Atlas 起落架局部坐标，确保油压支柱和扭力连杆在 422、548、666 帧都随机体移动。
- M05 停泊近景验证上端连接机身，下端连接轮轴，轮胎与甲板保持小间隙。
- 第十五轮文件为 MX_assets_r16.blend。

第十五轮补充

- 修正 Atlas 起落架局部坐标，确保油压支柱和扭力连杆在 422、548、666 帧都随机体移动。
- M05 停泊近景验证上端连接机身，下端连接轮轴，轮胎与甲板保持小间隙。
- 第十五轮文件为 MX_assets_r16.blend。

第十六轮补充

- 降低 Atlas 主蒙皮的宽面镜面反光，保留发动机环和边缘高光。
- 渲染了六张 1024×576 多角度验收图，包含前哨、桥面、主塔、Atlas、B07 和全景。
- 角度图收录在 angles_r16 目录。
