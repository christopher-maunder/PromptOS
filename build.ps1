<#
Builds PromptOS and creates a Hyper-V virtual machine for it.
Needs: Windows with Hyper-V, Docker Desktop running, and an administrator (or Hyper-V Administrators) account.
Example: .\build.ps1 -Name PromptOS
#>
param(
  [string]$Name = 'PromptOS',
  [string]$Folder = 'C:\Hyper-V',           # the VM's files go in <Folder>\<Name>
  [string]$Model,                            # path to Qwen3.5-4B-Q4_K_M.gguf; downloaded (2.7 GB) if not given
  [int]$Cpu = [math]::Max(4, [Environment]::ProcessorCount / 2),
  [int]$MemoryGB = 10,
  [string]$Switch = 'Default Switch'
)
$ErrorActionPreference = 'Stop'
$file = 'Qwen3.5-4B-Q4_K_M.gguf'
$url  = "https://huggingface.co/lmstudio-community/Qwen3.5-4B-GGUF/resolve/main/$file"
$hash = '25082a7dd3776cc3c741c6347d3bd04523f05796607b3fbc32fa3a25dfa1418c'
function Test-Exit($what) { if ($LASTEXITCODE) { throw "$what failed (exit code $LASTEXITCODE)" } }

if (Get-VM -Name $Name -ErrorAction Ignore) { throw "A VM called $Name already exists. Choose another -Name." }
$out = Join-Path $Folder $Name
if (Test-Path (Join-Path $out '*.vhdx')) { throw "$out already holds a disk. Choose another -Name." }
$null = New-Item -ItemType Directory -Force $out

if (-not $Model) {
  $Model = Join-Path $PSScriptRoot "out\$file"
  if (-not (Test-Path $Model)) {
    $null = New-Item -ItemType Directory -Force (Split-Path $Model)
    Write-Host "Downloading the language model (2.7 GB)..."
    curl.exe -fL --retry 3 -o "$Model.part" $url; Test-Exit 'Model download'
    Move-Item "$Model.part" $Model
  }
}
$Model = (Resolve-Path $Model).Path
if ((Split-Path $Model -Leaf) -ne $file) { throw "The model file must be called $file" }
if ((Get-FileHash $Model -Algorithm SHA256).Hash -ne $hash) { throw "$Model is not the expected file (wrong SHA-256)." }

Write-Host 'Building the system...'
docker build -q -t promptos $PSScriptRoot; Test-Exit 'Docker build'
$tar = Join-Path $out 'rootfs.tar'
$id = docker create promptos; Test-Exit 'Docker create'
docker export -o $tar $id; $rc = $LASTEXITCODE; $null = docker rm $id
if ($rc) { throw 'Docker export failed' }

Write-Host 'Making the disks...'
docker run --rm -v "${out}:/out" -v "$(Split-Path $Model):/models:ro" -v "${PSScriptRoot}:/src:ro" debian:trixie bash /src/make-disk.sh; Test-Exit 'Making the disks'
Remove-Item $tar
$disk, $models = 'PromptOS.vhdx', 'models.vhdx' | ForEach-Object { Join-Path $out $_ }
foreach ($f in $disk, $models) { fsutil sparse setflag $f 0 | Out-Null }

Write-Host 'Creating the virtual machine...'
$null = New-VM -Name $Name -Path $Folder -Generation 2 -MemoryStartupBytes ($MemoryGB * 1GB) -VHDPath $disk -SwitchName $Switch
Add-VMHardDiskDrive -VMName $Name -Path $models
Set-VM -Name $Name -ProcessorCount $Cpu -StaticMemory -AutomaticCheckpointsEnabled $false -CheckpointType Standard `
  -SnapshotFileLocation $out -SmartPagingFilePath $out -AutomaticStartAction Nothing -AutomaticStopAction ShutDown
# The startup files are not signed, so Secure Boot has to be off for this VM.
Set-VMFirmware -VMName $Name -EnableSecureBoot Off -FirstBootDevice (Get-VMHardDiskDrive $Name | Where-Object Path -eq $disk)
Set-VMVideo -VMName $Name -HorizontalResolution 1280 -VerticalResolution 800 -ResolutionType Single
Write-Host "Done. Start it with:  Start-VM $Name; vmconnect localhost $Name"
