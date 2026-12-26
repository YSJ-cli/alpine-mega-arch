"""Dispatch R22.3 wave-1 async child tasks via acp-mcp-call (preserves native JSON options)."""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

TASK_A = {
    "clientRequestId": "r22-3-overhaul-coords-ds-01",
    "mode": "async",
    "role": "research",
    "title": "R22.3 改版坐标与资产静态核验：S01人物围巾/迎身暴雪 + S02主塔环绕 + S05极简升格 + S06高速穿梭空域（DeepSeek）",
    "target": {
        "providerInstanceId": "codex",
        "model": "workbuddy/deepseek-v4.1-flash",
        "options": {
            "reasoningEffort": "max",
        },
    },
    "task": """你是只读坐标与资产静态核验员（DeepSeek V4.1 Flash），负责为 R22.3 改版整理 `S01 / S02 / S04 / S05 / S06` 的精确坐标、骨架、风向与轨迹核验数据。

## 硬性红线（必须严格遵守）
1. **严禁启动 Blender，严禁占用 GPU，严禁改动任何 `.blend` 或现有脚本**。本任务仅用纯 Python / JSON / 文本只读分析。
2. **严禁占用 C 盘**：所有临时文件、输出与读写均限制在 `D:\\alpine-mega-arch\\` 内。禁止向 `C:\\Users\\83871\\AppData\\Local\\Temp` 或 C 盘写文件。
3. **零弹窗命令规范**：禁止 PowerShell `FromBase64String`、禁止 `Remove-Item -Force`、禁止 `AppData\\Local\\Temp` 写删链；若需要执行小脚本，明文写在 `D:\\alpine-mega-arch\\work\\` 下或直接 `python -B -c` / 读取文件（不留垃圾文件）。
4. **不要碰 `D:\\alpine-mega-arch\\.tmp_s03_clay`**，不要触碰或改动任何受保护基线：`MX_assets_r22_1_master_30fps.blend`、任何 `MX_assets_r*.blend`、`MX_f22_raptor_*.blend`、`work/r22_pipeline.py`、`work/render_trailer_r22.py`、`work/build_r22_master.py`、`work/scout_s03_3s_clay.py`、`work/scout_s04_3s_clay.py`。

## 需要读取的输入文件
1. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\s01_4k30\\s01_camera_design_audit.json`
2. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\r22_master_audit.json`
3. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\r22_1_s04_audit.json`
4. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\storyboard_r21_3_s05_pullback\\r21_3_s05_pullback_audit.json`
5. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\storyboard_r21_1k\\r21_build_audit.json`
6. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\f22_pbr_study\\f22_pbr_report.json`
7. `D:\\alpine-mega-arch\\work\\scout_ots_explorer.py`
8. `D:\\alpine-mega-arch\\work\\build_s01_4k30_camera.py`
9. `D:\\alpine-mega-arch\\work\\build_r20_blizzard.py`
10. `D:\\alpine-mega-arch\\work\\r22_pipeline.py`
11. `D:\\alpine-mega-arch\\work\\scout_s04_3s_clay.py`

（如某字段在以上文件缺失，可只读查 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\r22_1_probe.json` 或相关 audit JSON，但必须在 JSON 中明确标注来源文件与字段路径，不得猜测。）

## 输出交付物
写入精简结构化的 JSON 规格文件：
`D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\r22_3_overhaul_coords.json`

必须包含以下 5 节：
1. **`S01`**：
   - Explorer 根节点 `Explorer · 1.75 m` 的世界原点、朝向矩阵/前向向量（以及 `r21_build_audit.json` 中 `advance_m` / `step_world` 推进后 `stance` 世界坐标）。
   - 颈/领/头/肩关键部位（`Gorget / crumpled insulation`、`OTS · Look / crown`、`Parka / lofted torso`、肩宽/头高等）的本地与世界坐标。
   - 世界风向向量 `W = (0.741797, -0.670625, 0.0)` 换算到 Explorer 本地坐标系下的向量（供围巾飘甩方向与暴雪迎身撞击方向使用）。
   - 当前 S01 相机起止位置、lens、DOF、`focus_distance`（约 `1.98m`）、`s01_camera_design_audit.json` 采样摘要。
   - **暴雪没打到人身上的精确代码与几何根因**：引用 `build_r20_blizzard.py` 中的 `d[valid].min() > 1.8` 深度下限（以及 `Far crystals` / `lo/hi` 范围、挂在相机上的视锥体层）与 Explorer 身体平面（距镜头约 `1.9–2.4 m`）之间的遮挡/深度分布冲突说明。
2. **`S02`**：
   - 当前 `M02  /  High wire` 镜头（源帧 `160..208`，60 帧）的既有参数/动作签名/参考帧信息。
   - 中央主塔坐标 `(0, 0, Z)` 及拱肋、拉索几何边界信息（来自现有审计 JSON，标注实际可得范围与来源字段），用于设计围绕中央主塔的小角度手持环绕运镜。
3. **`S05`**：
   - 当前 `S05 / N04 Atlas Nacelle` 镜头（源帧 `414..592`，150 帧）与 `Atlas` 轨迹摘要（起中末位置、lens、fstop、focus_distance）。
   - `Stencil / B 07` 与 `B 07` 机库边界/位置摘要。
   - 结合 `build_r21_3_s05_pullback.py` / 审计数据，说明旧片在 `0.8–1.5s`（约输出帧 24–45 / 源帧 ~442–468 附近）裁切到 Atlas 机尾底部的几何/构图原因（如 `aim_point` 偏向 `Stencil / B 07` `0.72` 权重、镜头抬仰过高等）。
4. **`S06`**：
   - 当前 `M06  /  The crossing`（源帧 `601..720`，150 帧）镜头信息。
   - 全部 8 架旧飞机（`Atlas`, `Atlas_Freight`, `Kestrel.0`, `Kestrel.1`, `Kestrel.2`, `Pika`, `Pika_Service`, `Tern`）的名称、缩放/轨迹/位置摘要（来自现有审计 JSON，找不到的字段显式标 `null` 并注明原因）。
   - 桥拱、中央主塔、四条桥臂的世界坐标摘要及 `f22_pbr_report.json` 的 F-22 尺寸/朝向规范，为高速 F-22 穿拱/贴桥穿梭空域提供依据。
5. **`S04`**：
   - 原样提取 `work/scout_s04_3s_clay.py` 中 `ARC` 全部控制点数组，并量化证明 `d=22..161` 区间内 `x = -16.9 -> -17.2 -> -21.6 -> -21.1 -> -20.9 -> -31.8` 的 S 型小拐弯（`dx/dd` 斜率变化与曲率折返符号变化）。

## 完成后汇报
向主控返回简明中文摘要：确认已落盘 `r22_3_overhaul_coords.json`（含文件字节数）、逐项列出 5 节的关键数值发现与证据来源，并确认未启动 Blender、未动 GPU、未修改任何基线文件。""",
}

TASK_B = {
    "clientRequestId": "r22-3-s02-s05-clay-cpu-01",
    "mode": "async",
    "role": "implementation",
    "title": "R22.3 S02手持主塔小角度升格环绕 + S05极简宣传片升格运镜脚本与纯CPU全量BVH审计（CO·12zx plus）",
    "target": {
        "providerInstanceId": "codex",
        "model": "12zx-plus/gpt-6.3-astra",
        "options": {
            "reasoningEffort": "max",
            "serviceTier": "priority",
        },
    },
    "task": """你是 Astra 实现与几何审计工程师（`12zx-plus/gpt-6.3-astra`）。请编写并纯 CPU 审计 `S02` 与 `S05` 改版白模运镜脚本 `D:\\alpine-mega-arch\\work\\scout_s02_s05_clay.py`。

## 硬性环境、资源与安全红线
1. **严格纯 CPU，零 GPU 占用**：
   - 当前本地 RTX 2070 SUPER 正在后台渲染 `S03`（`.tmp_s03_clay`），且机器上另有用户无关 Blender 进程在运行。本任务**严禁**执行 `keys` 或 `render` 分支，**严禁**触碰 CUDA/OPTIX，**严禁**终止或干扰其他 Blender 进程。
   - 子进程必须强制设置：`CUDA_VISIBLE_DEVICES=-1`、`HIP_VISIBLE_DEVICES=-1`、`ROCR_VISIBLE_DEVICES=-1`、`ONEAPI_DEVICE_SELECTOR=*:cpu`、`OIDN_DEFAULT_DEVICE=CPU`、`CUDA_CACHE_DISABLE=1`。
   - Blender 参数必须带 `--threads 2`，进程创建标志 `BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW`。
   - 启动 Blender 前必须检查系统空闲内存 `free_ram_gib >= 10.0`（如果暂时低于 10 GiB，则在 Python 循环里最多等待 60 秒重试，仍不足则汇报阻塞退出）。
2. **严禁占用 C 盘**：
   - 所有临时目录、Blender 配置与缓存环境变量（`TEMP`, `TMP`, `TMPDIR`, `HOME`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, `XDG_CACHE_HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `BLENDER_USER_RESOURCES`, `BLENDER_USER_CONFIG`, `BLENDER_USER_DATAFILES`, `BLENDER_USER_SCRIPTS`, `BLENDER_USER_EXTENSIONS`, `BLENDER_USER_CACHE`, `OPTIX_CACHE_PATH`, `CUDA_CACHE_PATH`, `OIIO_CACHE_PATH`, `PYTHONPYCACHEPREFIX`, `NUMBA_CACHE_DIR`, `__GL_SHADER_DISK_CACHE_PATH`）全部重定向至 `D:\\alpine-mega-arch\\.tmp_s02_s05_clay`。
   - **绝不可触碰 `D:\\alpine-mega-arch\\.tmp_s03_clay`**。
   - `check` 结束时用 Python `shutil.rmtree` 清理 `D:\\alpine-mega-arch\\.tmp_s02_s05_clay` 并确认不存在。
3. **零弹窗命令规范**：
   - 禁止 PowerShell `FromBase64String`、禁止 `AppData\\Local\\Temp` 写删链、禁止 `Remove-Item -Force`。脚本一律明文写在 `D:\\alpine-mega-arch\\work\\scout_s02_s05_clay.py`。
4. **只读保护基线（零修改）**：
   - 只读打开 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\MX_assets_r22_1_master_30fps.blend`。
   - 前后计算并断言 SHA-256 + bytes + mtime_ns 零变化：`r22_1_protected.json['before']` 中全部 17 个受保护文件 + `MX_assets_r22_1_master_30fps.blend`（对照 `r22_1_s04_audit.json['master_fingerprint']`）+ `work/r22_pipeline.py` + `work/render_trailer_r22.py`（共 20 项）。严禁改动任何 `.blend` 或既有生产脚本（包括 `build_r22_master.py`, `scout_s03_3s_clay.py`, `scout_s04_3s_clay.py`）。

## 交付脚本：`D:\\alpine-mega-arch\\work\\scout_s02_s05_clay.py`
支持 CLI 参数：
- `check`（默认）：纯 CPU 几何、构图、净空、连续性全量审计，落盘 JSON 到 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\clay_720p_v2\\s02_s05_clay_geometry_audit.json`。
- `keys`：未来由主控调用，OPTIX 720p 白模关键帧试拍（本任务**不执行**，仅做语法检查）。
- `render`：未来由主控调用，OPTIX 720p 30fps 白模渲染并封装 BT.709 H.264 `yuv420p` MP4（`S02_v2_clay_720p_30fps.mp4`、`S05_v2_clay_720p_30fps.mp4`）到 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\clay_720p_v2\\`，并用 `ffprobe` 校验帧数/fps/分辨率/bt709（本任务**不执行**，仅做语法检查）。

（可参考 `work/scout_s04_3s_clay.py` 与 `work/render_clay_720p_animatic.py` 的隔离、白模材质灯光、OPTIX 设置、BT.709 ffmpeg 封装、`SolidRays` + `sphere` 复用逻辑；注意 `render_clay_720p_animatic.py` 在 `S05` 加了 `Clay720 / B07 Hangar Fill` 面光，请在 `keys`/`render` 分支对 S05 保留该补光，以确保 B07 机库内部在白模下通透可读。）

## 镜头一：S02 改版创意与技术规格（`S02_v2_clay_720p_30fps.mp4`）
- 用户原话：*“02：运镜非常机械非常线性，我需要的是手持相机，对这个中间的建筑进行小角度的升格的环绕运镜”*。
- **彻底抛弃**旧 `M02  /  High wire` 沿索直线机械推进。
- 输出规格：**60 帧 / 2.00s @ 30fps**，对应源帧 `160..208`，快门 `0.24`，水平画幅 `36mm`，`1280×720`。
- 构图与主运动：
  - 先在评估态检查 `MX_assets_r22_1_master_30fps.blend` 中央主塔与拱肋交汇结构（约 `X=0, Y=0, Z≈240–320m`）的真实几何中心与包络。
  - 选择极具巨构压迫感的中长焦/中焦视角（`lens ≈ 42–52 mm`），让中央主塔及两侧跃出的拱肋主导画面正中，前景斜拉索提供层次视差。
  - 以主塔为中心做**小角度升格环绕**：方位角扫过约 **15°–20°** 的平滑弧线，伴随细微缓慢抬升漂移（约 `+4` 到 `+8 m`），使用五次平滑缓入缓出（quintic ease-in/out）营造沉重的高帧率升格质感。
- **真实电影级手持质感（绝不可是单正弦机械抖动！）**：
  - 叠加确定性的多频非周期有机手持层：5–7 个互质/非通约频率之和，覆盖操作员呼吸/重心漂移（`0.22–0.55 Hz`）、缓慢瞄准修正滞后（`0.85–1.65 Hz`）、以及轻微高空风振（`3.2–6.4 Hz`，带阻尼阵风包络）。
  - 参考幅值：俯仰 `pitch ±0.18°–0.32°`，偏航 `yaw ±0.16°–0.28°`，滚转 `roll ±0.25°–0.45°`，局部平移微漂 `±0.08–0.18 m`。
  - 按每个输出帧烘焙包含快门边缘 `(-shutter/2, 0, +shutter/2)` 的连续 `LINEAR` 关键帧，并确保四元数半球连续（`q.dot(prev) > 0`）。
- **S02 纯 CPU 审计硬门槛**：
  - `60 × 64 = 3,840` 条评估态 Fibonacci `SolidRays` 射线，最小净空 `> 0.60 m`（对主塔、32 根主索、480 夹具、拱肋桁架零碰撞）。
  - 运动连续无跳帧/尖峰（报告最大步长、加速度、角速度）。
  - 中央主塔核心全程构图稳定：`NDC x ∈ [0.35, 0.65], y ∈ [0.30, 0.72]`。

## 镜头二：S05 改版创意与技术规格（`S05_v2_clay_720p_30fps.mp4`）
- 用户原话：*“05：你这个运镜太多余复杂了，我要的就是很简单的小幅度升格，就是宣传片那种”*。
- **彻底抛弃**旧 R21.3 复杂的多段运镜（绕短舱 → 抬头看 B07 标牌 → 猛转回机库 → 大幅度拉远，且 `0.8–1.5s` 曾把 Atlas 机尾切出下缘）。
- 输出规格：**150 帧 / 5.00s @ 30fps**，对应源帧 `414..592`，快门 `0.24`，水平画幅 `36mm`，`1280×720`。
- 构图与主运动（商业宣传片级极简克制升格）：
  - 在评估态检查 `Atlas`（以及 `Atlas B` 实际可见子件根、涵道短舱、机尾）在源帧 `414..592` 的真实世界轨迹，以及 `B 07` 机库开口与 `Stencil / B 07` 标牌的真实包围盒。
  - 只选**一个**端庄稳重的英雄构图机位：正对或轻微 `8°–14°` 三分之四英雄角，平稳望向 `B 07` 机库与进港停泊的 Atlas，固定或极微漂焦距（`lens ≈ 38–45 mm`，全片漂移 `≤ 3 mm`）。
  - **全片 150 帧零切边**：实测投影 `Atlas B` 全部实际可见网格角点/顶点包围盒（而不仅是原点）以及 `Stencil / B 07` 标牌在全 150 帧的 NDC 范围——Atlas 必须完整落于 `NDC x ∈ [0.12, 0.88], y ∈ [0.14, 0.85]`，同时 `Stencil / B 07` 与机库门框完整在画内且留足余量（零贴边、零裁切）！
  - **极简单一方向缓慢升格滑移**：比如全片 5.00s 仅做总位移约 `12–22 m` 的单一方向柔和慢拉远或微低仰慢推/微升，总视角变化 `≤ 6°`，纯平滑 S 曲线，零甩镜、零绕圈、零多余俯仰切换、零干扰抖动（稳如电影级电动伸缩炮/轨道，可纯稳或极微 `< 0.03°` 呼吸感）。
  - 同样按每个输出帧烘焙包含快门边缘 `(-shutter/2, 0, +shutter/2)` 的连续 `LINEAR` 关键帧，并确保四元数半球连续。
  - **注意白模分支隐藏天气/体积/粒子**：`keys`/`render` 分支中记得同样隐藏体积雾、雪粒、`r22_atmosphere`，保留 `Clay720 / B07 Hangar Fill` 机库补光（若新机位角度需要轻微调校机库补光亮度或位置使其均匀照亮机库内部，请注明参数，不破坏母版）。
- **S05 纯 CPU 审计硬门槛**：
  - `150 × 64 = 9,600` 条评估态 Fibonacci `SolidRays` 射线，最小净空 `> 0.80 m`（对桥体、机库、Atlas 零碰撞）。
  - 全 150 帧 Atlas B 完整可见包围盒零裁切（`NDC x ∈ [0.12, 0.88], y ∈ [0.14, 0.85]`）且 `Stencil / B 07` 完整在画内。
  - 单一方向单调平滑运动剖面（量化证明总位移 `12–22 m`、总视角变化 `≤ 6°`、无回折/尖峰）。

## 执行与验收
1. 写好 `D:\\alpine-mega-arch\\work\\scout_s02_s05_clay.py`。
2. 用普通 `python -B -m py_compile D:\\alpine-mega-arch\\work\\scout_s02_s05_clay.py` 检查全脚本（含 `keys`/`render` 分支）语法通过。
3. 运行 `python -B D:\\alpine-mega-arch\\work\\scout_s02_s05_clay.py check` 执行纯 CPU 审计。
4. 确认审计报告 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\clay_720p_v2\\s02_s05_clay_geometry_audit.json` 中 `passed: true`、`gpu_used: false`、`tmp_cleaned: true`、20/20 受保护文件 SHA-256 零变化。
5. 向主控汇报简洁中文总结：交付脚本路径、审计 JSON 路径、S02/S05 关键构图参数（焦距、位移、角度、手持频率与幅值、最小净空、NDC 边界实测值）与待主控排上 GPU 的 `keys` / `render` 命令。""",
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
    res_a = dispatch("TASK_A_DEEPSEEK", TASK_A)
    res_b = dispatch("TASK_B_ASTRA", TASK_B)
    print("=== SUMMARY ===")
    for name, res in (("TASK_A", res_a), ("TASK_B", res_b)):
        print(name, json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
