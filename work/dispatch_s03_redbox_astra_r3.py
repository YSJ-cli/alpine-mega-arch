"""Dispatch S03 Red-Box protruding cantilever FPV 480p polish & OPTIX re-render to Astra (magpie-codex 12zx-pro xhigh)."""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

TASK_S03_REDBOX_R3 = {
    "clientRequestId": "r22-3-s03-redbox-fpv-astra-gpu-03",
    "mode": "async",
    "role": "implementation",
    "title": "S03 红框挑梁平台 480p 探景收尾（Ochre 唇边细护栏 + F-22 左下→右上圆弧拉起，12zx-pro Astra 端到端渲染自审）",
    "target": {
        "providerInstanceId": "magpie-codex",
        "model": "12zx-pro/gpt-6.3-astra",
        "options": {
            "reasoningEffort": "xhigh",
            "serviceTier": "priority",
        },
    },
    "task": """你是 Astra 镜头设计与渲染主美工程师（`magpie-codex` → `12zx-pro/gpt-6.3-astra`）。本任务由你**端到端完成脚本收尾、OPTIX GPU 渲染与 `view_image` 看图自审验收**。

## 一、背景与已有进度（勿从零重做）
上一轮运行已彻底清除前景灰箱遮挡并产出无遮挡 480p 帧，且已在 `D:\\alpine-mega-arch\\work\\scout_s03_redbox_fpv_480p.py` 中落盘了切换到相邻 **`Ochre` 宽挑梁平台（`[-296, -136, 87.09]`）** 的修改；尚差最后两项视觉精修与重渲：
- 参考用户红框/绿线截图：`C:\\Users\\83871\\.t3\\userdata\\attachments\\mcp-launch-d1f742e48886311c521c8413626837091cc557584cf72f96b18239ee4ef0ad17-f932ccc4-f8b7-474e-a99f-44189b9379e0.png`
- 现有脚本：`D:\\alpine-mega-arch\\work\\scout_s03_redbox_fpv_480p.py`
- 输出目录：`D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s03_redbox_fpv_scout\\`

**注意效率**：保持每步推理与命令简洁直接，尽快修改、渲染、`view_image` 看图验收并收尾。

## 二、仅剩的两项视觉精修与硬门槛
1. **Frame 1 — `RedBox_fpv_01_platform_vista.png`（`854×480`, `8 spp`, OPTIX + CPU OIDN `FAST`）**：
   - 站在无遮挡的突出 `Ochre` 挑梁平台（`[-296, -136, 87.09]` 或紧邻的干净 `Ochre` 外唇）人眼高度 `1.65 m` 处，`20 mm` 镜头。
   - 目标点略微压低至约 **`[0, -30, 145..155]`**，让中央主塔塔冠稳留在画面上方（约 `v ≈ 0.88–0.95`），同时让干净的平台前缘与极细护栏（`22–26 mm` 管径、高 `1.00 m`，**绝不要实心墙/矮墩/顶梁**）自然落入画面底部 **`10%–16%`** 处以锚定人类尺度。
   - 画面上部 75%（`v >= 0.25`）必须保持 **100% 零前景遮挡**（`< 30 m` 命中数为 `0`）。
2. **Frame 2 — `RedBox_fpv_02_f22_arc_pullup.png`（`854×480`, `8 spp`, OPTIX + CPU OIDN `FAST`）**：
   - 修正 `1.0×` 原尺寸 F-22（`18.92×13.56×5.08 m`，`MX_f22_raptor_clay.blend`）纯恒曲率圆弧拉起航向，确保在**屏幕空间**严格呈现 **左下 → 右上** 高速拉起：
     - 机头陡峭仰指**右上方**开阔高空：`tan · cam_right > +0.30` 且 `tan · cam_up > +0.25`；
     - 蓝色矩形加力尾焰 + 两条顺圆弧弯曲的翼尖冷凝涡流清晰拖向**机身后左下方**画内：`tail_u < f22_u - 0.12`、`tail_v < f22_v - 0.10` 且 `tail_z > 10 m`；
     - 飞机醒目清晰：投影宽度 **`14%–30%`**，距机位约 **`58–90 m`**，BVH 净空 **`≥ 12 m`**，且 `v >= 0.25` 零前景遮挡。
3. **报告与自审**：
   - 覆盖更新 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s03_redbox_fpv_scout\\s03_redbox_fpv_scout_report.json`（含站位坐标与物体、双机位全视锥检查、F-22 圆弧参数/距离/尺寸占比/尾迹 NDC/最小净空、渲染耗时、`tmp_cleaned: true`、`21/21` 受保护文件零变化）。
   - 渲染完毕后**亲自用 `view_image` 打开两张新 PNG 验收**；若方向、护栏高度、遮挡或比例仍有瑕疵，微调重渲直到干净过关。

## 三、硬性环境、资源与基线红线
1. **无关进程禁碰**：本机可能运行有无关的 Blender 进程（例如 `tidal_station_final.blend`），**严禁触碰或杀掉它**，也严禁触碰任何其他子任务文件（如 `scout_s02_s05_clay.py` / `s02_s05_clay_geometry_audit.json`）。
2. **Blender 参数与内存门槛**：`--threads 2`、`BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW`、`--cycles-device OPTIX`、CPU OIDN `FAST`，启动前校验系统空闲内存 `>= 9 GiB`。
3. **严禁占用 C 盘**：全部临时目录与缓存环境变量（`TEMP`, `TMP`, `TMPDIR`, `HOME`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, `XDG_CACHE_HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `BLENDER_USER_RESOURCES`, `BLENDER_USER_CONFIG`, `BLENDER_USER_DATAFILES`, `BLENDER_USER_SCRIPTS`, `BLENDER_USER_EXTENSIONS`, `BLENDER_USER_CACHE`, `OPTIX_CACHE_PATH`, `CUDA_CACHE_PATH`, `OIIO_CACHE_PATH`, `PYTHONPYCACHEPREFIX`, `NUMBA_CACHE_DIR`, `__GL_SHADER_DISK_CACHE_PATH`）全部重定向至 `D:\\alpine-mega-arch\\.tmp_s03_redbox_scout`；异常退出前先打印 `blender.log` 尾部再 `shutil.rmtree(TMP)`，收尾断言 `not TMP.exists()`。
4. **只读保护基线（21/21 零修改）**：只读打开 `MX_assets_r22_1_master_30fps.blend` 与 `MX_f22_raptor_clay.blend`，前后校验 `21/21` SHA-256 + bytes + mtime_ns 零变化。
5. **零弹窗命令规范**：禁止 `FromBase64String`、禁止 `AppData\\Local\\Temp` 写删链、禁止 `Remove-Item -Force`。

## 四、简洁中文汇报
完成后简要报告：最终站位/平台物体与护栏情况、双机位全视锥零遮挡结果、F-22 左下→右上参数与尾迹 NDC、`view_image` 自审结论、耗时、`21/21` 保护及 `.tmp_s03_redbox_scout` 清理确认。""",
}


def main() -> None:
    node = os.environ["T3_ACP_MCP_NODE"]
    entry = os.environ.get("T3_ACP_MCP_ENTRYPOINT")
    cmd = [node] + ([entry] if entry else []) + [
        "acp-mcp-call",
        "delegate_task",
        json.dumps(TASK_S03_REDBOX_R3, ensure_ascii=False),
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
    print(f"=== S03_REDBOX_ASTRA_R3 rc={proc.returncode} ===")
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(f"STDERR: {proc.stderr.strip()}", file=sys.stderr)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
