<#
Builds an ISO that starts PromptOS from a USB stick on a real computer, without touching its drives.
Needs Docker Desktop running. Example: .\build-iso.ps1 -Model C:\models\Qwen3.5-4B-Q4_K_M.gguf
#>
param(
  [Parameter(Mandatory)][string]$Model,      # path to Qwen3.5-4B-Q4_K_M.gguf (build.ps1 downloads it to out\)
  [string]$Out = (Join-Path $PSScriptRoot 'out')
)
$ErrorActionPreference = 'Stop'
$hash = '25082a7dd3776cc3c741c6347d3bd04523f05796607b3fbc32fa3a25dfa1418c'
function Test-Exit($what) { if ($LASTEXITCODE) { throw "$what failed (exit code $LASTEXITCODE)" } }
$Model = (Resolve-Path $Model).Path
if ((Get-FileHash $Model -Algorithm SHA256).Hash -ne $hash) { throw "$Model is not the expected file (wrong SHA-256)." }
$null = New-Item -ItemType Directory -Force $Out
docker build -q -t promptos $PSScriptRoot; Test-Exit 'Docker build'
docker build -q -t promptos-iso (Join-Path $PSScriptRoot 'iso'); Test-Exit 'Docker build for the ISO'
$tar = Join-Path $Out 'rootfs.tar'
$id = docker create promptos-iso; Test-Exit 'Docker create'
docker export -o $tar $id; $rc = $LASTEXITCODE; $null = docker rm $id
if ($rc) { throw 'Docker export failed' }
docker run --rm -e "MODEL=/models/$(Split-Path $Model -Leaf)" -v "${Out}:/out" -v "$(Split-Path $Model):/models:ro" -v "$(Join-Path $PSScriptRoot 'iso'):/src:ro" debian:trixie bash /src/make-iso.sh; Test-Exit 'Making the ISO'
Remove-Item $tar
Get-FileHash (Join-Path $Out 'PromptOS.iso') -Algorithm SHA256 | Format-List Path, Hash
