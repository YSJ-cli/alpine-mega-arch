param([string]$job)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$py='C:/Users/83871/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
$bl='C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONPATH=(Resolve-Path '..\贴壁气流-V4\deps').Path
$env:OPENBLAS_NUM_THREADS='1'
$out='D:/巨构查阅/贴壁气流-V7-5857916'
$kit=Join-Path $out '雪线巨拱_雪雾V7_可追加.blend'
$full=Join-Path $out '雪线巨拱_贴壁雪雾V7.blend'
$old='D:/巨构查阅/贴壁气流-V5-5857916/雪线巨拱_贴壁雪雾V5.blend'
(Get-Process -Id $PID).PriorityClass='BelowNormal'
function Wait-RenderCapacity([int]$need) {
 while ($true) {
  $mb=[Math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)
  "$(Get-Date -Format HH:mm:ss) free=$mb MB target=$need MB" | Add-Content -LiteralPath "$job-status.txt"
  if ($mb -ge $need) {break}
  Start-Sleep -Seconds 18
 }
}
function Assert-RenderSuccess([string]$name) {
 if ($LASTEXITCODE -ne 0) {throw "$name failed ($LASTEXITCODE)"}
 "$(Get-Date -Format HH:mm:ss) completed $name" | Add-Content -LiteralPath "$job-status.txt"
}
if($job -eq 'kit'){
 Wait-RenderCapacity 1150
 & $bl -b --factory-startup --disable-autoexec -t 4 --python-exit-code 1 -P .\kit.py *> kit.log
 Assert-RenderSuccess 'kit'
 & $bl -b --factory-startup --disable-autoexec $kit -t 4 --python-exit-code 1 -P .\verify.py *> verify-kit.log
 Assert-RenderSuccess 'verify-kit'
 Wait-RenderCapacity 1700
 & $bl -b --factory-startup --disable-autoexec $kit -t 5 --python-exit-code 1 -P .\native.py *> native.log
 Assert-RenderSuccess 'native'
 Wait-RenderCapacity 850
 & $py -u matchfinal.py *> native-compare.log
 Assert-RenderSuccess 'matchfinal'
}
if($job -eq 'movies'){
 Wait-RenderCapacity 850
 & $py -u film.py *> film.log
 Assert-RenderSuccess 'film'
 & $py -u deliver.py *> deliver.log
 Assert-RenderSuccess 'deliver'
}
if($job -eq 'scene'){
 Wait-RenderCapacity 6800
 & $bl -b --factory-startup --disable-autoexec $old -t 5 --python-exit-code 1 -P .\assemble.py *> assemble.log
 Assert-RenderSuccess 'scene'
 Wait-RenderCapacity 5900
 & $bl -b --factory-startup --disable-autoexec $full -t 5 --python-exit-code 1 -P .\verify.py *> verify-full.log
 Assert-RenderSuccess 'verify-full'
}
if($job -eq 'sync'){
 Wait-RenderCapacity 780
 & $py -u sync.py *> sync.log
 Assert-RenderSuccess 'sync'
 & $py -u test_media.py *> media.log
 Assert-RenderSuccess 'media'
}
