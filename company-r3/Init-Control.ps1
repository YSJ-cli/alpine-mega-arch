[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = [IO.Path]::GetFullPath($PSScriptRoot)
$control = Join-Path $root 'local/Control'
$utf8 = [Text.UTF8Encoding]::new($false)
function Assert-LocalControlPath([string]$Path) {
    $current = [IO.Path]::GetFullPath($Path)
    if ([IO.Path]::GetPathRoot($current) -ne 'D:\') { throw 'Use a physical D: project directory.' }
    while ($current) {
        if (Test-Path -LiteralPath $current) {
            if ((Get-Item -LiteralPath $current -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Control paths cannot contain links or junctions.' }
        }
        $parent = [IO.Directory]::GetParent($current)
        if ($null -eq $parent) { break }
        $current = $parent.FullName
    }
}
function New-ControlRecord([string]$Name,[byte[]]$Content) {
    $path = Join-Path $control $Name
    Assert-LocalControlPath $path
    if (Test-Path -LiteralPath $path -PathType Leaf) { return }
    $file = [IO.File]::Open($path,'CreateNew','Write','None')
    try { $file.Write($Content,0,$Content.Length) } finally { $file.Dispose() }
}
Assert-LocalControlPath $control
$recordFiles = @('当前验收.csv','事项跟踪.csv')
foreach ($name in $recordFiles) {
    $source = Join-Path $root "records/$name"
    Assert-LocalControlPath $source
    if (@(Import-Csv -LiteralPath $source -Encoding utf8).Count -ne 24) { throw "Invalid records: $name" }
}
[IO.Directory]::CreateDirectory($control) | Out-Null
foreach ($name in $recordFiles) {
    New-ControlRecord $name ([IO.File]::ReadAllBytes((Join-Path $root "records/$name")))
}
New-ControlRecord '本地路由.json' ($utf8.GetBytes('{"lead":null,"qa":null,"watch":null}'))
New-ControlRecord '制作会话.json' ($utf8.GetBytes('{"production":[]}'))
foreach ($title in '验收与合并','答疑意见','值守状态','值守意见') {
    New-ControlRecord ($title + '.md') ($utf8.GetBytes('# ' + $title + [Environment]::NewLine))
}
Write-Output 'Control records ready. Existing files preserved. No sessions started.'
