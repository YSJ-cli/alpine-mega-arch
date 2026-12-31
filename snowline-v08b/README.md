# 雪线巨拱 · 联合 09B v08b

这是供 Blender 5.3.1 使用的累计工程，包含 EX23D 人物、10A R5 雪山、七件替换资产、07 镜云海、座舱水痕和 v08b 连续雪场。雪山 R6 尚处于方案阶段。后续编辑请另存新版本，渲染须另行确认。

## 在已有仓库中还原

在 D 盘的仓库根目录使用 PowerShell、Git LFS 和 Python 3.9 或更新版本。预留约 16 GB 空间，包含分卷、LFS 缓存和还原文件。只需本版本的分卷。使用稀疏检出时先将 `snowline-v08b` 纳入检出范围。

```powershell
$env:TEMP = $env:TMP = $env:TMPDIR = (Get-Location).Path
git lfs pull --include="snowline-v08b/parts/*.bin" --exclude="" origin
python -B snowline-v08b/restore.py --output D:/Snowline-v08b/09B_R3_v08b.blend
```

脚本按顺序检查分卷和整件 SHA-256，校验完成才生成目标文件。已有同名文件会保留。若仅校验，执行 `python -B snowline-v08b/restore.py --check`。原始文件为 5,189,193,827 字节。原文件名、分卷大小和指纹见 [manifest.json](manifest.json)。

## 2K 审看图

三张均为 2560 × 1440、Cycles 4 采样降噪的 JPEG 展示副本，保留原机位和运动模糊。静帧供检查当前构图和材质，动态连续性需单独确认。

- [03 镜 · 313 帧 · 正面座舱](preview/0313_v08b.jpg)
- [03 镜 · 479 帧 · 转头侧视](preview/0479_v08b.jpg)
- [07 镜 · 1006 帧 · 塔下云海与风雪](preview/1006_v08b.jpg)
