# Paused before launch. No lock acquisition, scheduling or rendering.
Write-Output 'B paused. Confirm the scope, duration and review plan before any future render.'
return
$ErrorActionPreference = 'Stop'
$dir = $PSScriptRoot
$project = [IO.Path]::GetFullPath((Join-Path $dir '..\..'))
$lockFile = Join-Path $project '.git\jugou-render.lock'
$blender = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
$scene = Join-Path $dir '雪线巨拱_联合08_11镜太阳左移.blend'
$png = Join-Path $dir 'T09-1486-B.png'
$rec = Join-Path $dir 'T09-1486-B.json'
$stateLog = Join-Path $dir 'B-queue.log'
function Write-LightingStatus([string]$msg) {
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $msg"
    Add-Content -LiteralPath $stateLog -Value $line -Encoding utf8
    Write-Output $line
}
function Test-CompletedB {
    if ((Test-Path -LiteralPath $png) -and (Test-Path -LiteralPath $rec)) {
        $m = Get-Content -LiteralPath $rec -Raw -Encoding utf8 | ConvertFrom-Json
        if ($m.id -ne 'B' -or $m.frame -ne 1486 -or $m.shift_deg -ne 5.5 -or $m.sha256 -ne (Get-FileHash -LiteralPath $png).Hash) {throw 'B record mismatch'}
        return $true
    }
    return $false
}
if (!(Test-Path -LiteralPath $scene) -or !(Test-Path -LiteralPath $blender)) {throw 'Scene or Blender missing'}
$env:OMP_NUM_THREADS='6'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONNOUSERSITE='1'
$env:CUDA_VISIBLE_DEVICES='-1'
Write-LightingStatus "Queued B only. Scheduler PID $PID. Lock $lockFile"
while ($true) {
    if (Test-CompletedB) {Write-LightingStatus 'Verified existing B, no render.';break}
    $handle=$null
    try {
        $handle=[IO.File]::Open($lockFile,[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
    } catch [IO.IOException] {
        if (($_.Exception.HResult -band 0xffff) -notin 32,33) {throw}
    }
    if (!$handle) {
        Write-LightingStatus 'Waiting for shared render lock.'
    } else {
        try {
            if (Test-CompletedB) {Write-LightingStatus 'Existing B checked under lock, skipping.';break}
            $other=@(Get-CimInstance Win32_Process -Filter "Name='blender.exe'" | Where-Object {
                !$_.CommandLine -or $_.CommandLine -match '(?i)\s(-b|--background|--render-frame|--render-anim|-f|-a|--python|-P)(\s|$)'
            })
            $os=Get-CimInstance Win32_OperatingSystem
            $ram=[int]($os.FreePhysicalMemory/1024)
            $vm=[int]($os.FreeVirtualMemory/1024)
            $vram=0
            $gpu=100
            $sample = & nvidia-smi --query-gpu=memory.free,utilization.gpu --format=csv,noheader,nounits | Select-Object -First 1
            if ($LASTEXITCODE -eq 0 -and $sample -match '^\s*(\d+)\s*,\s*(\d+)\s*$') {
                $vram=[int]$Matches[1]; $gpu=[int]$Matches[2]
            }
            $condition = "other Blender [$($other.ProcessId -join ',')] RAM $ram MiB, free commit $vm MiB, VRAM $vram MiB, GPU $gpu%"
            if ($other.Count -or $ram -lt 27648 -or $vm -lt 28672 -or $vram -lt 2304 -or $gpu -gt 55) {
                Write-LightingStatus "Deferring. $condition"
            } else {
                if ((Test-Path -LiteralPath $png) -or (Test-Path -LiteralPath $rec)) {throw 'Partial B found. Inspect before resuming.'}
                $log = Join-Path $dir 'B-render.log'
                $err = Join-Path $dir 'B-render.err'
                $opts=@('-b','--factory-startup','--disable-autoexec','--offline-mode','-t','6',('"' + $scene + '"'),'--python-exit-code','8','--log','render','--log-level','info','-P','positions.py','--','B')
                Write-LightingStatus "Lock acquired. $condition"
                $worker=Start-Process -FilePath $blender -ArgumentList $opts -WorkingDirectory $dir -WindowStyle Hidden -RedirectStandardOutput $log -RedirectStandardError $err -PassThru
                try {
                    $worker.PriorityClass=[Diagnostics.ProcessPriorityClass]::Idle
                    Write-LightingStatus "Blender PID $($worker.Id), priority $($worker.PriorityClass), CPU only, 6 threads. T09 frame 1486 B 5.5 deg"
                } finally {
                    $worker.WaitForExit()
                }
                if ($worker.ExitCode -ne 0 -or !(Test-CompletedB)) {throw "B failed or stopped, exit $($worker.ExitCode). No auto-restart."}
                Write-LightingStatus 'B completed, checksum verified.'
                break
            }
        } finally {
            $handle.Dispose()
        }
    }
    Start-Sleep -Seconds (Get-Random -Minimum 64 -Maximum 93)
}
Write-LightingStatus 'Finished. No render lock held by B.'
