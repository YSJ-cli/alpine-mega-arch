# 雪线巨拱 · 公司接收入口

**当前底稿为联合 09B 合并版 R3。** [接班提示词](PROMPT.txt) 可直接交给公司端总控。先看[传输状态](STATUS.md)，再下载工程。[07 镜塔下云海分层设计](designs/cloud-sea-07.md) 可直接阅读，无需下载大文件。仓库分支为 `me`，旧断点 `99b4618` 仅供追溯。请勿把旧日期的“继续”当成渲染授权。

## 在公司电脑接收

使用 Windows、PowerShell 7、支持 `--no-lazy-fetch` 的新版 Git for Windows 和 Git LFS。接收脚本仅在运行期间关闭 Git 按需补取旧目录文件，仍会下载清单指定的 LFS 对象。Blender 5.3.1 已用于交接前的重开核验。先在真实 D 盘预留主工程约 12 GB 或全包约 23 GB。另存工作副本需另留空间。用空目录克隆，保留现有工作树、分支和修改。下列命令在同一 PowerShell 窗口依次运行。

```powershell
$ErrorActionPreference = 'Stop'
$env:TEMP = $env:TMP = $env:TMPDIR = 'D:\Snowline-Temp'
[IO.Directory]::CreateDirectory($env:TEMP) | Out-Null
Set-Location -LiteralPath $env:TEMP
$env:GIT_LFS_SKIP_SMUDGE = '1'
git lfs version
if ($LASTEXITCODE) { throw 'Git LFS required' }
git -c core.longpaths=true clone --depth 1 --single-branch --branch me --filter=blob:none --sparse https://github.com/YSJ-cli/alpine-mega-arch.git D:\Snowline-R3
if ($LASTEXITCODE) { throw 'Use a fresh D: directory or check the existing clone' }
Set-Location -LiteralPath D:\Snowline-R3
git config --local core.longpaths true
git sparse-checkout set company-r3
if ($LASTEXITCODE) { throw 'Sparse checkout failed' }
git status -sb
Get-Content -Encoding UTF8 .\company-r3\STATUS.md
```

已克隆时先核对路径、工作树、远端地址和分支。仅在干净的 `me` 分支上，用同样的 D 盘临时环境和跳过自动下载设置执行 `git fetch origin me` 和 `git merge --ff-only FETCH_HEAD`。本地有修改或无法快进时保留原状，改用新目录。若传输状态仍为待同步，先读交接资料，等更新后再收缺件。

主工程就绪后，在仓库根目录执行以下命令。脚本先校验分卷，再按顺序还原，整份 SHA-256 匹配后才交付。重复执行会复核原件。若有不同内容的同名文件则停止，禁止强制覆盖。

```powershell
pwsh -NoProfile -File .\company-r3\Restore.ps1
if ($LASTEXITCODE) { throw 'R3 verification failed' }
pwsh -NoProfile -File .\company-r3\Init-Control.ps1
if ($LASTEXITCODE) { throw 'Control initialization failed' }
```

- 用 Blender 5.3.1 打开 `company-r3/local/09B_Approved_R3.blend`。停在第 313 帧，关闭自动执行即可。保留接收件，后续只在 D 盘新副本修改。
- R3 共 5,014,566,430 字节。整文件 SHA-256 为 `c13690e9983ccacebaa22af2e60af615c9415a4e2fcc02052ec3daca2b3adc70`。150 卷，内嵌 228 份贴图和 17 份体积。三个旧来源路径属于弱引用。没有外链库依赖。
- 专项归档就绪后，需要全部源文件时运行 `pwsh -NoProfile -File .\company-r3\Restore.ps1 -All`。10A 和 752 独立工程解包至 `company-r3/local/`，其它专项在 `company-r3/archive/`。归档清单中的 10A 原路径用于追溯，校验读取本地还原件。分卷指针保留在工作树，Git LFS 缓存在 D 盘。
- 已有完整对象可以加 `-Offline`。下载中断重跑原命令即可，已完成的 LFS 对象可复用。`-All` 只将与清单完全匹配的归档指针替换成经过校验的文件。遇到本地修改会保留并报错。缺件登记为待同步，禁止自行重制。
- `Init-Control.ps1` 仅初始化 `local/Control`，不覆盖本机登记。总控按[工作流](WORKFLOW.md)核实[模型](roles.json)并创建或复用两位真实助理。Git 不迁移账号、模型权限、工具权限或旧会话。制作会话有明确修改时再开。

## 哪些已经定稿

|范围|R3 内的结果|还需区分的事项|
|---|---|---|
|03、13 镜座舱|241–600、1633–2082 帧，外罩撞雪、水珠与水痕，合像镜每镜 106 颗水珠|静帧依据为 313、1858 的既有 R2 图。全段动态另验。|
|贴壁气流|R1 共 287 股，四档长度，137 份裁切壳，旧 21 股关闭|依据第 3 张 1006 帧全桥图。塔腰误机位不计，移动构件遮挡未经全片复核。|
|11 镜逆光|1393–1578 帧，C 原光芯、5 倍、左移 5°，天空逆转 5°|新 5° 没有另渲成图。07 镜 1006 帧保留日光 4.8。|

装配与独立重开共复核 55 次，覆盖 47 个不同时点。此结果不代表全片视觉终验。请读[合并交付](records/交付.md)、[当前验收](records/当前验收.csv)和[事项跟踪](records/事项跟踪.csv)。两表各 24 行。表内“未提交或推送”描述合并完成当天的交件时点，分支可用性按传输状态与本次校验判断。记录里提到的实验图、建议页和历史日志并非全都随包发布。

## 未并入与暂停范围

- 10A 山体有设计稿与独立候选，752 三机位雪花方向初步确认。两项均未替换主片。01、02 建设暂缓，保留既定飞机及人物位置。
- 07 镜天光已定。[塔下云海分层设计](designs/cloud-sea-07.md) 只供讨论，保留右上亮天与冷灰云底方向。云海调整仍暂停，未合入 R3，不派工、不出图。本次仅附文档，不含实验云层和全桥实验图。在制探险者另行负责，不接管。
- 如需查看旧图，完整归档中的 `archive/review` 有两张座舱 `.preview.jpg` 和三张 `F0752_*.jpg`。先检查每张实际字节数，严格满足 `0 < 字节 < 1,000,000` 才可打开、预览、嵌入或发送。超限另存小副本并复核，保留原件。禁止发送整页截图或图片编码。
- 只接收、核对和报告。任何渲染、试渲、抽帧、排队或补图均须用户另行明确确认。不要运行归档里的制作脚本来接收工程。
