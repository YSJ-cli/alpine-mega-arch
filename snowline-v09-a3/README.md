# 雪线巨拱 · V09 A3 双手握杖与第 37 帧塔身对焦

本目录是《雪线巨拱》V09 A3 定稿的发布与还原包。恢复出的 `Checkpoints/A3/A3.blend` 是原始基底，单独打开它还没有本轮的双手握杖与第 37 帧塔身对焦。最终 A3 状态由该基底与 `A3_Grip/Grip37_restore.zip` 内四个文件在 Blender 5.3.1 中共同还原。还原脚本只在 Blender 内存中应用定稿姿态和对焦，不保存、不渲染，也不把试渲用剔除写进主场景。

## 发布内容

| 路径 | 内容 |
| --- | --- |
| `parts/a3.001.bin` 至 `parts/a3.156.bin` | 原始 `A3.blend` 的 156 个 32 MiB 顺序分卷，末卷 2,627,315 字节 |
| `manifest.json` | 整件、逐分卷、恢复包、证据图与校验值的发布清单 |
| `restore.py` | 流式校验并还原原始 `A3.blend`，不依赖本机绝对路径 |
| `A3_Grip/Grip37_restore.zip` | 实际验证所用的四文件恢复包原件 |
| `A3_Grip/restore_pose37.py`、`placement.py`、`stage37.py`、`A3_Grip.json` | 由上述 ZIP 逐字节解出的四文件 |
| `A3_Grip/checks37.json` | 定稿姿态、落杖接触与塔身对焦的预期数值 |
| `A3_Grip/render37.done.json` | Blender 5.3.1 / Cycles OptiX 第 37 帧验证与试渲记录 |
| `A3_Grip/F0037_Tower.jpg` | 第 37 帧塔身对焦审看图，2560 × 1440，488,380 字节 |

原始工程为 5,203,564,275 字节，整件 SHA-256 为 `74bb1924ab457115c574c87dd87a98ba1fff33bde62f9b25114df97cf5f61e8c`。所有分卷、指纹和顺序以 `manifest.json` 为准。

## 准备环境

需要 Git LFS、Python 3.9 或更新版本，以及 Blender 5.3.1。完整检出、LFS 缓存与还原输出同时存在时，请预留约 16 GB 可用空间。只需本版本分卷时，可将 `snowline-v09-a3` 纳入稀疏检出范围。

在仓库根目录先取回 LFS 分卷：

```sh
git lfs install
git lfs pull --include="snowline-v09-a3/parts/*.bin" --exclude="" origin
```

## 校验并还原基底

只校验分卷、恢复包和证据文件：

```sh
python -B snowline-v09-a3/restore.py --check
```

还原到脚本约定的相对位置。该命令不会覆盖已有文件，校验整件 SHA-256 后才原子改名：

```sh
python -B snowline-v09-a3/restore.py
```

默认输出为 `snowline-v09-a3/Checkpoints/A3/A3.blend`。如用 `--output` 另选路径，仍可单独得到原始基底，但随后运行 `restore_pose37.py` 时须保持默认目录关系，因为恢复包按相对路径读取基底。

## 还原最终 A3 双手握杖与塔身对焦

在仓库根目录用 Blender 5.3.1 打开刚还原的基底并执行恢复包入口：

```sh
blender --background snowline-v09-a3/Checkpoints/A3/A3.blend --python snowline-v09-a3/A3_Grip/restore_pose37.py
```

终端应出现 `GRIP37_PREPARED` 以及塔身对焦字典。脚本要求基底是未修改、刚打开的 `A3.blend`，并检查：

- 场景停在第 37 帧，相机为 `S01 | 拍摄机位`，焦距约 40.3934 mm，光圈约 2.2681，对焦距离约 1398.3461 m。
- 对焦目标是塔身中心 `[0.0, 0.0, 276.5]`，对应 `checks37.json` 的 `focus`。
- 左右手分别驱动对应雪杖，握点、杖尖入雪深度和握点高度均落在 `checks37.json` 记录值附近。

如需交互查看，也可在 Blender 5.3.1 中打开同一还原基底，再从文本编辑器运行 `A3_Grip/restore_pose37.py`。恢复脚本不调用保存和渲染；后续如需保留改动，应另存新副本，不覆盖原始基底。

## 第 37 帧审看图与试渲边界

`F0037_Tower.jpg` 来自已实际执行的 Blender 5.3.1 第 37 帧验证。`render37.done.json` 记录了 2560 × 1440 输出、OptiX GPU、1024 纹理上限，以及仅在当次试渲内存中剔除的 98 个镜外物体（合计 794,652 个多边形）。该剔除只属于试渲过程，不包含在 `restore_pose37.py` 或四个恢复文件中，不写入主场景。17,060,551 字节的无损 PNG 母版、日志、运行缓存和临时工程未纳入仓库。

为遵守图片隐私规则，仓库中的 `F0037_Tower.jpg` 由 488,464 字节审看图只删除一个 84 字节的 Blender `File` 注释段而来，该注释原含本机绝对路径。JPEG 压缩图像数据、量化表、色表与 ICC 配置均未改动，图像仍为 2560 × 1440，发布副本为 488,380 字节。源文件指纹及发布副本指纹见 `manifest.json`。
