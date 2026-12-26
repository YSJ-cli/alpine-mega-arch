"""Dispatch R22.3 S03 v2 full 3.00s reversed-pan Red-Box shot (图2雪谷→从右往左甩镜→追1.0x F-22冲向图1中央主塔高空) end-to-end to Astra (magpie-codex 12zx-pro xhigh)."""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

TASK_S03_V2_3S = {
    "clientRequestId": "r22-3-s03-v2-redbox-3s-reverse-astra-gpu-01",
    "mode": "async",
    "role": "implementation",
    "title": "R22.3 S03改版3秒完整版：红框Ochre挑梁反方向（图2雪谷→从右往左甩镜→追1.0x F-22纯圆弧拉起冲向主塔高空，12zx-pro Astra端到端出片）",
    "target": {
        "providerInstanceId": "magpie-codex",
        "model": "12zx-pro/gpt-6.3-astra",
        "options": {
            "reasoningEffort": "xhigh",
            "serviceTier": "priority",
        },
    },
    "task": """【严禁提前结束】必须连续执行到底：编写落盘 `D:\\alpine-mega-arch\\work\\scout_s03_v2_redbox_3s_clay.py` → `py_compile` 与纯 CPU 全量 BVH 审计全通过 → 等待 GPU 门禁放行 → OPTIX 渲完 8 张关键帧并亲自 `view_image` 看图自审（若有瑕疵立即微调重验）→ 渲完 90 帧并封装校验 `S03_v2_redbox_3s_clay_720p_30fps.mp4` → 清理 `.tmp_s03_v2_redbox` 并核验 `21/21` 保护零变化后，再汇报完成。

你是 Astra 镜头设计与渲染主美工程师（`magpie-codex` → `12zx-pro/gpt-6.3-astra`）。

## 一、用户拍板的镜头方向（反过来：图 2 → 从右往左甩镜 → 图 1）
用户原话：
- *“对的做一个，我希望视野不要被大片遮挡，人物在凸出的这个挑梁平台上，看着飞机呈现线性圆弧拉起高处极速飞过”*
- *“03我想反过来”*
- *“镜头设计的活渲染还是交个astra别让他写脚本然后dp渲染了，都让他把控，我定稿了才能使用dp渲染”*

**必看参考图与只读文件（切勿覆盖既有脚本！）**：
- 用户全景标绘（红框=突出挑梁平台；绿线=从前景峡谷掠过红框拉向主塔/高拱）：`C:\\Users\\83871\\.t3\\userdata\\attachments\\mcp-launch-d1f742e48886311c521c8413626837091cc557584cf72f96b18239ee4ef0ad17-f932ccc4-f8b7-474e-a99f-44189b9379e0.png`
- 用户红箭头反向示意：`C:\\Users\\83871\\.t3\\userdata\\attachments\\mcp-launch-d1f742e48886311c521c8413626837091cc557584cf72f96b18239ee4ef0ad17-3c9615a7-1d5e-4247-8e07-e78aac32949e.png`
- 已验收站位报告与 480p 探景脚本（只读参考）：`D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s03_redbox_fpv_scout\\s03_redbox_fpv_scout_report.json` 与 `D:\\alpine-mega-arch\\work\\scout_s03_redbox_fpv_480p.py`
- F-22 3 秒运动模糊/动态翼尖涡流/BVH 审计参考（只读）：`D:\\alpine-mega-arch\\work\\scout_s03_3s_clay.py` 与 `D:\\alpine-mega-arch\\work\\scout_s06_v2_clay.py`

## 二、精确艺术与空间规格（`3.00s` / `90` 帧 @ `30 fps`，`1280×720`，`shutter=0.21`）
1. **立足点与极细护栏（全程零大块前景遮挡）**：
   - 站在已验证无遮挡的红框 **`Ochre` 挑梁平台外唇 `[-296.0, -136.0, 87.086]`**，人眼高度 `1.65 m`（`Z ≈ 88.74 m`），`20 mm` 镜头（`36 mm` 水平画幅）。
   - 仅保留极细腰高钢护栏（`22–26 mm` 管径、高 `1.00 m`，**绝不要实心箱/墙/顶梁**）锚定人类站位；整段 3 秒摇镜期间上部 75%（`v >= 0.25`）必须保持零大块前景遮挡。
2. **三拍情绪节奏（从右往左逆时针甩镜 `图 2 → 图 1`）**：
   - **`0.0–0.85s`（起幅，图 2 方向）**：面向**西南雪山峡谷开阔空域**，带克制真实的极地手持呼吸与顶风微晃。
   - **`0.85–1.35s`（峡谷暴冲与贴脸掠过）**：**`1.0×` 原尺寸 F-22**（`18.92×13.56×5.08 m`，来自 `MX_f22_raptor_clay.blend`，`#2D3644` 机身 + `#66B8FF` 双矩形加力尾焰 + 两条带 `Open/Centre/Close` 形态键的动态弯曲翼尖冷凝涡流）从西南峡谷高速拉升冲出，在挑梁平台外缘前侧 **`~32–50 m` 近距呼啸掠过**（严格保持 `≥ 10 m` 全场景 BVH 净空！），触发真实干脆的手持音爆激波震颤与轻微人类后仰躲闪位移（`±0.15 m`，绝不跌落或穿模）。
   - **`1.35–3.00s`（逆时针从右往左甩镜追拍至图 1 主塔高空）**：摄影机顺畅地**从右往左逆时针甩镜并大幅上仰**，扫过南桥臂与悬索直指宏伟的**中央主塔与巨拱**；同时 F-22 沿**数学上绝对纯恒曲率的圆弧拉起轨道**（`R ≈ 260–380 m`，零 S 弯，高速 `360–500 m/s`，协调平滑滚转）高高冲入中央主塔与巨拱旁/上方的开阔高空，末尾略微超出人手追拍速度形成经典的“追丢”电影余韵。
3. **场景清理**：按 `scout_s03_3s_clay.py` 惯例隐藏旧飞行器（`Atlas_Freight`, `Kestrel.*`, `Pika*`, `Tern`；停泊 `Atlas` 可视构图保留或隐藏并注明）与所有天气/体积云/前景雪脊，呈现锐利干净的 AO 白模。

## 三、交付物与三阶段端到端执行（严禁抢显存）
交付物：
- `D:\\alpine-mega-arch\\work\\scout_s03_v2_redbox_3s_clay.py`（支持 `check` / `keys` / `render`）
- `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s03_v2_redbox_3s_clay\\s03_v2_redbox_3s_audit.json`
- `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s03_v2_redbox_3s_clay\\key_check\\f*.png`（`8` 张关键帧，覆盖雪谷起幅、入画、贴脸掠过、甩镜过索/桥臂、拉起近主塔、高空追丢收尾）
- `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s03_v2_redbox_3s_clay\\S03_v2_redbox_3s_clay_720p_30fps.mp4`（`1280×720`, `30 fps`, `90` 帧 / `3.00s`, BT.709 H.264 `yuv420p`，`ffprobe` 校验通过）

执行阶段：
- **Phase 1（纯 CPU 设计与全量 BVH 审计）**：编写 `scout_s03_v2_redbox_3s_clay.py`，通过 `py_compile`，纯 CPU（`CUDA_VISIBLE_DEVICES=-1`, `--threads 2`, `BELOW_NORMAL_PRIORITY_CLASS`）运行 `check`，严格校验：
  - `90 × 3 = 270+` 个 F-22 采样点对全量评估态实体/主索/夹具/护栏 **0 碰撞**、最小净空 **`≥ 10.0 m`**；
  - `90 × 64 = 5,760` 条相机 `SolidRays` **0 碰撞**，关键帧上部 75% 无大块前景遮挡；
  - 纯恒曲率圆弧（零 S 弯证明）、四元数半球连续、逆时针从右往左 yaw 方向数值确认；
  - `21/21` 受保护文件零变化。
- **Phase 2（强制等 GPU 空闲门禁，启动任何 OPTIX 渲染前必跑！）**：目前 `S04 v2`（`.tmp_s04_v2_clay`）正在 RTX 2070 SUPER 上运行。运行 `keys` 或 `render` 前，用 Python 每 10 秒轮询直到**同时满足**：
  1. `D:\\alpine-mega-arch\\.tmp_s04_v2_clay` 不存在；
  2. 没有任何 `blender.exe` 命令行同时包含 `alpine-mega-arch` 与（`OPTIX` 或 `CUDA`）。
  **严禁触碰或杀掉任何其他 Blender 进程**（如 `tidal_station`、`project-4`、`scout_s04_v2_clay.py`）。
- **Phase 3（OPTIX `keys` + `view_image` 自审 + 90 帧 `render`）**：渲染 8 张关键帧（`1280×720`, `8 spp`, OPTIX + CPU OIDN `FAST`），**亲自用 `view_image` 逐张检视全部 8 帧**，确认零大块前景遮挡、F-22 比例/尾焰/弯曲涡流清晰、**图 2 雪谷 → 从右往左甩镜 → 图 1 主塔高空**空间关系顺畅震撼；若有瑕疵立刻调整重验，过关后渲完全部 90 帧并封装校验 `S03_v2_redbox_3s_clay_720p_30fps.mp4`。

## 四、硬性红线
- 严禁占用 C 盘（全部临时与缓存重定向至 `D:\\alpine-mega-arch\\.tmp_s03_v2_redbox`，收尾用 Python `shutil.rmtree` 清理并断言 `not TMP.exists()`）；
- `--threads 2`、`BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW`、启动前校验系统空闲内存 `>= 9 GiB`；
- 只读打开 `MX_assets_r22_1_master_30fps.blend` 与 `MX_f22_raptor_clay.blend`，前后核验 `21/21` SHA-256 + bytes + mtime_ns 零变化；
- 零弹窗命令规范（禁止 `FromBase64String`、禁止 `AppData\\Local\\Temp`、禁止 `Remove-Item -Force`）。

## 五、简洁中文汇报
完成后报告：起幅/掠过/主塔拉起关键帧时间与 NDC、逆时针 yaw 跨度、F-22 速度/圆弧半径/最小 BVH 净空、`view_image` 8 帧自审结论、MP4 校验参数/体积/耗时、`21/21` 保护与 `.tmp_s03_v2_redbox` 清理确认。""",
}


def main() -> None:
    node = os.environ["T3_ACP_MCP_NODE"]
    entry = os.environ.get("T3_ACP_MCP_ENTRYPOINT")
    cmd = [node] + ([entry] if entry else []) + [
        "acp-mcp-call",
        "delegate_task",
        json.dumps(TASK_S03_V2_3S, ensure_ascii=False),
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
    print(f"=== S03_V2_3S_ASTRA rc={proc.returncode} ===")
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(f"STDERR: {proc.stderr.strip()}", file=sys.stderr)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
