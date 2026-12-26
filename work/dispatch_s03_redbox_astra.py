"""Dispatch S03 Red-Box protruding cantilever FPV 480p scout end-to-end to Astra (design + OPTIX render + self-review)."""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

TASK_S03_REDBOX = {
    "clientRequestId": "r22-3-s03-redbox-fpv-astra-gpu-01",
    "mode": "async",
    "role": "implementation",
    "title": "S03 红框挑梁平台第一人称无遮挡白模探景 2张（Astra 全权把控设计+OPTIX渲染+自审验收）",
    "target": {
        "providerInstanceId": "codex",
        "model": "12zx-plus/gpt-6.3-astra",
        "options": {
            "reasoningEffort": "max",
            "serviceTier": "priority",
        },
    },
    "task": """你是 Astra 镜头设计与渲染主美工程师（`12zx-plus/gpt-6.3-astra`）。本任务**端到端全权交给你把控**：你负责机位与构图设计、脚本修改、直接上 RTX 2070 SUPER 跑 OPTIX 渲染、**自己看图审片验收并迭代**，直到两张 480p 探景图完全干净无遮挡、可以直接给用户定夺。

## 一、用户原话与视觉参考（必看）
- 请直接查看用户标绘的参考截图：`C:\\Users\\83871\\.t3\\userdata\\attachments\\mcp-launch-d1f742e48886311c521c8413626837091cc557584cf72f96b18239ee4ef0ad17-f932ccc4-f8b7-474e-a99f-44189b9379e0.png`
  - **红框**：西桥臂南侧突出的悬挑平台。
  - **绿线**：飞机从左下高速掠过平台前缘，呈**线性圆弧 steeply 拉起**冲向高处开阔天空。
- 用户原话：
  - *“对的做一个，我希望视野不要被大片遮挡，人物在凸出的这个挑梁平台上，看着飞机呈现线性圆弧拉起高处极速飞过”*
  - *“这有遮挡呀”*
  - *“镜头设计的活渲染还是交个astra别让他写脚本然后dp渲染了，都让他把控，我定稿了才能使用dp渲染”*

## 二、既有草稿与已知待修点（可供你直接继承或重构）
可参考现有脚本 `D:\\alpine-mega-arch\\work\\scout_s03_redbox_fpv_480p.py`：
- 已实测反投 `M06  /  The crossing @ f680` 红框 bounds `u=[0.5003, 0.6031], v=[0.2271, 0.3812]`（Blender 左下角原点归一化），主簇命中范围 `X=[-393.4, -293.59], Y=[-139.43, -33.67], Z=[70.23, 116.95]`。
- 此前 `probe` 已扫出 `244` 个全视锥零遮挡点（顶部如 `[-292..-306, -138..-136, 86.7..87.1]`，`drop_m=30.0 m`，`Cam1 upper_min=104.8..109.3 m`，`Cam2 upper_min=120.0 m`，无 `<30 m` 遮挡）。
- **两个已知缺陷需要你亲自修干净并在成图上亲眼确认**：
  1. 此前 `top=[-292, -138, 86.68]` 的 `rail_segments` 为空；请结合实景构图判断是否选用旁边的 `Ochre` 宽平台唇边或极细护栏（`22–26 mm` 管径、高 `1.00 m`，绝不要实心墙/矮墩/顶梁），只放在画面底部 `10%–15%` 内锚定人类身高尺度，绝不遮挡视野。
  2. 此前草稿的 `f22_trail_tail` 投射在 `u=1.29, v=0.86`（跑到了画面右后上方，飞向反了！）。请确保 F-22 与弧线尾迹严格呈现 **左下 → 右上** 掠过挑梁平台唇边并高高拉起冲入主塔与 B07 之间的开阔高空（注意机尾弧线尾迹必须在机身后左下方清晰可见，不要飞出画外右后方！）。
- 请注意磁盘上现有同名 `RedBox_fpv_*.png` 是**更早一版有严重灰色箱体遮挡的作废旧图**，本次必须用全新无遮挡渲染覆盖。

## 三、交付物与自审硬标准（必须亲眼看图验收后再汇报）
1. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s03_redbox_fpv_scout\\RedBox_fpv_01_platform_vista.png`（`854×480`, `8 spp`, OPTIX + CPU OIDN `FAST`）
   - 站在红框突出挑梁平台外唇 `1.65 m` 人眼高度望向中央主塔、拉索与峡谷；
   - **大片开阔无遮挡**：绝不允许出现大灰箱/墙体/栏板遮挡视野，仅允许画面下方约 `10%–15%` 处有干净的平台边缘/极细护栏提示人类立足点。
2. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s03_redbox_fpv_scout\\RedBox_fpv_02_f22_arc_pullup.png`（`854×480`, `8 spp`, OPTIX + CPU OIDN `FAST`）
   - 无遮挡的高空/峡谷视野中，**`1.0×` 原尺寸 F-22**（`18.92×13.56×5.08 m`，来自 `MX_f22_raptor_clay.blend`）剪影大而清晰锐利（投影宽度约 `14%–30%`，`≥12 m` BVH 净空），从**画面左下掠过挑梁平台外缘，沿纯恒曲率圆弧陡峭拉起冲向右上方开阔高空**；
   - 蓝色矩形加力尾焰 + 两条**顺圆弧向机身后左下方自然弯延**的翼尖冷凝涡流清晰可读。
3. `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s03_redbox_fpv_scout\\s03_redbox_fpv_scout_report.json`
   - 完整记录站位坐标与命中物体、双机位全视锥遮挡统计、F-22 圆弧参数/距离/净空/屏幕投影范围/尾迹起止 NDC、渲染统计、`tmp_cleaned: true`、`21/21` 受保护文件零修改。
4. **必须自审迭代**：渲染完成后请亲自读取/检视两张 PNG；若任一帧出现前景大块遮挡、飞机太小/背向像黑点、尾迹方向不对或护栏碍眼，请自己调整并重渲，直到两张图你满意为止。

## 四、硬性环境、资源与基线红线
1. **单卡专属**：当前 RTX 2070 SUPER 空闲，仅归本任务独占；**严禁触碰或杀掉任何其他 Blender 进程**（如 `tidal_station_v2.blend` 或正在跑纯 CPU 审计的 `scout_s02_s05_clay.py`）。
2. **Blender 参数与内存门槛**：`--threads 2`、`BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW`、`--cycles-device OPTIX`、CPU OIDN `FAST`，启动前校验系统空闲内存 `>= 9 GiB`。
3. **严禁占用 C 盘**：所有临时目录与缓存环境变量（`TEMP`, `TMP`, `TMPDIR`, `HOME`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, `XDG_CACHE_HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `BLENDER_USER_RESOURCES`, `BLENDER_USER_CONFIG`, `BLENDER_USER_DATAFILES`, `BLENDER_USER_SCRIPTS`, `BLENDER_USER_EXTENSIONS`, `BLENDER_USER_CACHE`, `OPTIX_CACHE_PATH`, `CUDA_CACHE_PATH`, `OIIO_CACHE_PATH`, `PYTHONPYCACHEPREFIX`, `NUMBA_CACHE_DIR`, `__GL_SHADER_DISK_CACHE_PATH`）全部重定向至 `D:\\alpine-mega-arch\\.tmp_s03_redbox_scout`；异常退出前先打印 `blender.log` 尾部再 `shutil.rmtree(TMP)`，收尾断言 `not TMP.exists()`。
4. **只读保护基线（21/21 零修改）**：只读打开 `MX_assets_r22_1_master_30fps.blend` 和 `MX_f22_raptor_clay.blend`，前后核验 `21/21` 受保护文件 SHA-256 + bytes + mtime_ns 零变化。
5. **零弹窗命令规范**：禁止 `FromBase64String`、禁止 `AppData\\Local\\Temp` 写删链、禁止 `Remove-Item -Force`。

## 五、汇报内容
完成后返回简洁中文报告：最终站位坐标与对应平台物体、护栏处理、两帧全视锥零遮挡验证、F-22 圆弧拉起参数（距离/尺寸占比/尾迹 NDC/最小净空）、你亲自看图审片的结论、渲染耗时、以及 `21/21` 保护与 `.tmp_s03_redbox_scout` 清理确认。""",
}


def main() -> None:
    node = os.environ["T3_ACP_MCP_NODE"]
    entry = os.environ.get("T3_ACP_MCP_ENTRYPOINT")
    cmd = [node] + ([entry] if entry else []) + [
        "acp-mcp-call",
        "delegate_task",
        json.dumps(TASK_S03_REDBOX, ensure_ascii=False),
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
    print(f"=== S03_REDBOX_ASTRA rc={proc.returncode} ===")
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(f"STDERR: {proc.stderr.strip()}", file=sys.stderr)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
