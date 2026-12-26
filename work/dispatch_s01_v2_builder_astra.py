"""Dispatch R22.3 S01 v2 full Blender builder + clay/lookdev render branches (strictly pure CPU) to Astra (magpie-codex 12zx-pro xhigh)."""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

TASK_S01_BUILDER = {
    "clientRequestId": "r22-3-s01-v2-full-builder-astra-cpu-01",
    "mode": "async",
    "role": "implementation",
    "title": "R22.3 S01改版补全：补齐真实3D围巾+迎身暴雪粒子+手持运镜与OPTIX白模/实景渲染封装分支（12zx-pro Astra纯CPU验证）",
    "target": {
        "providerInstanceId": "magpie-codex",
        "model": "12zx-pro/gpt-6.3-astra",
        "options": {
            "reasoningEffort": "xhigh",
            "serviceTier": "priority",
        },
    },
    "task": """【严禁提前结束，严禁触碰 GPU】当前 RTX 2070 SUPER 预留给 S04 → S03。本任务**严格纯 CPU**（`CUDA_VISIBLE_DEVICES=-1`, `--threads 2`, `BELOW_NORMAL_PRIORITY_CLASS`），只允许运行 `py_compile` 与 `check`（**绝对禁止执行 `keys`、`clay`、`render` GPU 分支！**）。必须把 `scout_s01_v2_preview.py` 彻底补全并通过纯 CPU `check` 后再汇报完成。

你是 Astra 实现与渲染管线工程师（`magpie-codex` → `12zx-pro/gpt-6.3-astra`）。

## 一、需要彻底补全的问题
此前 `D:\\alpine-mega-arch\\work\\scout_s01_v2_preview.py` 的 `keys`/`render` 只是 `syntax_only()` 占位函数，**没有**在 Blender 里真正创建 3D 围巾网格、迎身暴雪粒子、烘焙手持相机关键帧或实现 OPTIX 渲染封装！
请把它升级为**完整、可直接单命令运行的 Blender 构建 + 渲染脚本**（未来等 S04/S03 腾出显卡后，交由 DeepSeek 盯着单卡批渲出片）。

## 二、必读参考（先读再改）
- `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\r22_3_overhaul_coords.json`（重点 `S01` 节）
- `D:\\alpine-mega-arch\\work\\scout_s01_v2_preview.py`（当前脚本）
- `D:\\alpine-mega-arch\\work\\scout_ots_explorer.py`、`D:\\alpine-mega-arch\\work\\build_s01_4k30_camera.py`、`D:\\alpine-mega-arch\\work\\render_s01_4k30.py`、`D:\\alpine-mega-arch\\work\\scout_s06_v2_clay.py`

## 三、完整脚本必须真实构建的 3 大模块 + 4 个 CLI 模式
1. **真实 3D 飓风狂甩极地围巾（`R22.3 / S01 Explorer Scarf`）**：
   - 在 Blender 内存中挂于 `Explorer · 1.75 m` 下（贴合 `Gorget / crumpled insulation`），包含贴颈环形围脖 + 双层织物飘带（主尾 `0.90×0.13 m`、副尾 `0.56×0.09 m`，带实体厚度与平滑细分）；
   - 按运行时从评估态 `Explorer · 1.75 m` `matrix_world` 反推的本地风向（`W_local ≈ [+0.8917, +0.4527, 0]`）越过右肩猛甩向画面中左开阔天空；
   - 使用 **Geometry Nodes `frame` 表达式**连续驱动（无磁盘缓存，支持 `shutter=0.21` 子帧运动模糊）：多频气弹行波 + `s^1.65` 振幅放大 + 轴向扭转 + **3 次同步飓风阵风脉冲（`t ≈ 0.55s, 1.35s, 2.05s`）**，并增强 `Whip` 天线与 `Jacket hem` 的同相阵风摆动；
   - 材质：实景模式用做旧深炭灰羊毛底色 + 救援橙色 `oxide` 边条 + 迎风霜雪；白模模式用高对比深灰/橙色围巾衬托白色环境；
   - 评估态 BVH 核验：围脖与飘带零穿透人物头/兜帽/背包/双肩（`≥ 0.005 m`），主尾末端摆幅 `≥ 0.25 m`，峰值速度 `≥ 2.5 m/s`，围巾清晰落于画内 NDC。
2. **真实迎身猛打暴雪粒子（`R22.3 / S01 Body Crosswind` + `R22.3 / S01 Body Impact Spray`）**：
   - 在 Blender 内存中创建以 Explorer/世界空间为锚点的真实几何 + **Geometry Nodes `frame` 表达式**弹道雪粒层（**严禁**旧版的 `d > 1.8 m` 裁切），覆盖距镜头 `0.85–3.20 m` 穿过人物双肩、兜帽、CR-7 背包与狂甩围巾；
   - `Crosswind` 沿 `W = (0.741797, -0.670625, -0.15)` 以 `24–38 m/s`（阵风峰值 `46 m/s`）斜掠，`Impact Spray` 从迎风边缘 `0.02–0.32 m` 飞溅偏转；
   - 保留 `R21 / Pelting S01 / Near & MidNear` 启用；断言 `R8 / Stormlight / Front` 与 `Foehn` 的 Volume 输出保持断开；
   - 逐帧评估确认 `1.65–2.35 m` 接触深度带内可见雪粒 **`≥ 120` 颗/帧**。
3. **真实烘焙电影级手持顶风运镜（`S01 / OTS Explorer`）**：
   - 75 帧 / `2.50s` @ `30fps`，源帧 `642..702`，快门 `0.21`，水平画幅 `51.5 mm`，`shift=0`；
   - 在 `S01 / OTS Explorer` 上真实烘焙含快门边缘 `(-0.105, 0, +0.105)` 的 `LINEAR` 关键帧（location、四元数半球连续、焦距 `38→43 mm`、光圈 `f/2.2→3.2`、跟焦 `1.98→1280 m`），含 2–3 次踏雪下沉与锁定 3 次阵风脉冲的冲击回稳（`roll ±0.75–1.35°`, `pitch ±0.45–0.85°`, `yaw ±0.50–0.90°`）及非周期呼吸/高频风颤；
   - `75 × 64 = 4,800` 条评估态 `SolidRays` 0 碰撞（`min_clearance > 0.35 m`），头部/主塔 NDC 达标。
4. **4 个真实可用的 CLI 模式（本任务仅实跑 `check`！）**：
   - `check`（**本任务实跑**，纯 CPU 零渲染）：运行真实 Blender 场景构建 + 全量审计 → `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s01_v2_preview\\s01_v2_geometry_audit.json`（含 `script` SHA-256、`passed: true`、`gpu_used: false`、`rendered_frames: 0`、`tmp_cleaned: true`、`20/20` 保护不变）。
   - `keys`（**仅编写与语法校验，不执行！**）：OPTIX 720p 全材质 6 张关键帧（`1, 18, 34, 46, 60, 75`，`12 spp`，CPU OIDN `FAST` + `ALBEDO_NORMAL`）→ `s01_v2_preview/key_check/f*.png`。
   - `clay`（**仅编写与语法校验，不执行！**）：OPTIX 720p **75 帧白模**（`8 spp`，浅冷灰白模环境 + 深灰/橙高可读围巾 + 高亮白雪丝，让人体、围巾甩动与雪打到身上在白模里一目了然）+ BT.709 H.264 `yuv420p` `ffmpeg`/`ffprobe` 校验封装 → `s01_v2_preview/S01_v2_clay_720p_30fps.mp4`。
   - `render`（**仅编写与语法校验，不执行！**）：OPTIX 720p **75 帧全材质 Lookdev**（`12 spp`，真实风暴灯光与 17 个 VDB，保持 Stormlight Front/Foehn 断开）+ BT.709 H.264 `yuv420p` `ffmpeg`/`ffprobe` 校验封装 → `s01_v2_preview/S01_v2_lookdev_720p_30fps.mp4`。

## 四、硬性环境、资源与基线红线
- **严禁触碰 GPU**；`check` 子进程强制设置 `CUDA_VISIBLE_DEVICES=-1`, `HIP_VISIBLE_DEVICES=-1`, `ROCR_VISIBLE_DEVICES=-1`, `ONEAPI_DEVICE_SELECTOR=*:cpu`, `OIDN_DEFAULT_DEVICE=CPU`, `CUDA_CACHE_DISABLE=1`, `--threads 2`, `BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW`。
- **严禁占用 C 盘**：全部临时目录与缓存重定向至 `D:\\alpine-mega-arch\\.tmp_s01_v2`，结束时 `shutil.rmtree` 清理并断言 `not TMP.exists()`。
- **严禁触碰其他进程与临时目录**（如 `tidal_station`、`project-4`、`.tmp_s04_v2_clay`、`.tmp_s03_v2_redbox`）。
- 启动 Blender 前校验 `free_ram_gib >= 9.0`；只读打开 `MX_assets_r22_1_master_30fps.blend`，前后核验 `20/20` 受保护文件 SHA-256 + bytes + mtime_ns 零变化。
- 零弹窗命令规范（禁止 `FromBase64String`、禁止 `AppData\\Local\\Temp`、禁止 `Remove-Item -Force`）。

## 五、简洁中文汇报
完成后报告：补全的 3 个 Blender 构建模块与 4 个 CLI 模式、`py_compile` 与 `check` 关键审计指标（围巾摆幅/速度/BVH净空/NDC、迎身雪粒带密度、4,800 射线净空）、`gpu_used: false`、`tmp_cleaned: true`、`20/20` 保护零变化，以及未来 DeepSeek 可直接调用的 `clay` / `keys` / `render` 命令。""",
}


def main() -> None:
    node = os.environ["T3_ACP_MCP_NODE"]
    entry = os.environ.get("T3_ACP_MCP_ENTRYPOINT")
    cmd = [node] + ([entry] if entry else []) + [
        "acp-mcp-call",
        "delegate_task",
        json.dumps(TASK_S01_BUILDER, ensure_ascii=False),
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
    print(f"=== S01_V2_BUILDER_ASTRA rc={proc.returncode} ===")
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(f"STDERR: {proc.stderr.strip()}", file=sys.stderr)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
