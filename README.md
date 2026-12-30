# 雪线巨拱 · 公司接班 R3

[接收与校验](company-r3/START-HERE.md) · [接班提示词](company-r3/PROMPT.txt) · [工作流与模型](company-r3/WORKFLOW.md) · [合并记录](company-r3/records/交付.md)

在 `me` 分支使用 `company-r3`。联合 09B 合并版 R3 已包含座舱、贴壁气流和第 11 镜灯光。先执行接收校验，不恢复渲染。下方档案中的接手和排队指令已过期。

## 历史断点 · 2026-12-29

[换机接手与文件校验](checkpoint-1229/接手.md) · [异机验收清单](checkpoint-1229/巨构/总控验收_1229/异机验收清单.md) · [监理接班说明](checkpoint-1229/supervisor/START-HERE.txt)

继承 5857916，保持停渲。请先读 [24 项未结事项](checkpoint-1229/巨构/总控验收_1229/00_未结事项.csv)，查看 [5 张优先验收图](checkpoint-1229/巨构/总控验收_1229/01_优先看片)。当前制作从 [联合 09B](checkpoint-1229/巨构/山体08/雪线巨拱_联合09B_高低雪线.blend) 第 313 帧接续，最近一张完整画面是联合 09。10A 尚无完整候选工程。V7 六档宽窄已确认，合片未完成。

---

以下为上次交接和早期工程记录。12 月 29 日续作以顶部入口为准。

# 雪线巨拱 · Alpine Mega-Arch

## 制作交接 · 13 镜

[主片 · 合并实装](outputs/雪线巨拱_四项实装/合并实装.blend) · [贴壁气流工程](outputs/雪线巨拱_贴壁气流/雪线巨拱_贴壁气流01.blend) · [可追加气流组件](outputs/雪线巨拱_贴壁气流/贴壁气流_可追加.blend)

三份工程使用 Git LFS。请按[下载说明](handoff/2026-12-28/README.md#工程文件)拉取，主片和气流实验可分别打开。

[39 张静帧审看](outputs/主片39张审看/README.md) · [贴壁气流双镜联看](outputs/雪线巨拱_贴壁气流/03_多镜头实验/雪线巨拱_贴壁流雾_双镜联看.mp4) · [公司续作说明](handoff/2026-12-28/README.md)

审看图保留 2560 × 1440 分辨率。无损 PNG 原件在制作机，分支保留原图索引。

## 早期单帧工程

Blender 5.3.1 / Cycles　·　暮色双隧　·　35 mm　·　第 440 帧

[后续精修计划](NEXT_PLAN.md)　·　[当前工程](outputs/Alpine_Afterglow_0440.blend)　·　[全景原尺寸预览](outputs/Alpine_Afterglow_0440.jpg)　·　[审图与核验记录](REPORT.md)

![暮色下横跨雪山的钢拱与中央主塔，两侧轨道延伸入山体隧道](outputs/Alpine_Afterglow_0440.jpg)

## 从这里继续

当前工作基准是 `outputs/Alpine_Afterglow_0440.blend`。中央平台已经外扩，桥下有独立的检修层，两端桥面衔接山体隧道。七个体积数据块已打包。保留第 440 帧的构图，下一次只验收一张全景，详见 [NEXT_PLAN.md](NEXT_PLAN.md)。

### 获取工程

安装 Git LFS 后执行下列命令。已有仓库访问权限的账号可直接克隆。

```sh
git lfs install
git clone https://github.com/Cl0ud-99/alpine-mega-arch.git
cd alpine-mega-arch
git lfs pull
git lfs fsck
```

用 Blender 5.3.1 打开主工程即可。时间线起止帧均为 440，按 F12 渲染当前全景。若下载到的工程只有几百字节，请在克隆目录执行 `git lfs pull` 取回实际文件。

### 无头核验

以下命令假定 Blender 5.3.1 已在 PATH 中。核验脚本会检查相机、钢缆、体积数据和隧道净空，并将结果写入 `work/check_master.json`。这一步不渲染图片。

```sh
blender --background --factory-startup --python-exit-code 9 outputs/Alpine_Afterglow_0440.blend --python work/check_master.py
```

当前记录为 350 段净空抽检零命中，18 条洞口视线无遮挡。重新检查时核对 JSON 中的 `path_tests`、`hits`、`visible` 和 `ext`。

## 工程导航

| 路径 | 内容 |
| --- | --- |
| [outputs/](outputs/) | 当前全景、可编辑主工程、四款飞行器白模和少量早期构图记录 |
| [work/atelier.py](work/atelier.py) · [atelier_one.py](work/atelier_one.py) · [atelier_two.py](work/atelier_two.py) | 单帧精修、设备与支撑、云层和照明 |
| [work/wide_span.py](work/wide_span.py) · [bearing.py](work/bearing.py) · [viaduct.py](work/viaduct.py) · [hub_square.py](work/hub_square.py) | 双桁架巨拱、塔身锚固、下桥、中央平台 |
| [work/snow_sheds.py](work/snow_sheds.py) · [gauge.py](work/gauge.py) · [check_master.py](work/check_master.py) | 两端隧道、山内弯道修正、交付核验 |
| [01_alpine_megastruct.py](01_alpine_megastruct.py) 至 [04_render.py](04_render.py) · [run_pipeline.py](run_pipeline.py) | 早期六机位建景和渲染流程 |
| [飞行器白模总览](outputs/Flight_studies.jpg) | [Kestrel](outputs/Kestrel_clay.blend) · [Atlas](outputs/Atlas_clay.blend) · [Tern](outputs/Tern_clay.blend) · [Pika](outputs/Pika_clay.blend) |

本仓库保留当前单帧工程、建模脚本和核验入口。历史脚本按制作阶段保留，部分依赖本地中间工程和密度缓存。早期总控脚本生成的是六机位基础场景。复现本轮画面请直接使用打包的第 440 帧工程。安装包、参考附件、16 位 PNG 母版、试渲序列和中间工程留在本地。

## 最新交付 · 30 秒进港运镜

当前审片版本是 [Alpine_Transit_30s.blend](outputs/Alpine_Transit_30s/Alpine_Transit_30s.blend)。时间线为 1–720 帧，24 fps，包含六段运镜、四种飞机的交错航线、B07 泊位进港和远景收束。18 张 854 × 480 验收图位于 [480p](outputs/Alpine_Transit_30s/480p/)，也可以打开 [交互式审片页](outputs/Alpine_Transit_30s/Transit_480p.html)。工程旁的 volumes 目录包含云雾、飞雪和尾流所需的体积缓存。

## 混凝土与金属混合方向

这个方向适合当前巨构。建议把承重核心、塔身、隧道口和基础改成分层浇筑混凝土，把拱架、拉索、泊位设备和外露连接件保留为高反射金属。混凝土使用低饱和冷灰、细砂孔隙、收缩缝、修补区和雨雪污染。金属继续保留硬边高光、盐蚀、氧化边缘和暖色检修灯。两种材料在接缝处加入锚栓、埋板、止水带和排水槽，画面会更像可建造的工业结构，也能降低整座建筑像纯金属模型的感觉。

下一轮可以直接从 Alpine_Transit_30s.blend 复制一份，先做一小段塔身和 B07 泊位的混凝土化材质测试，验收后再推广到主拱和隧道入口。
