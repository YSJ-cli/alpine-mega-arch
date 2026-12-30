# 《雪线巨拱》R3 手动编辑交接 v02

本次独立交接基于 `me@6e46c0a3514e1e95d11211179a93b36d7491ae97`。正式底稿仍是原始 R3，v02 供手动编辑时另存。接收只核对文件。未经明确授权，勿合入、推送、渲染、试算出图、排队或恢复旧作业。

## 家里端接收

保留两端原件、已有工作树、暂存的白模页和所有独立专项。使用 Windows、PowerShell 7.3 或更新版、新版 Git for Windows 和 Git LFS。在真实 D 盘预留至少 12 GB，另存工作版需再留约 5 GB。用新 PowerShell 窗口检出到全新目录。

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$base = 'D:/Snowline-Receive-v02-20261230'
if (Test-Path -LiteralPath $base) { throw '请选择全新目录' }
if ([IO.DriveInfo]::new('D:/').DriveType -ne 'Fixed' -or (Get-PSDrive -Name D).DisplayRoot -or @(& subst | Where-Object { $_ -match '^D:' }).Count) { throw '请使用真实 D 盘' }
$env:TEMP = $env:TMP = $env:TMPDIR = (New-Item -ItemType Directory -Path "$base/temp" -Force).FullName
$env:XDG_CACHE_HOME = $env:TEMP
$env:GIT_LFS_SKIP_SMUDGE = '1'
git clone --depth 1 --single-branch --no-tags --branch handoff/r3-edit-v02-20261230 --filter=blob:none --sparse https://github.com/YSJ-cli/alpine-mega-arch.git "$base/repo"
Set-Location -LiteralPath "$base/repo"
git sparse-checkout set company-r3/handoff-v02
git rev-parse HEAD
```

核对公司总控提供的完整提交后在同一窗口执行接收。只取本目录的 157 卷，无需原版 Restore.ps1。中断后在这个新检出内重跑接收步骤，已完成的缓存可复用。缓存齐备时可加 `-Offline`。遇到校验不符、链接目录或同名异版时保留现场并报告。

```powershell
pwsh -NoProfile -File ./company-r3/handoff-v02/Receive.ps1
```

脚本按 [清单](manifest.json) 逐卷核验并重组，整文件通过后才以正式文件名放入 `company-r3/local/handoff-v02/`。请回报提交、两份工程的字节数及 SHA-256、两张表的行数和异常。脚本不会启动 Blender。

## 交件及回退

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| `09B_R3_手动编辑_精简候选_v02.blend`，145 卷 | 4,856,445,513 | `c3257bef05a9da218158aeb403544798dba8b9ccbed6587fee5ed30ed5ced35a` |
| `A02_旧雪_独立包_v01.blend`，12 卷 | 398,697,791 | `c7a881449b1ea823637d6805a6eed13ac08db78cf041c5a41ccceac280a9b57d` |
| [手改定位 96 项](guide-96.csv) | 31,099 | `2a481f78c707866fc202fa806fe0ee99bf5e1c58dac23ae483f1a8a6b931ae22` |
| [旧雪外移与回装差异 14 件](old-snow-14.csv) | 9,922 | `76ea15a89f1e5f1aaed866ba5d135eae4da42af454bf2bf98a1a8ad948896718` |

- 两端原始 R3 共 5,014,566,430 字节，SHA-256 为 `c13690e9983ccacebaa22af2e60af615c9415a4e2fcc02052ec3daca2b3adc70`。需要回退时从原件另存副本。
- 全量手改 v01 将 120 个顶层集合和 27 个根对象整理成 12 大类，保留原有内容。共 5,014,590,429 字节，SHA-256 为 `6aec5c42f5115a86f42b2f02f2db8cee3c8ec1067985d1d7ecb188a86d151230`，留在公司，按需补传。
- v02 相对 v01 减少 158,144,916 字节。只移出 14 个停用对象、14 份网格和 84 份材质。原 110 项手改定位同步移除了对应 14 项。内嵌导航仍反映 v01，查找 v02 请用本目录 96 项定位表。旧雪包以本页校验值为准。
- Blender 5.3.1 既有记录中，候选和隔离回装版分别通过 34 组和 35 组断源静态对照。保留 03、13 镜座舱、贴壁气流及裁切、07 镜日光、11 镜灯光、正式世界雪及人物雪。全片动态与视觉终验仍待确认。塔下云海仅有设计。10A、752 独立雪场和 EX19B 继续独立保存，家里的装配数据、贴图试装、静帧及花絮等不得清理或自动合入。

## 旧雪回装说明

日常手改从 v02 另存。要精确回到全量版，优先从公司取得 v01。下列步骤仅供将来获准恢复旧雪时参考，接收时不执行。

1. 确认副本确实缺少差异表中的 14 件，正式相机、数据与动作仍可辨认。归属不明时停止。保留 `Archived camera snow - off`、正式世界雪、两件人物雪及旧气流第 21 股。
2. 在隔离副本用 Append 本地追加集合 `A02 · 旧雪 · 独立调回`，不接入整个场景或链接外库。包内 11 台相机只作参照，不能替换正片相机。
3. 按差异表将 11 件跟机雪重新绑定原正式相机，保持父级类型、父级逆矩阵、局部变换及禁显禁渲。S03 对应正片 04 镜。实装雪场 640、662、752 无父级。按原顺序归入“07 风雪 → 07 · 旧雪效”。
4. 只处理本次新增且确认无引用的临时参照。避免按后缀删除和全局清理。另存验证版，核对 32 台相机、668 个动作、13 个切镜和外链库数为零，断开临时来源后重开核验。回装版来源记录可能不同于原全量版。
