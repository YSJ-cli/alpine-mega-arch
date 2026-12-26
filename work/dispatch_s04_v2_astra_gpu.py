"""Dispatch R22.3 S04 v2 GPU phase (keys + view_image self-review + 90-frame 720p clay MP4) to Astra (magpie-codex 12zx-pro xhigh)."""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

TASK_S04_V2_GPU = {
    "clientRequestId": "r22-3-s04-f22-arc-follow-astra-gpu-04",
    "mode": "async",
    "role": "implementation",
    "title": "R22.3 S04改版GPU阶段：OPTIX 8张关键帧自审 + 90帧720p白模MP4（12zx-pro Astra 端到端出片）",
    "target": {
        "providerInstanceId": "magpie-codex",
        "model": "12zx-pro/gpt-6.3-astra",
        "options": {
            "reasoningEffort": "xhigh",
            "serviceTier": "priority",
        },
    },
    "task": """【严禁提前结束】必须连续执行到底直到全部关键帧 `view_image` 自审通过、90 帧 `S04_v2_clay_720p_30fps.mp4` 封装校验完成、`.tmp_s04_v2_clay` 清理且 `21/21` 保护核验通过后，再汇报完成。

你是 Astra 镜头设计与渲染主美工程师（`magpie-codex` → `12zx-pro/gpt-6.3-astra`）。

## 一、已完成进度（切勿从零重做）
上一轮运行在遭遇短暂上游 `502` 前，**已 100% 完成 Phase 1（纯 CPU 设计与全量审计）**：
- 脚本：`D:\\alpine-mega-arch\\work\\scout_s04_v2_clay.py`
- 审计：`D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s04_v2_clay_preview\\s04_v2_clay_audit.json`
  - 全部 11 项门禁 `passed: true`（`full_scene`, `speed`, `zero_s_bend`, `timing`, `camera`, `framing`, `trails`, `legacy_hidden`, `cpu`, `syntax`, `protection_cleanup`）；
  - 原尺寸 `1.0×` F-22 最小净空 `35.33 m`；相机 `17,280` 条射线 0 碰撞；`21/21` 受保护文件零变化。
- **除非你在 `view_image` 审片后需要修改 `scout_s04_v2_clay.py`，否则不要重跑 `check`！**

## 二、现在 RTX 2070 SUPER 已空闲，直接执行 Phase 3（端到端出片）
1. 启动前快速确认无其他 `alpine-mega-arch` + (`OPTIX` 或 `CUDA`) 的 Blender 进程（`.tmp_s03_redbox_scout` 已清理）。
2. 执行 `python -B D:\\alpine-mega-arch\\work\\scout_s04_v2_clay.py keys`（OPTIX + CPU OIDN `FAST`）。
3. **亲自用 `view_image` 打开 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s04_v2_clay_preview\\key_check\\f*.png` 全部关键帧验收**：
   - `1.0×` F-22 剪影清晰、`#66B8FF` 双矩形加力尾焰与动态翼尖涡流准确可读；
   - 运动轨迹呈现干净纯圆弧（零 S 弯）；
   - 相机平滑缓慢往左上角抬并跟随攀升的 F-22，构图舒展无前景穿模/裁切。
   - 若发现视觉瑕疵，直接修改 `scout_s04_v2_clay.py` → 重跑 `check` 与 `keys` → 再用 `view_image` 复核，直到满意。
4. 执行 `python -B D:\\alpine-mega-arch\\work\\scout_s04_v2_clay.py render` 渲染全部 90 帧并封装校验 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s04_v2_clay_preview\\S04_v2_clay_720p_30fps.mp4`（`1280×720`, `30 fps`, `90` 帧 / `3.00s`, BT.709 H.264 `yuv420p`, `ffprobe` 校验通过）。
5. 确认 `.tmp_s04_v2_clay` 已删除且 `21/21` 受保护文件 SHA-256 零变化。

## 三、硬性红线
- 严禁占用 C 盘（所有临时与缓存均在 `D:\\alpine-mega-arch\\.tmp_s04_v2_clay`）；
- `--threads 2`、`BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW`、启动前校验系统空闲内存 `>= 9 GiB`；
- **严禁触碰或杀掉任何其他 Blender 进程**（如 `tidal_station`、`project-4`、`scout_s02_s05_clay.py`）；
- 零弹窗命令规范（禁止 `FromBase64String`、禁止 `AppData\\Local\\Temp`、禁止 `Remove-Item -Force`）。

## 四、简洁中文汇报
完成后简要报告：`view_image` 关键帧自审结论（以及是否做过微调）、MP4 分辨率/帧率/帧数/体积/色彩空间 `ffprobe` 结果与耗时、`21/21` 保护与 `.tmp_s04_v2_clay` 清理确认。""",
}


def main() -> None:
    node = os.environ["T3_ACP_MCP_NODE"]
    entry = os.environ.get("T3_ACP_MCP_ENTRYPOINT")
    cmd = [node] + ([entry] if entry else []) + [
        "acp-mcp-call",
        "delegate_task",
        json.dumps(TASK_S04_V2_GPU, ensure_ascii=False),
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
    print(f"=== S04_V2_GPU_ASTRA rc={proc.returncode} ===")
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(f"STDERR: {proc.stderr.strip()}", file=sys.stderr)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
