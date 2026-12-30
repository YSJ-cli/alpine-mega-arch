[CmdletBinding()]
param([switch]$Offline)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$folder = (Get-Item -LiteralPath $PSScriptRoot).FullName
$company = Split-Path -Parent $folder
$repo = Split-Path -Parent $company
$local = Join-Path $company 'local/handoff-v02'
$temp = Join-Path $local 'tmp'
$manifest = Join-Path $folder 'manifest.json'
$expectedDigest = '58b1fe2beb29f28b1f128865fdb8dc8ae2a98be9389276722ed3d34a3ce52b59'

function Assert-HandoffPath([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    if ([IO.Path]::GetPathRoot($full) -ne ('D:' + [IO.Path]::DirectorySeparatorChar)) { throw "Use a physical D drive: $Path" }
    while ($full) {
        if ((Test-Path -LiteralPath $full) -and ((Get-Item -Force -LiteralPath $full).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "No links or junctions: $full" }
        $full = [IO.Path]::GetDirectoryName($full)
    }
}
function Invoke-HandoffGit {
    $result = & git --no-lazy-fetch -C $repo @args
    if ($LASTEXITCODE -ne 0) { throw 'Git failed. Check Git, LFS, network access and available space, then retry.' }
    $result
}
function Confirm-HandoffFile([string]$Path,[long]$Bytes,[string]$Digest) {
    Assert-HandoffPath $Path
    if ((Get-Item -LiteralPath $Path).Length -ne $Bytes -or (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Digest) {
        throw "Size or SHA-256 mismatch. File preserved: $Path"
    }
}
function Get-HandoffPart([string]$Digest) {
    $file = Join-Path $media ($Digest.Substring(0,2) + '/' + $Digest.Substring(2,2) + '/' + $Digest)
    Assert-HandoffPath $file
    $file
}
function Join-HandoffFile($Asset) {
    $destination = Join-Path $local $Asset.name
    Assert-HandoffPath $destination
    $temporary = $destination + '.' + [guid]::NewGuid().ToString('N') + '.partial'
    $buffer = [byte[]]::new(32MB)
    $output = [IO.File]::Open($temporary,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    $hasher = [Security.Cryptography.SHA256]::Create()
    try {
        $count = 0
        foreach ($part in $Asset.parts) {
            $path = Get-HandoffPart $part.sha256
            $source = [IO.File]::OpenRead($path)
            try {
                if ($source.Length -ne $part.bytes) { throw "Incorrect size: $($part.file)" }
                $source.ReadExactly($buffer,0,$part.bytes)
            } finally { $source.Dispose() }
            $digest = [Convert]::ToHexString($hasher.ComputeHash($buffer,0,$part.bytes))
            if ($digest -ne $part.sha256) { throw "Invalid part: $($part.file)" }
            $output.Write($buffer,0,$part.bytes)
            $count++
            if ($count % 25 -eq 0 -or $count -eq $Asset.parts.Count) { Write-Output "Verified $($Asset.prefix) $count/$($Asset.parts.Count)" }
        }
    } finally { $hasher.Dispose(); $output.Dispose() }
    Confirm-HandoffFile $temporary $Asset.bytes $Asset.sha256
    [IO.File]::Move($temporary,$destination,$false)
    Write-Output "Verified $destination ($($Asset.bytes) bytes) SHA-256 $($Asset.sha256)"
}

if (-not $IsWindows -or $PSVersionTable.PSVersion -lt [version]'7.3') { throw 'Use PowerShell 7.3 or newer on Windows.' }
if ([IO.DriveInfo]::new('D:/').DriveType -ne 'Fixed' -or (Get-PSDrive -Name D).DisplayRoot -or @(& subst | Where-Object { $_ -match '^D:' }).Count) { throw 'Use a physical D drive.' }
foreach ($path in @($folder,$temp,(Join-Path $repo '.git'),$manifest)) { Assert-HandoffPath $path }
if ((Get-FileHash -LiteralPath $manifest -Algorithm SHA256).Hash -ne $expectedDigest) { throw 'Wrong manifest. Use a fresh checkout of the handoff branch.' }
$catalog = Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($table in $catalog.tables) {
    $path = Join-Path $folder $table.file
    Confirm-HandoffFile $path $table.bytes $table.sha256
    if (@(Import-Csv -LiteralPath $path -Encoding UTF8).Count -ne $table.rows) { throw $table.file }
    Write-Output "Verified $($table.file) $($table.rows) rows"
}
[IO.Directory]::CreateDirectory($temp) | Out-Null
$settings = @{TEMP=$temp;TMP=$temp;TMPDIR=$temp;XDG_CACHE_HOME=$temp;GIT_LFS_SKIP_SMUDGE='1';GIT_NO_LAZY_FETCH='1'}
$old = @{}
foreach ($name in $settings.Keys) { $old[$name] = [Environment]::GetEnvironmentVariable($name) }
try {
    foreach ($name in $settings.Keys) { [Environment]::SetEnvironmentVariable($name,$settings[$name]) }
    if ([IO.Path]::GetFullPath((Invoke-HandoffGit rev-parse --show-toplevel)) -ne $repo) { throw 'Run from an independent handoff checkout.' }
    Assert-HandoffPath (Invoke-HandoffGit rev-parse --path-format=absolute --git-common-dir)
    $info = @(Invoke-HandoffGit lfs env)
    foreach ($key in @('LocalMediaDir','TempDir','LfsStorageDir')) {
        $entry = @($info | Where-Object { $_ -like "$key=*" })
        if ($entry.Count -ne 1) {throw 'Check Git LFS installation.'}
        $directory = $entry[0].Substring($key.Length + 1)
        Assert-HandoffPath $directory
        if ($key -eq 'LocalMediaDir') { $media = $directory }
    }
    $pending = @()
    $download = [long]0
    $required = [long]0
    foreach ($asset in $catalog.files) {
        $path = Join-Path $local $asset.name
        Assert-HandoffPath $path
        if (Test-Path -LiteralPath $path) {
            Confirm-HandoffFile $path $asset.bytes $asset.sha256
            Write-Output "Verified existing file $path ($($asset.bytes) bytes) SHA-256 $($asset.sha256)"
            continue
        }
        $pending += $asset
        $required += $asset.bytes
        foreach ($part in $asset.parts) {
            if (-not (Test-Path -LiteralPath (Get-HandoffPart $part.sha256) -PathType Leaf)) { $download += $part.bytes }
        }
    }
    if ($required -gt 0 -and (Get-PSDrive -Name D).Free -lt ($required + $download + 512MB)) { throw 'Insufficient space on D.' }
    if ($download -gt 0) {
        if ($Offline) { throw 'Missing cached parts. Retry without -Offline.' }
        $includes = ($pending | ForEach-Object { 'company-r3/handoff-v02/parts/' + $_.prefix + '.*.bin' }) -join ','
        Invoke-HandoffGit -c lfs.fetchrecentalways=false lfs fetch "--include=$includes" '--exclude=' origin HEAD
    }
    foreach ($asset in $pending) { Join-HandoffFile $asset }
    Write-Output 'R3 v02 handoff verified. No Blender jobs started.'
} finally {
    foreach ($name in $old.Keys) { [Environment]::SetEnvironmentVariable($name,$old[$name]) }
}
