$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$zip = Join-Path $PSScriptRoot 'checkpoints.zip'
if (-not (Test-Path -LiteralPath $zip)) { throw "Missing $zip" }
Expand-Archive -LiteralPath $zip -DestinationPath $repoRoot -Force
Write-Output "Restored checkpoint files into $repoRoot"

