"""Dispatch R22.3 wave-2 async Astra child tasks (S01 + S06) via acp-mcp-call."""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

TASK_S01 = {
    "clientRequestId": "r22-3-s01-hurricane-scarf-handheld-cpu-01",
    "mode": "async",
    "role": "implementation",
    "title": "R22.3 S01改版：飓风狂甩围巾 + 暴雪迎身击打粒子 + 电影级手持顶风运镜脚本与纯CPU全量审计（CO·12zx plus）",
    "target": {
        "providerInstanceId": "codex",
        "model": "12zx-plus/gpt-6.3-astra",
        "options": {
            "reasoningEffort": "max",
            "serviceTier": "priority",
        },
    },
    "task": """你是 Astra 实现与几何审计工程师（`12zx-plus/gpt-6.3-astra`）。请编写并纯 CPU 审计 `S01` 改版脚本 `D:\\alpine-mega-arch\\work\\scout_s01_v2_preview.py`。

## 首先读取（必读）
1. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\r22_3_overhaul_coords.json`（重点阅读 `S01` 节）
2. 参考脚本：`D:\\alpine-mega-arch\\work\\build_s01_4k30_camera.py`、`D:\\alpine-mega-arch\\work\\scout_ots_explorer.py`、`D:\\alpine-mega-arch\\work\\build_r20_blizzard.py`、`D:\\alpine-mega-arch\\work\\render_s01_4k30.py`

## 硬性环境、资源与安全红线
1. **严格纯 CPU，零 GPU 占用**：
   - 本任务**严禁**执行 `keys` 或 `render` 分支，**严禁**触碰 CUDA/OPTIX。
   - Blender 子进程必须强制设置：`CUDA_VISIBLE_DEVICES=-1`、`HIP_VISIBLE_DEVICES=-1`、`ROCR_VISIBLE_DEVICES=-1`、`ONEAPI_DEVICE_SELECTOR=*:cpu`、`OIDN_DEFAULT_DEVICE=CPU`、`CUDA_CACHE_DISABLE=1`。
   - Blender 参数必须带 `--threads 2`，进程创建标志 `BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW`。
   - 启动 Blender 前必须检查系统空闲内存 `free_ram_gib >= 11.0`（若低于 11 GiB，在 Python 循环中每 5 秒重试一次，最多等待 180 秒，仍不足则汇报阻塞退出）。
2. **严禁占用 C 盘**：
   - 所有临时目录、Blender 配置与缓存环境变量（`TEMP`, `TMP`, `TMPDIR`, `HOME`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, `XDG_CACHE_HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `BLENDER_USER_RESOURCES`, `BLENDER_USER_CONFIG`, `BLENDER_USER_DATAFILES`, `BLENDER_USER_SCRIPTS`, `BLENDER_USER_EXTENSIONS`, `BLENDER_USER_CACHE`, `OPTIX_CACHE_PATH`, `CUDA_CACHE_PATH`, `OIIO_CACHE_PATH`, `PYTHONPYCACHEPREFIX`, `NUMBA_CACHE_DIR`, `__GL_SHADER_DISK_CACHE_PATH`）全部重定向至 `D:\\alpine-mega-arch\\.tmp_s01_v2`。
   - **绝不可触碰** `.tmp_s02_s05_clay`、`.tmp_s03_clay`、`.tmp_s06_v2` 或任何其他正在运行的 Blender 进程。
   - `check` 结束时用 Python `shutil.rmtree` 清理 `D:\\alpine-mega-arch\\.tmp_s01_v2` 并确认不存在。
3. **零弹窗命令规范**：
   - 禁止 PowerShell `FromBase64String`、禁止 `AppData\\Local\\Temp` 写删链、禁止 `Remove-Item -Force`。脚本明文写在 `D:\\alpine-mega-arch\\work\\scout_s01_v2_preview.py`。
4. **只读保护基线（零修改）**：
   - 只读打开 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\MX_assets_r22_1_master_30fps.blend`。
   - 前后计算并断言 SHA-256 + bytes + mtime_ns 零变化：`r22_1_protected.json['before']` 中全部 17 个受保护文件 + `MX_assets_r22_1_master_30fps.blend`（对照 `r22_1_s04_audit.json['master_fingerprint']`）+ `work/r22_pipeline.py` + `work/render_trailer_r22.py`（共 20 项）。严禁修改任何 `.blend` 或既有生产脚本。

## 交付脚本：`D:\\alpine-mega-arch\\work\\scout_s01_v2_preview.py`
支持 CLI 模式：
- `check`（默认，本任务**实际执行**）：纯 CPU 几何、BVH 净空、围巾鞭甩运动学、迎身暴雪深度覆盖、构图与连续性审计 → `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s01_v2_preview\\s01_v2_geometry_audit.json`。
- `keys`（本任务**不执行**，仅做语法检查）：未来由主控在 RTX 2070 SUPER 上运行，渲染 6 张 **全材质实景（NO clay override！）720p OPTIX** 关键帧：`f0001, f0018, f0034, f0046, f0060, f0075`（`1280×720`, `12 spp`, `adaptive_threshold=0.04`, OPTIX GPU + CPU OIDN `FAST` + `ALBEDO_NORMAL`, `use_persistent_data=True`, `shutter=0.21`, 真实材质 + 真实风暴灯光 + 全部 17 个 VDB 且保持 `R8 / Stormlight / Front` 与 `Foehn` **断开连接**！）输出至 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s01_v2_preview\\key_check\\`。之所以不用白模，是因为用户必须直接验收暴雪打到人物身上、围巾材质/飓风动感与实景手持观感。
- `render`（本任务**不执行**，仅做语法检查）：渲染全部 75 帧全材质实景 720p OPTIX（`30fps`, `2.50s`, 源帧 `642..702`）+ BT.709 H.264 `yuv420p` `ffmpeg`/`ffprobe` 校验封装至 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s01_v2_preview\\S01_v2_lookdev_720p_30fps.mp4`。

## 三大核心改版规格（全部在内存中构建于 `MX_assets_r22_1_master_30fps.blend` 之上）
用户原话：*“01：1、暴雪没有往人身上打，人物还要加一个围巾之类的，能体现出飓风的动感的，运镜非常机械非常线性，我需要的是手持相机，顶风运镜，电影级别的运镜”*。

### 1. 飓风狂甩极地围巾（`R22.3 / S01 Explorer Scarf`）
- 挂在 `Explorer · 1.75 m` 下（核验审计中的实际推进后 `stance ≈ [-1233.176, -652.915, 406.177]`），贴合缠绕于 `Gorget / crumpled insulation`（`z ≈ 1.44–1.54 m`），按 Explorer 本地风向 `W_local ≈ [+0.8917, +0.4527, 0.0]`（运行时请从 `Explorer · 1.75 m` 实际评估 `matrix_world` 反推 `W_world` 核对！）越过人物右肩猛烈甩向画面中左开阔天空/巨拱方向。
- 结构：贴颈环形围脖 + **双层织物飘带**：主尾约 `0.82–0.92 m` 长 × `0.12–0.14 m` 宽，副尾约 `0.50–0.62 m` 长 × `0.08–0.10 m` 宽，带厚度与平滑细分；材质参照 `scout_ots_explorer.py` 的 `frost_shader` 风格，使用做旧深炭灰羊毛底色 + 磨损 `oxide` 救援橙色边条/条纹 + 迎风霜雪附着（高可读度剪影与电影质感）。
- 连续驱动：使用 **Geometry Nodes `frame` 表达式**（零磁盘缓存，确保 Cycles 子帧快门运动模糊平滑连贯），叠加多频气弹行波（约 `5.2 Hz`, `11.8 Hz`, `19.5 Hz`）、沿带长 `s^1.65` 放大振幅、轴向扭转 `±35°–60°`，并锁入 **3 次同步飓风阵风脉冲**（`t ≈ 0.55s, 1.35s, 2.05s`）。同时在内存中增强 `Whip` 天线与 `Jacket hem` 下摆对这 3 次同相阵风脉冲的摆动响应。
- 审计门槛：评估态 BVH 核验围脖与飘带**不穿透**人物头部/兜帽/背包/双肩（净空 `≥ 0.005 m`），主尾末端摆幅 `≥ 0.25 m`，末端峰值速度 `≥ 2.5 m/s`，且飘带主体显著落于画框内（`NDC x ∈ [0.10, 0.72], y ∈ [0.30, 0.85]`）。

### 2. 迎身猛打与横掠人物的暴雪粒子（`R22.3 / S01 Body Pelting`）
- 直接根治 DeepSeek 定位的漏洞（旧雪层挂相机且硬卡 `d > 1.8 m`，`Near Bokeh 1.95 m` 起、`Regular 2.30 m` 起、`Far crystals 2.5 m` 起，而 Explorer 肩/帽/包恰好卡在 `1.758–2.174 m` 空白带）。
- 新增两个以 Explorer / 世界空间为锚点、由 **Geometry Nodes `frame` 表达式**驱动的弹道雪粒层（严禁 `d > 1.8 m` 裁切，主动覆盖距镜头 `0.85–3.20 m` 穿过人物身体平面）：
  - `R22.3 / S01 Body Crosswind`：高密度风驱雪线，沿 `W = (0.741797, -0.670625, -0.15)` 以 `24–38 m/s`（阵风峰值 `46 m/s`）直接斜掠人物双肩、头盔、CR-7 背包与狂甩围巾的前后与表面（在 `0.21` 快门下形成凌厉斜向运动模糊雪丝）。
  - `R22.3 / S01 Body Impact Spray`：细密高速撞击反弹/偏转雪雾粒，从迎风兜帽、双肩、背包棱角与围巾边缘 `0.02–0.32 m` 处剥离飞溅，顺 `W` 并带湍流侧向/上扬扩散，营造暴雪真正“狠狠砸在人身上并炸开”的视觉说服力！
- 保留原有 `R21 / Pelting S01 / Near & MidNear` 启用（确保背景暴雪厚度不减）；断言 `R8 / Stormlight / Front` 与 `Foehn` 的 Volume 输出保持断开。
- 审计门槛：逐帧评估验证在人物 NDC 轮廓周围、距镜头 **`1.65–2.35 m` 接触深度带**内，每帧可见雪粒数 **`≥ 120`** 颗。

### 3. 电影级手持顶风运镜（`S01 / OTS Explorer`）
- 输出规格：**75 帧 / 2.50s @ 30fps**，源帧 `642..702`，快门 `0.21`，水平画幅 `51.5 mm`，`shift_x = shift_y = 0`。
- 彻底替换 `build_s01_4k30_camera.py` 的机械 `rail(time)` 与 `±0.10°` 单正弦抖动：
  - 保留核心叙事弧线：起幅焦锁人物与围巾（`~1.98 m`, `f/2.2`, `38 mm`）；在 `0.75–1.85s` 顶风向右前侧步推进，同时变焦 `38 → 43 mm`、光圈 `f/2.2 → f/3.2`、跟焦 `1.98 m → 1280 m` 揭示巨拱与中央主塔。
  - 加入非线性的雪靴踏步节奏（2–3 次自然竖向踩雪下沉 `-0.025..-0.045 m` 与顶风横推顿挫）。
  - **严格与围巾/天线的 3 次飓风阵风脉冲（`t ≈ 0.55s, 1.35s, 2.05s`）锁相**：每次阵风猛撞摄影机（`roll ±0.75°–1.35°`, `pitch ±0.45°–0.85°`, `yaw ±0.50°–0.90°`, 局部受风推移 `±0.03–0.06 m`），随后紧接带轻微过冲的人臂阻尼回稳，并叠加非周期手持呼吸（`0.28–1.75 Hz`）与高风微颤（`4.2–8.8 Hz`）。
  - 按每帧烘焙覆盖快门边缘 `(-0.105, 0, +0.105)` 的连续 `LINEAR` 关键帧，确保四元数半球连续。
- 审计门槛：`75 × 64 = 4,800` 条评估态 `SolidRays` 零碰撞（最小净空 `> 0.35 m`，包含新围巾与雪脊），人物头部 `NDC x ∈ [0.06, 0.30], y ∈ [0.58, 0.88]`，中央主塔 `NDC x ∈ [0.46, 0.78], y ∈ [0.38, 0.68]`，`passed: true`，`gpu_used: false`，`tmp_cleaned: true`。

## 执行与验收
1. 编写 `D:\\alpine-mega-arch\\work\\scout_s01_v2_preview.py`。
2. `python -B -m py_compile D:\\alpine-mega-arch\\work\\scout_s01_v2_preview.py` 退出码 0。
3. `python -B D:\\alpine-mega-arch\\work\\scout_s01_v2_preview.py check` 退出码 0。
4. 确认 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s01_v2_preview\\s01_v2_geometry_audit.json` 中 `passed: true`、`gpu_used: false`、`tmp_cleaned: true`、20/20 受保护文件 SHA-256 零变化。
5. 返回简洁中文汇报：交付文件路径、围巾尺寸/摆幅/净空/NDC、迎身雪粒深度带密度、3 次阵风手持峰值角与净空/NDC、以及主控后续可直接执行的 `keys` 和 `render` 命令。""",
}

TASK_S06 = {
    "clientRequestId": "r22-3-s06-fast-jets-clay-cpu-01",
    "mode": "async",
    "role": "implementation",
    "title": "R22.3 S06改版：3架F-22高速穿拱绕塔建筑间穿梭脚本与纯CPU全量BVH净空审计（CO·12zx plus）",
    "target": {
        "providerInstanceId": "codex",
        "model": "12zx-plus/gpt-6.3-astra",
        "options": {
            "reasoningEffort": "max",
            "serviceTier": "priority",
        },
    },
    "task": """你是 Astra 实现与几何审计工程师（`12zx-plus/gpt-6.3-astra`）。请编写并纯 CPU 审计 `S06` 改版白模运镜/多机高速穿梭脚本 `D:\\alpine-mega-arch\\work\\scout_s06_v2_clay.py`。

## 首先读取（必读）
1. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\r22_3_overhaul_coords.json`（重点阅读 `S06` 节）
2. 参考脚本：`D:\\alpine-mega-arch\\work\\scout_s03_3s_clay.py`（F-22 白模资产追加、BVH + 包围球细分净空审计、OPTIX 渲染模式）、`D:\\alpine-mega-arch\\work\\render_clay_720p_animatic.py`

## 硬性环境、资源与安全红线
1. **严格纯 CPU，零 GPU 占用**：
   - 本任务**严禁**执行 `keys` 或 `render` 分支，**严禁**触碰 CUDA/OPTIX。
   - Blender 子进程必须强制设置：`CUDA_VISIBLE_DEVICES=-1`、`HIP_VISIBLE_DEVICES=-1`、`ROCR_VISIBLE_DEVICES=-1`、`ONEAPI_DEVICE_SELECTOR=*:cpu`、`OIDN_DEFAULT_DEVICE=CPU`、`CUDA_CACHE_DISABLE=1`。
   - Blender 参数必须带 `--threads 2`，进程创建标志 `BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW`。
   - 启动 Blender 前必须检查系统空闲内存 `free_ram_gib >= 11.0`（若低于 11 GiB，在 Python 循环中每 5 秒重试一次，最多等待 180 秒，仍不足则汇报阻塞退出）。
2. **严禁占用 C 盘**：
   - 所有临时目录、Blender 配置与缓存环境变量（`TEMP`, `TMP`, `TMPDIR`, `HOME`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, `XDG_CACHE_HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `BLENDER_USER_RESOURCES`, `BLENDER_USER_CONFIG`, `BLENDER_USER_DATAFILES`, `BLENDER_USER_SCRIPTS`, `BLENDER_USER_EXTENSIONS`, `BLENDER_USER_CACHE`, `OPTIX_CACHE_PATH`, `CUDA_CACHE_PATH`, `OIIO_CACHE_PATH`, `PYTHONPYCACHEPREFIX`, `NUMBA_CACHE_DIR`, `__GL_SHADER_DISK_CACHE_PATH`）全部重定向至 `D:\\alpine-mega-arch\\.tmp_s06_v2`。
   - **绝不可触碰** `.tmp_s01_v2`、`.tmp_s02_s05_clay`、`.tmp_s03_clay` 或任何其他正在运行的 Blender 进程。
   - `check` 结束时用 Python `shutil.rmtree` 清理 `D:\\alpine-mega-arch\\.tmp_s06_v2` 并确认不存在。
3. **零弹窗命令规范**：
   - 禁止 PowerShell `FromBase64String`、禁止 `AppData\\Local\\Temp` 写删链、禁止 `Remove-Item -Force`。脚本明文写在 `D:\\alpine-mega-arch\\work\\scout_s06_v2_clay.py`。
4. **只读保护基线（零修改）**：
   - 只读打开 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\MX_assets_r22_1_master_30fps.blend` 与 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\MX_f22_raptor_clay.blend`。
   - 前后计算并断言 SHA-256 + bytes + mtime_ns 零变化：`r22_1_protected.json['before']` 17 项 + `MX_assets_r22_1_master_30fps.blend` + `work/r22_pipeline.py` + `work/render_trailer_r22.py` + `MX_f22_raptor_clay.blend`（期望 SHA-256 `fe951ee562adbec98012a03b4e8c0daa624b0202d3c15e4ce3ec964bde3041a9`），共 **21/21 项**零修改。

## 交付脚本：`D:\\alpine-mega-arch\\work\\scout_s06_v2_clay.py`
支持 CLI 模式：
- `check`（默认，本任务**实际执行**）：纯 CPU 全轨迹 BVH 净空、速度、机间距、构图审计 → `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\clay_720p_v2\\s06_v2_clay_geometry_audit.json`。
- `keys`（本任务**不执行**，仅做语法检查）：OPTIX 720p 白模关键帧试拍（选 8 张覆盖三机入场/穿拱/交会的关键帧）至 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\clay_720p_v2\\s06_key_check\\`。
- `render`（本任务**不执行**，仅做语法检查）：150 帧 OPTIX 720p 30fps 白模渲染并封装 BT.709 H.264 `yuv420p` MP4（`ffprobe` 校验）至 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\clay_720p_v2\\S06_v2_clay_720p_30fps.mp4`。

## 创意与技术规格
用户原话：*“06飞机像风筝一样，我希望是快速的在建筑间穿梭”*。
- 输出规格：**150 帧 / 5.00s @ 30fps**，源帧 `601..720`，快门 `0.21`，`1280×720`。**完整保留现有 `M06  /  The crossing` 全景后拉相机轨迹不变**（以及开启前景雪脊 `R21 / OTS Foreground Ridge` 与 `render_clay_720p_animatic.py` 同款白模光照风格，隐藏体积/雪粒/`r22_atmosphere`）。
- 彻底隐藏全部 **7 架旧慢速飞行器**及其全部子件/尾迹（`Kestrel.0`, `Kestrel.1`, `Kestrel.2`, `Tern`, `Pika`, `Pika_Service`, `Atlas_Freight`，viewport 和 render 双隐藏）。保留停泊在 B07 的 `Atlas` 不动。
- 从 `MX_f22_raptor_clay.blend` 导入 `F22 / Raptor Clay`（共享 mesh data 实例化为 3 架独立动画飞机，严禁重复拷贝多余几何），以 **完整 `1.0×` 缩放（`18.92 × 13.56 × 5.08 m`）** 部署 `F22_S06_Lead`、`F22_S06_Wing`、`F22_S06_Counter`，确保在 S06 的 `1,200–1,600 m` 远景距离清晰可读！
- 视觉辨识设计（白模阶段也要一眼看清极速穿梭轨迹！）：
  - 深板岩灰机体 `#2D3644`；
  - 醒目的双矩形冰蓝加力尾焰 `#66B8FF`（按远景尺度略放大发光强度/尾焰长度约 `14–22 m`，确保 720p 下锐利可读）；
  - **动态翼尖凝结涡流拉丝（每机两条，沿飞机精确 3D 飞行轨迹向后延伸约 `90–140 m`）**：随时间逐帧/子帧精确贴合各自飞行曲线（可用 Geometry Nodes 或动态更新曲线/带状网格），冷白/冰蓝半透明自发光，把“贴建筑高速穿拱拐弯”的速度线和空间纵深在白模全景里瞬间拉满！
- **三机高速建筑间穿梭编排**（速度区间 **`340–540 m/s`**，协调滚转角 `bank = atan(v² / (g * R))` 并限幅 `±75°`，绝对零慢飘风筝感）：
  - **`F22_S06_Lead`**（活跃窗口约 `t = 0.25s..3.35s`）：自左上高空俯冲切入，钻入**西侧巨拱腹下与桥面之间**的宏伟洞口空域（约 `Z ≈ 165–240 m`），以 `60°–70°` 大坡度压杆贴掠**中央主塔**转弯，随即猛力拉起跃过东拱！
  - **`F22_S06_Wing`**（活跃窗口约 `t = 0.65s..3.85s`）：错位僚机低空斜切西南桥臂，紧接着**从主塔东侧拱腹下高速穿孔而过**，翻滚拉升掠过东拱脊顶！
  - **`F22_S06_Counter`**（活跃窗口约 `t = 1.95s..4.85s`）：后半段对向高速截击——从右上/东北方俯冲而下，从**主塔另一侧拱腹下逆向穿掠**，贴前景西侧桥臂压低疾驰，直奔左下前景出画！
- 烘焙要求：在所有快门边缘 `(-0.105, 0, +0.105)` 密集烘焙 `LINEAR` 关键帧，保证四元数半球连续（`q.dot(prev) > 0`），窗口外机体稳定停放画外并按曝光帧一致显隐。

## 纯 CPU 审计硬门槛
1. **全量建筑净空**：3 架 F-22 × 150 帧 × 4 子步（`≥ 1,800` 个评估采样点，覆盖活跃窗内外）对照全量评估态巨构实体（拱肋、中央主塔、32 根主索、480 夹具、4 条桥臂、地形与停泊 Atlas）用 BVH + 包围球细分严格验证：**0 碰撞，最小实体净空 `≥ 8.0 m`**。
2. **机间防撞**：全部 150 帧任意两机最小间距 **`≥ 25.0 m`**。
3. **高速门限**：每架飞机活跃窗口内瞬时速度严格处于 **`340–540 m/s`**（硬下限 `≥ 320 m/s`），报告最小/最大/平均速度与最大过载 G/滚转角。
4. **构图可读性**：3 架飞机在其活跃窗口内均显著穿过画面核心巨构区（`NDC x ∈ [-0.85, 0.85], y ∈ [-0.70, 0.75]`），报告每机首次入画、穿拱/近塔帧、出画帧及屏幕轨迹跨度。
5. `py_compile` + `check` 退出码 0，`passed: true`，`gpu_used: false`，`tmp_cleaned: true`，21/21 受保护文件 SHA-256 零变化。

## 执行与汇报
1. 编写 `D:\\alpine-mega-arch\\work\\scout_s06_v2_clay.py`。
2. `python -B -m py_compile D:\\alpine-mega-arch\\work\\scout_s06_v2_clay.py` 退出码 0。
3. `python -B D:\\alpine-mega-arch\\work\\scout_s06_v2_clay.py check` 退出码 0。
4. 返回简洁中文汇报：交付脚本与审计 JSON 路径、三机速度/滚转/穿塔时刻/最小净空/机间距/NDC 轨迹摘要、以及主控后续可直接执行的 `keys` 与 `render` 命令。""",
}


def dispatch(label: str, payload: dict) -> dict:
    node = os.environ["T3_ACP_MCP_NODE"]
    entry = os.environ.get("T3_ACP_MCP_ENTRYPOINT")
    cmd = [node] + ([entry] if entry else []) + [
        "acp-mcp-call",
        "delegate_task",
        json.dumps(payload, ensure_ascii=False),
    ]
    env = os.environ.copy()
    env["ELECTRON_RUN_AS_NODE"] = "1"
    proc = subprocess.run(
        cmd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    print(f"=== {label} rc={proc.returncode} ===")
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(f"STDERR: {proc.stderr.strip()}", file=sys.stderr)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)
    return json.loads(proc.stdout)


def main() -> None:
    res_s01 = dispatch("WAVE2A_S01_ASTRA", TASK_S01)
    res_s06 = dispatch("WAVE2B_S06_ASTRA", TASK_S06)
    print("=== SUMMARY ===")
    for name, res in (("S01", res_s01), ("S06", res_s06)):
        print(name, json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
