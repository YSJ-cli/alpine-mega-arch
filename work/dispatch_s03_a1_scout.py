"""Dispatch S03 Plan A1 human first-person 480p clay scout (2 frames) via acp-mcp-call."""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

PAYLOAD = {
    "clientRequestId": "r22-3-s03-a1-fpv-scout-480p-01",
    "mode": "async",
    "role": "implementation",
    "title": "S03 方案A1（B07正下方悬空检修栈道）人类第一人称480p白模探景2张（CO·12zx plus）",
    "target": {
        "providerInstanceId": "codex",
        "model": "12zx-plus/gpt-6.3-astra",
        "options": {
            "reasoningEffort": "max",
            "serviceTier": "priority",
        },
    },
    "task": """你是 Astra 探景与建模渲染工程师（`12zx-plus/gpt-6.3-astra`）。用户已确认选定 **S03 方案 A1（B07 正下方悬空检修栈道）**，要求你先挑好 A1 人类第一人称位置，并渲染 **2 张 `854×480`（480p）OPTIX 白模静帧**供用户拍板位置。

## 硬性隔离、资源与安全红线
1. **单卡安全**：当前其余 3 条子代理全部为纯 CPU（`CUDA_VISIBLE_DEVICES=-1`），RTX 2070 SUPER 完全空闲，允许你仅用 OPTIX 渲染这 **2 张** `854×480` 8 spp 白模静帧（预计 GPU 仅需十几秒）。
2. **严禁占用 C 盘**：
   - 所有临时目录、Blender 配置与缓存环境变量（`TEMP`, `TMP`, `TMPDIR`, `HOME`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, `XDG_CACHE_HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `BLENDER_USER_RESOURCES`, `BLENDER_USER_CONFIG`, `BLENDER_USER_DATAFILES`, `BLENDER_USER_SCRIPTS`, `BLENDER_USER_EXTENSIONS`, `BLENDER_USER_CACHE`, `OPTIX_CACHE_PATH`, `CUDA_CACHE_PATH`, `OIIO_CACHE_PATH`, `PYTHONPYCACHEPREFIX`, `NUMBA_CACHE_DIR`, `__GL_SHADER_DISK_CACHE_PATH`）全部重定向至 `D:\\alpine-mega-arch\\.tmp_s03_a1_scout`。
   - 结束时用 Python `shutil.rmtree` 清理 `D:\\alpine-mega-arch\\.tmp_s03_a1_scout` 并确认不存在。
   - **绝不可触碰** `.tmp_s01_v2`、`.tmp_s02_s05_clay`、`.tmp_s06_v2`、`.tmp_s03_clay` 或任何其他正在运行的 Blender 进程。
3. **CPU 与内存礼貌**：Blender 参数带 `--threads 2`，进程标志 `BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW`。启动 Blender 前检查 `free_ram_gib >= 10.0`（若不足，每 5 秒重试一次，最多等待 120 秒）。
4. **零弹窗命令规范**：禁止 PowerShell `FromBase64String`、禁止 `AppData\\Local\\Temp` 写删链、禁止 `Remove-Item -Force`。脚本明文写在 `D:\\alpine-mega-arch\\work\\scout_s03_a1_fpv_480p.py`。
5. **严格只读保护基线（21/21 项零修改）**：
   - 只读打开 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\MX_assets_r22_1_master_30fps.blend` 与 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\MX_f22_raptor_clay.blend`（期望 SHA-256 `fe951ee562adbec98012a03b4e8c0daa624b0202d3c15e4ce3ec964bde3041a9`）。
   - 前后断言 SHA-256 + bytes + mtime_ns 零变化：`r22_1_protected.json['before']` 17 项 + `MX_assets_r22_1_master_30fps.blend` + `work/r22_pipeline.py` + `work/render_trailer_r22.py` + `MX_f22_raptor_clay.blend`（共 21 项）。严禁修改任何 `.blend` 或既有生产脚本。

## 施工步骤与画面要求

### Step A — 探测 B07 正下方真实钢构底面（`frame = 286`）
- 隐藏全部体积雾、雪粒、`r22_atmosphere`、旧版空中飞机（`Kestrel.*`, `Tern`, `Pika*`, `Atlas_Freight` 等，可参考 `scout_s03_3s_clay.py` 的 `weather()` 与 `hide()`）及前景雪脊 `R21 / OTS Foreground Ridge`。
- 用 BVH / `SolidRays` 精确探测 `B 07` 机库与南桥臂下方真实评估态钢桁架/主梁底面（`X ∈ [-120, -40], Y ∈ [-470, -350], Z ∈ [55, 88]`；`B 07` 门面大致在 `X≈-65, Y≈-384, Z≈80–95 m`），选定一处**真实挂靠稳固、零悬空**且兼具以下两大视线的最优站位：
  1. **仰望视线无遮挡**：能雄伟看到**中央主塔 `(0, 0, 308)` 及两侧巨拱肋**，同时头顶/右上带到 `B 07` / 南桥臂的震撼钢铁腹腔；
  2. **俯追视线无遮挡**：低头/甩镜越过护栏可直接望入**桥底万丈峡谷深渊**，能干净拍到 F-22 贴桥底钻向深谷。

### Step B — 内存中构建贴合钢构的人尺悬空检修栈道（`R22.3 / A1 Under-B07 Catwalk`）
- 顶部用钢吊杆与斜撑梁**真实向上锚定插入**探测到的桥底钢梁底面（严禁悬浮）。
- 栈道本体：宽约 `2.0 m` × 长 `10–12 m`，槽钢/工字钢边缘纵梁、防滑格栅/条纹踏板、高 **`1.10 m`** 的工业管式安全扶手 + 中横杆 + 踢脚板（kick-plate）+ 每 `1.5 m` 一根立柱 + 两个紧凑角部警示灯桩。
- 白模材质区分（确保 480p 一眼看清人体尺度锚点）：
  - 环境/桥体/山体：浅霜白模 `(.68, .71, .75)`（AO Distance `4.0`, Roughness `0.55`）；
  - 前景 A1 栈道与护栏：略深冷灰钢白模 `(.40, .44, .50)`，与浅背景形成锐利剪影对比！
  - F-22 机体：深板岩灰 `#2D3644` + 冰蓝双矩形加力尾焰 `#66B8FF`（与 `scout_s03_3s_clay.py` 同款质感）。

### Step C — 人类第一人称机位（眼高 `= 栈道踏板 Z + 1.65 m`）渲染 2 张 `854×480` OPTIX 白模图
- 输出目录：`D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s03_a1_fpv_scout\\`
- 渲染设置：Cycles `OPTIX` GPU（`NVIDIA GeForce RTX 2070 SUPER`），**`854×480`**，`8 spp`，`adaptive_threshold=0.05`，CPU `OPENIMAGEDENOISE` `FAST`，`tile_size=512`，`AgX - Medium High Contrast`，`exposure=+0.22`，天光 `(.68,.79,.96)` 强度 `.72` + 太阳光 `energy=3.25`。关闭运动模糊（静帧探景要锐利看清位置和护栏结构）。
- **图 1：`A1_fpv_01_look_up_tower.png`（第一人称起幅仰望位）**：
  - 站在 A1 栈道安全护栏内，严格人眼高度 **`Z_deck + 1.65 m`**，`lens = 20 mm`（36 mm 水平画幅，`shift=0`），64 射线净空 `> 0.35 m`。
  - 朝向主塔与巨拱仰拍，画面必须同时呈现：**(a)** 下缘/一角清晰带出栈道防滑踏板与工业护栏（一眼确认“人站在这儿”）；**(b)** 顶部/侧面压着 B07 / 南桥臂巨型钢构底面；**(c)** 峡谷对岸宏伟的中央主塔与飞拱主体清晰无遮挡！
- **图 2：`A1_fpv_02_whip_chase_abyss.png`（同站位甩镜追机位 · 含 F-22 掠过钻桥底）**：
  - 同一 A1 栈道上向后/侧仅退 `≤ 0.6 m`（眼高 `1.55–1.65 m`，`lens = 22 mm`），向下侧方跨过护栏甩向桥底峡谷深渊。
  - 从 `MX_f22_raptor_clay.blend` 追加 `F22 / Raptor Clay`（`0.70×` 缩放，尺寸 `13.244 × 9.492 × 3.556 m`），摆在栈道前方/斜下方约 **`45–80 m`** 正在俯冲钻入桥拱底部的清晰位置（BVH 实测与桥体和栈道净空 **`≥ 6.0 m`**），让用户一眼同时确认护栏站位、深渊俯视感以及 F-22 相对尺度！

## 验收与汇报
1. 将两张 PNG 渲染落盘后，用纯 Python 检查 PNG 非空、分辨率 `854×480` 与亮度均值/P10/P95（若过暗、被钢梁挡死或构图偏差，请在本次任务内直接微调机位重渲这两张快图，直到两张构图都清晰震撼！）。
2. 写入审计报告 `D:\\alpine-mega-arch\\outputs\\Alpine_Transit_30s\\trailer_r22\\s03_a1_fpv_scout\\s03_a1_fpv_scout_report.json`（含探测到的桥底梁锚点坐标、栈道世界包围盒、两机位位置/四元数/焦距/射线净空、F-22 位姿与净空、21/21 受保护文件 SHA-256 零变化、`.tmp_s03_a1_scout` 已清理）。
3. 返回简洁中文汇报：两张 PNG 完整路径与字节数、A1 栈道精确世界坐标与挂靠构件名、两机位参数与 F-22 净空摘要，方便主控立刻审图并发给用户。""",
}


def main() -> None:
    node = os.environ["T3_ACP_MCP_NODE"]
    entry = os.environ.get("T3_ACP_MCP_ENTRYPOINT")
    cmd = [node] + ([entry] if entry else []) + [
        "acp-mcp-call",
        "delegate_task",
        json.dumps(PAYLOAD, ensure_ascii=False),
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
    print(f"rc={proc.returncode}")
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(f"STDERR: {proc.stderr.strip()}", file=sys.stderr)
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
