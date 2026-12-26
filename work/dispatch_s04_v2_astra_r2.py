"""Dispatch R22.3 S04 v2 end-to-end (execute-to-completion) to Astra (magpie-codex 12zx-pro xhigh)."""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

TASK_S04_V2_R2 = {
    "clientRequestId": "r22-3-s04-f22-arc-follow-astra-gpu-02",
    "mode": "async",
    "role": "implementation",
    "title": "R22.3 S04改版：换F-22 + 消除左桥臂S弯纯线性圆弧 + 运镜慢抬左上跟随（12zx-pro Astra 端到端执行出片）",
    "target": {
        "providerInstanceId": "magpie-codex",
        "model": "12zx-pro/gpt-6.3-astra",
        "options": {
            "reasoningEffort": "xhigh",
            "serviceTier": "priority",
        },
    },
    "task": """【严禁提前结束】上一轮子代理只读完参考文件、写了一段规划就提前退出（未落盘代码也未渲染）。本轮严禁在未完成交付前结束回复！你必须连续执行到底：真正落盘 `D:\\alpine-mega-arch\\work\\scout_s04_v2_clay.py` → `py_compile` 与纯 CPU `check` 全通过 → 等待 GPU 门禁放行 → OPTIX 渲完 `keys` 并亲自 `view_image` 看图自审 → 渲完 90 帧并封装校验 `S04_v2_clay_720p_30fps.mp4` → 清理 `.tmp_s04_v2_clay` 与 21/21 保护校验通过后，再汇报完成。

你是 Astra 镜头设计与渲染主美工程师（`magpie-codex` → `12zx-pro/gpt-6.3-astra`）。本任务由你**端到端全权把控**：脚本设计、纯 CPU 净空与数学单调性审计、等显卡空闲、OPTIX 关键帧 `view_image` 看图自审与迭代，直到 90 帧 720p 白模 MP4 封装验收通过。

## 一、用户原话
- *“04：我不知道飞机为什么要在这里小拐弯一下，动线是线性圆弧，运镜是慢慢往左上角抬，去跟随飞机，然后把飞机换成F22”*
- *“按你已定位的左桥臂 S 弯直接改”*
- *“镜头设计的活渲染还是交个astra别让他写脚本然后dp渲染了，都让他把控，我定稿了才能使用dp渲染”*

## 二、必读参考（先看再写，切勿覆盖旧脚本）
1. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\r22_3_overhaul_coords.json` 中的 `S04` 节：已精确量化 `ARC` 在 `d=22..161` 处的 S 型拐弯（`x` 序列 `-16.9 → -17.2 → -21.6 → -21.1 → -20.9 → -31.8`，一阶导数 3 次变号、曲率 3 次变号且 `d=103` 处出现 C2 跳变）。
2. `D:\\alpine-mega-arch\\work\\scout_s04_3s_clay.py`：参考 S04 机位锚点、源帧 `235..310`（`90` 帧 / `3.00s` @ `30fps`）、白模光照/世界节点与过顶激波时刻（**严禁覆盖 `scout_s04_3s_clay.py`**，新脚本落盘在 `D:\\alpine-mega-arch\\work\\scout_s04_v2_clay.py`）。
3. `D:\\alpine-mega-arch\\work\\scout_s06_v2_clay.py` 或 `D:\\alpine-mega-arch\\work\\scout_s03_3s_clay.py`：参考 `MX_f22_raptor_clay.blend` 资产追加、`#2D3644` 哑光机身、`#66B8FF` 双矩形加力尾焰，以及带 `Open/Centre/Close` 形态键的动态翼尖冷凝涡流写法。

## 三、三大核心改版规格
1. **换装 `F-22 Raptor Clay`**：
   - 调用 `driver_remove` 后彻底隐藏 `Kestrel.0` 及其全部子对象（`hide_render=True, hide_viewport=True`），去掉旧 Kestrel 尾锥与旧涡流丝带。
   - 追加 `MX_f22_raptor_clay.blend` 中 `F22 / Raptor Clay`（根 `F22_Raptor_Root`，`+X nose / +Y port / +Z up`）。优先采用 `1.0×` 原尺寸（`18.92×13.56×5.08 m`），前提是全场景 BVH 净空 `≥ 8 m`；若桥面通道过窄，允许降至 `0.70×`（`13.244×9.492×3.556 m`），并在审计 JSON 与汇报中明确记录所选比例及实测最小净空。
   - 装配双矩形 `#66B8FF` 蓝色加力尾焰 + 严格锚定真实 F-22 翼尖的动态冷凝涡流带（随快门形变平滑模糊）。
2. **彻底消除 S 弯：纯单调线性圆弧（ZERO S-kink）**：
   - 将原 `ARC` 替换为数学上绝对干净的 **直线高速逼近 → 单一恒曲率平面圆弧拉起**（向**左上高空**平滑弯转攀升），在可见段 `d ∈ [-40, 320]` 内**横向曲率零变号、零反弯拐点、零 S 弯**。
   - 在审计 JSON 中给出数值证明：转向段内横向一阶导/曲率零变号（或明确为恒定曲率圆弧参数方程）、平滑协调滚转角、连续高速运动、全 `90` 帧 × 快门边缘（开/中/闭）对全量评估态巨构 BVH **0 碰撞**（最小实体净空 `≥ 6.0 m`）。
3. **运镜慢抬往左上角跟随（`慢慢往左上角抬，去跟随飞机`）**：
   - 保留桥面 dolly 起幅 + 飞机掠过瞬间克制的激波反应，随后平滑舒缓地**缓慢向左摇（yaw）并稳步上仰（pitch）**去跟随攀升的 F-22 飞入左上高空（告别旧版近乎僵死的 `1.8° yaw / 0.94° pitch`，也不要急甩）。
   - 保证相机平滑连续（四元数半球连续、低角加速度、`SolidRays` 全程 0 碰撞），让 F-22 在拉起离去阶段始终优雅落在左上/中左黄金构图区。

## 四、交付物与三阶段端到端执行（严禁抢显存）
交付物：
- `D:\\alpine-mega-arch\\work\\scout_s04_v2_clay.py`（支持 `check` / `keys` / `render`）
- `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s04_v2_clay_preview\\s04_v2_clay_audit.json`
- `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s04_v2_clay_preview\\key_check\\f*.png`（`6–8` 张关键帧，覆盖入画前、掠过、弧线中段拉起、左上跟随出画）
- `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s04_v2_clay_preview\\S04_v2_clay_720p_30fps.mp4`（`1280×720`, `30 fps`, `90` 帧 / `3.00s`, BT.709 H.264 `yuv420p`，通过 `ffprobe` 校验）

执行阶段：
- **Phase 1（纯 CPU 设计与全量审计）**：编写 `scout_s04_v2_clay.py`，通过 `py_compile`，并在纯 CPU（`CUDA_VISIBLE_DEVICES=-1`, `--threads 2`, `BELOW_NORMAL_PRIORITY_CLASS`）下运行 `check`，确认 0 碰撞、纯圆弧零 S 弯证明、左上慢抬 NDC 轨迹、`21/21` 受保护文件零变化。
- **Phase 2（强制等 GPU 空闲门禁，启动任何 OPTIX 渲染前必跑！）**：目前可能还有 `S03 RedBox`（`.tmp_s03_redbox_scout`）正在 RTX 2070 SUPER 上收尾。在运行 `keys` 或 `render` 前，用 Python 每 10 秒检查一次直到**同时满足**：
  1. `D:\\alpine-mega-arch\\.tmp_s03_redbox_scout` 不存在；
  2. 没有任何 `blender.exe` 命令行同时包含 `alpine-mega-arch` 与（`OPTIX` 或 `CUDA`）。
  **严禁触碰或杀掉任何其他 Blender 进程**（包括 `tidal_station_final.blend`、`project-4`、`scout_s03_redbox_fpv_480p.py`、`scout_s02_s05_clay.py`）。
- **Phase 3（OPTIX `keys` + `view_image` 自审 + 90 帧 `render`）**：等显卡空闲后渲染 `keys`（`1280×720`, `8 spp`, OPTIX + CPU OIDN `FAST`），**亲自用 `view_image` 检视全部关键帧**（确认 F-22 轮廓/双尾焰/涡流清晰、纯圆弧零 S 弯、左上慢抬跟拍自然、无前景穿模或裁切）；若有问题立刻调优重验，过关后渲染全部 `90` 帧并封装校验 `S04_v2_clay_720p_30fps.mp4`。

## 五、硬性环境、存储与基线红线
1. **严禁占用 C 盘**：全部临时目录与缓存环境变量（`TEMP`, `TMP`, `TMPDIR`, `HOME`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, `XDG_CACHE_HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `BLENDER_USER_RESOURCES`, `BLENDER_USER_CONFIG`, `BLENDER_USER_DATAFILES`, `BLENDER_USER_SCRIPTS`, `BLENDER_USER_EXTENSIONS`, `BLENDER_USER_CACHE`, `OPTIX_CACHE_PATH`, `CUDA_CACHE_PATH`, `OIIO_CACHE_PATH`, `PYTHONPYCACHEPREFIX`, `NUMBA_CACHE_DIR`, `__GL_SHADER_DISK_CACHE_PATH`）全部重定向至 `D:\\alpine-mega-arch\\.tmp_s04_v2_clay`；收尾用 Python `shutil.rmtree` 清理并断言 `not TMP.exists()`。
2. **Blender 资源门限**：`--threads 2`、`BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW`、启动前校验系统空闲内存 `>= 9 GiB`。
3. **只读保护基线（21/21 零修改）**：只读打开 `MX_assets_r22_1_master_30fps.blend` 与 `MX_f22_raptor_clay.blend`，前后核验 `21/21` 受保护文件 SHA-256 + bytes + mtime_ns 零变化。
4. **零弹窗命令规范**：禁止 `FromBase64String`、禁止 `AppData\\Local\\Temp` 写删链、禁止 `Remove-Item -Force`。

## 六、简洁中文汇报
全部交付物落盘验收完成后再简要报告：F-22 缩放比例/尺寸与最小 BVH 净空、纯圆弧零 S 弯数学指标、左上慢抬跟拍角度与 NDC 轨迹、`view_image` 关键帧自审结论、MP4 校验参数/体积/耗时、`21/21` 保护及 `.tmp_s04_v2_clay` 清理确认。""",
}


def main() -> None:
    node = os.environ["T3_ACP_MCP_NODE"]
    entry = os.environ.get("T3_ACP_MCP_ENTRYPOINT")
    cmd = [node] + ([entry] if entry else []) + [
        "acp-mcp-call",
        "delegate_task",
        json.dumps(TASK_S04_V2_R2, ensure_ascii=False),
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
    print(f"=== S04_V2_ASTRA_R2 rc={proc.returncode} ===")
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(f"STDERR: {proc.stderr.strip()}", file=sys.stderr)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
