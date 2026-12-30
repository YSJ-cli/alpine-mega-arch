[CmdletBinding()]
param([switch]$All,[switch]$Offline)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = (Get-Item -LiteralPath $PSScriptRoot).FullName
$repo = Split-Path -Parent $root
$local = Join-Path $root 'local'
$expected = 'c13690e9983ccacebaa22af2e60af615c9415a4e2fcc02052ec3daca2b3adc70'
function Assert-SnowlineLocation([string]$Path) {
    $current = [IO.Path]::GetFullPath($Path)
    if ([IO.Path]::GetPathRoot($current) -ne 'D:\') { throw 'R3 requires a D: drive path.' }
    while ($current) {
        if (Test-Path -LiteralPath $current) {
            if ((Get-Item -Force -LiteralPath $current).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Use a real D: directory, not a junction or symlink: $current" }
        }
        $parent = [IO.Directory]::GetParent($current)
        if ($null -eq $parent) { break }
        $current = $parent.FullName
    }
}
function Get-SnowlineDigest([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Invoke-SnowlineGit {
    $GitOutput = & git -C $repo @args
    if ($LASTEXITCODE -ne 0) { throw ('Git failed. Check the remote, free space and Git LFS, then retry: ' + ($args -join ' ')) }
    $GitOutput
}
function Get-SnowlineCachePath([string]$Digest) {
    if ($Digest -cnotmatch '^[0-9a-f]{64}$') { throw 'Invalid SHA-256 in inventory.' }
    $cache = Join-Path $media ($Digest.Substring(0,2) + '/' + $Digest.Substring(2,2) + '/' + $Digest)
    Assert-SnowlineLocation $cache
    return $cache
}
function Restore-SnowlinePointer([string]$Path,[long]$Size,[string]$Digest) {
    $cache = Get-SnowlineCachePath $Digest
    $pointer = "version https://git-lfs.github.com/spec/v1`noid sha256:$Digest`nsize $Size`n"
    if ((Get-Item -LiteralPath $Path).Length -ne $pointer.Length -or [IO.File]::ReadAllText($Path) -cne $pointer) {
        throw "Archive file differs from the expected LFS pointer. Preserved: $Path"
    }
    if (-not (Test-Path -LiteralPath $cache -PathType Leaf)) { throw "Missing LFS object. Retry -All online: $Path" }
    if ((Get-Item -LiteralPath $cache).Length -ne $Size -or (Get-SnowlineDigest $cache) -cne $Digest) { throw "Invalid cached LFS object: $Digest" }
    $temp = $Path + '.' + [guid]::NewGuid().ToString('N') + '.partial'
    [IO.File]::Copy($cache,$temp,$false)
    try {
        if ((Get-SnowlineDigest $temp) -cne $Digest) { throw "Archive copy verification failed: $Path" }
        Assert-SnowlineLocation $Path
        if ([IO.File]::ReadAllText($Path) -cne $pointer) { throw "Archive file changed during restore. Preserved: $Path" }
        [IO.File]::Move($temp,$Path,$true)
    } finally {
        if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
    }
}
function Restore-SnowlineAsset([string]$Manifest,[string]$Folder,[string]$Name,[long]$Size,[string]$Hash,[int]$Count,[string]$Prefix,[string]$Encoding) {
    if (-not (Test-Path -LiteralPath (Join-Path $root $Manifest) -PathType Leaf)) { throw "Pending transfer for $Name. Check company-r3/STATUS.md and update me." }
    $spec = Get-Content -Raw -LiteralPath (Join-Path $root $Manifest) -Encoding UTF8 | ConvertFrom-Json
    if ($spec.name -cne $Name -or $spec.bytes -ne $Size -or $spec.sha256 -cne $Hash -or $spec.parts.Count -ne $Count -or $spec.encoding -cne $Encoding) { throw 'Unexpected manifest.' }
    $target = Join-Path $local $Name
    Assert-SnowlineLocation $target
    if (Test-Path -LiteralPath $target) {
        if ((Get-Item -LiteralPath $target).Length -eq $Size -and (Get-SnowlineDigest $target) -ceq $Hash) { Write-Output "Verified existing file $target"; return }
        throw "Local file differs. Preserve it and work in a fresh D: directory. $target"
    }
    $paths = @()
    $total = [long]0
    $missing = $false
    $index = 0
    foreach ($part in $spec.parts) {
        $index++
        $rawSize = [math]::Min([long]32MB, $Size - $total)
        if ($part.file -cne ('{0}.{1:000}.bin' -f $Prefix,$index) -or $part.sha256 -cnotmatch '^[0-9a-f]{64}$' -or $part.bytes -lt 1 -or $part.bytes -gt 33MB -or $part.rawBytes -ne $rawSize) { throw 'Invalid volume name, size or digest.' }
        $total += $part.rawBytes
        $source = Join-Path (Join-Path $root $Folder) $part.file
        Assert-SnowlineLocation $source
        if ((Test-Path -LiteralPath $source) -and (Get-Item -LiteralPath $source).Length -eq $part.bytes -and $part.bytes -gt 1024) {
            $paths += $source
        } else {
            $cache = Get-SnowlineCachePath $part.sha256
            if (-not (Test-Path -LiteralPath $cache)) { $missing = $true }
            $paths += $cache
        }
    }
    if ($total -ne $Size) { throw 'Incorrect sum of part sizes.' }
    if ($missing -and -not $Offline) {
        Write-Output "Fetching verified LFS volumes for $Name"
        Invoke-SnowlineGit lfs fetch "--include=company-r3/$Folder/*.bin" '--exclude=' origin HEAD
    }
    if ((Get-PSDrive -Name D).Free -lt ($Size + 256MB)) { throw 'Not enough space on D: for assembly.' }
    for ($offset = 0; $offset -lt $paths.Count; $offset++) {
        $part = $spec.parts[$offset]
        $path = $paths[$offset]
        Assert-SnowlineLocation $path
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing $($part.file). Retry with Git LFS online." }
        if ((Get-Item -LiteralPath $path).Length -ne $part.bytes -or (Get-SnowlineDigest $path) -cne $part.sha256) { throw "Corrupted part $($part.file). No project was replaced." }
    }
    $temp = $target + '.' + [guid]::NewGuid().ToString('N') + '.partial'
    $bufferSize = 4194304
    $output = [IO.File]::Open($temp,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try {
        for ($offset = 0; $offset -lt $paths.Count; $offset++) {
            $part = $spec.parts[$offset]
            $path = $paths[$offset]
            $sourceFile = [IO.File]::OpenRead($path)
            $start = $output.Position
            try {
                if ($Encoding -eq 'gzip') {
                    $decompress = [IO.Compression.GZipStream]::new($sourceFile,[IO.Compression.CompressionMode]::Decompress)
                    try { $decompress.CopyTo($output,$bufferSize) } finally { $decompress.Dispose() }
                } else { $sourceFile.CopyTo($output,$bufferSize) }
            } finally { $sourceFile.Dispose() }
            if ($output.Position - $start -ne $part.rawBytes) { throw "Unexpected size after unpacking $($part.file)" }
            if (($offset + 1) % 25 -eq 0 -or $offset + 1 -eq $Count) { Write-Output "Verified $($offset + 1)/$Count for $Name" }
        }
    } finally { $output.Dispose() }
    if ((Get-Item -LiteralPath $temp).Length -ne $Size -or (Get-SnowlineDigest $temp) -cne $Hash) { throw 'Final digest mismatch. No project was replaced.' }
    [IO.File]::Move($temp,$target)
    Write-Output "Verified $target ($Size bytes) SHA256 $Hash"
}
Assert-SnowlineLocation $root
Assert-SnowlineLocation $local
$workTemp = Join-Path $local 'temp'
Assert-SnowlineLocation $workTemp
[IO.Directory]::CreateDirectory($workTemp) | Out-Null
$oldTemp = $env:TEMP
$oldTmp = $env:TMP
$oldTmpDir = $env:TMPDIR
$oldSmudge = $env:GIT_LFS_SKIP_SMUDGE
$oldLazyFetch = $env:GIT_NO_LAZY_FETCH
try {
    $env:TEMP = $workTemp
    $env:TMP = $workTemp
    $env:TMPDIR = $workTemp
    $env:GIT_LFS_SKIP_SMUDGE = '1'
    $env:GIT_NO_LAZY_FETCH = '1'
    if (-not $Offline) {
        $null = & git --no-lazy-fetch --version 2>$null
        if ($LASTEXITCODE -ne 0) { throw 'Update Git for Windows to a version supporting --no-lazy-fetch before online restore.' }
    }
    $common = Invoke-SnowlineGit rev-parse --path-format=absolute --git-common-dir
    Assert-SnowlineLocation $common
    $mediaLine = @(Invoke-SnowlineGit lfs env | Where-Object { $_ -like 'LocalMediaDir=*' })
    if ($mediaLine.Count -ne 1) { throw 'Install Git LFS and retry.' }
    $media = $mediaLine[0].Substring(14)
    Assert-SnowlineLocation $media
    Restore-SnowlineAsset 'main.json' 'main' '09B_Approved_R3.blend' 5014566430 $expected 150 '09B_R3' 'raw'
    if ($All) {
        $snow = 'archive/Snowline-Snow-752-R1'
        Restore-SnowlineAsset 'mountain.json' 'mountain' 'Snowline_10A_Build_R3_Candidate.blend' 1787771391 'c1c34bee30033d3b958102e5a560652d6bdb9d322ee7bc31756152ffad4f6587' 54 '10A_R3' 'raw'
        Restore-SnowlineAsset "$snow/snow.json" $snow 'Snowline_09B_0752_WorldSnow_R1.blend' 3829120669 '11d7de48639aa5cc24f0f3e379ef9663d85bbde7553d2f122122974966956102' 115 'Snow752' 'gzip'
        $files = Get-Content -Raw -LiteralPath (Join-Path $root 'archive.json') -Encoding UTF8 | ConvertFrom-Json
        if ($files.Count -ne 128) { throw 'Incomplete archive inventory.' }
        $fetched = $false
        $archivePaths = @()
        foreach ($asset in $files) {
            if ($asset.path -cnotmatch '^archive/' -or $asset.path -match '\.\.|[:\\]') { throw 'Invalid archive entry.' }
            $path = Join-Path $root $asset.path
            if ($asset.path -ceq 'archive/Snowline-10A-Build-R3/Snowline_10A_Build_R3_Candidate.blend') { $path = Join-Path $local 'Snowline_10A_Build_R3_Candidate.blend' }
            Assert-SnowlineLocation $path
            if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing archive file: $($asset.path)" }
            if ((Get-Item -LiteralPath $path).Length -ne $asset.bytes) {
                $cache = Get-SnowlineCachePath $asset.sha256
                if (-not $Offline -and -not $fetched -and -not (Test-Path -LiteralPath $cache -PathType Leaf)) {
                    Invoke-SnowlineGit lfs fetch '--include=company-r3/archive/**' '--exclude=company-r3/archive/Snowline-Snow-752-R1/*.bin' origin HEAD
                    $fetched = $true
                }
                Restore-SnowlinePointer $path $asset.bytes $asset.sha256
            }
            if ((Get-Item -LiteralPath $path).Length -ne $asset.bytes -or (Get-SnowlineDigest $path) -cne $asset.sha256) { throw "Archive file failed verification: $($asset.path)" }
            if ($asset.path -cmatch '\.(bin|npz|npy|png|jpg|blend)$' -and $path.StartsWith((Join-Path $root 'archive/'))) {
                $archivePaths += "company-r3/$($asset.path)"
            }
        }
        $changed = @(Invoke-SnowlineGit -c core.quotePath=false diff-files --name-only -- @archivePaths)
        if ($changed.Count -gt 0) {
            $indexed = @(Invoke-SnowlineGit ls-files '--format=%(objectname)' -- @changed)
            $filtered = @(Invoke-SnowlineGit hash-object -- @changed)
            if ($indexed.Count -ne $changed.Count -or ($filtered -join ',') -cne ($indexed -join ',')) {
                throw 'Archive content differs from the Git index. Check local edits and the Git LFS clean filter. Index preserved.'
            }
            Invoke-SnowlineGit update-index -- @changed
        }
        Write-Output "Archive verified: $($files.Count) files plus the snow study."
    }
} finally {
    $env:TEMP = $oldTemp
    $env:TMP = $oldTmp
    $env:TMPDIR = $oldTmpDir
    $env:GIT_LFS_SKIP_SMUDGE = $oldSmudge
    $env:GIT_NO_LAZY_FETCH = $oldLazyFetch
}
