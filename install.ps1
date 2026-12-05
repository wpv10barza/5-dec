# AI Studio - Windows 10/11 x64
[CmdletBinding()]
param([switch]$CheckOnly,[switch]$NoLaunch,[switch]$WithWan,[ValidateSet('nvidia','amd','intel','cpu')][string]$Gpu='nvidia',[string]$Root="$env:LOCALAPPDATA\AIStudio2026")
$ErrorActionPreference='Stop'
if (!$WithWan) { & "$PSScriptRoot\install-voice.ps1" -CheckOnly:$CheckOnly -NoLaunch:$NoLaunch; return }
$ProgressPreference='SilentlyContinue'
function Run([string]$Exe,[string[]]$Arguments) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Exe failed: $LASTEXITCODE" }
}
function Refresh-Path {
    $env:Path=[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')+';'+$env:Path
}
if ($CheckOnly) {
    Write-Output 'AI Studio installer loaded. No changes made.'
    if ($env:OS -eq 'Windows_NT') {
        Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion
        Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory
    }
    return
}
if ($env:OS -ne 'Windows_NT') { throw 'Run installation on Windows.' }
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Windows x64 required.' }
if (!(Get-Command winget -ErrorAction SilentlyContinue)) { throw 'Install Microsoft App Installer (winget) first.' }
foreach ($id in @('Git.Git','Python.Python.3.11','Gyan.FFmpeg','7zip.7zip','Microsoft.VCRedist.2015+.x64')) {
    Run 'winget' @('install','--id',$id,'--exact','--accept-package-agreements','--accept-source-agreements','--disable-interactivity')
}
Refresh-Path
New-Item -ItemType Directory -Force -Path $Root | Out-Null
$venv=Join-Path $Root 'audio_env'
if (!(Test-Path "$venv\Scripts\python.exe")) { Run 'py' @('-3.11','-m','venv',$venv) }
$py="$venv\Scripts\python.exe"
Run $py @('-m','pip','install','--upgrade','pip')
Run $py @('-m','pip','install','elevenlabs','requests','python-dotenv','soundfile','pydub','faster-whisper','huggingface_hub')
Run $py @('-m','pip','check')
Run 'ffmpeg' @('-version')
if (!$WithWan) {
    Write-Output 'Audio tools installed. Re-run with -WithWan to install ComfyUI and Wan models.'
    return
}
$drive=[System.IO.DriveInfo]::new([System.IO.Path]::GetPathRoot($Root))
if ($drive.AvailableFreeSpace -lt 80GB) { throw 'At least 80 GB free recommended before downloading Wan.' }
if ($Gpu -eq 'cpu') { Write-Warning 'CPU inference for Wan 14B is impractical; use a GPU or Comfy Cloud.' }
$release=Invoke-RestMethod 'https://api.github.com/repos/Comfy-Org/ComfyUI/releases/latest'
$assetGpu=$Gpu
if ($Gpu -eq 'cpu') { $assetGpu='nvidia' }
$asset=$release.assets | Where-Object { $_.name -eq "ComfyUI_windows_portable_$assetGpu.7z" } | Select-Object -First 1
if (!$asset) { throw "No matching portable asset. Review https://github.com/Comfy-Org/ComfyUI/releases/latest" }
$archive=Join-Path $Root $asset.name
$main=Get-ChildItem $Root -Recurse -Filter main.py -ErrorAction SilentlyContinue | Where-Object {$_.Directory.Name -eq 'ComfyUI'} | Select-Object -First 1
if (!$main) {
    Run 'curl.exe' @('-fL','--retry','3','-C','-',$asset.browser_download_url,'-o',$archive)
    if ((Get-Item $archive).Length -ne $asset.size) { throw 'Incomplete archive' }
    $seven=Join-Path $env:ProgramFiles '7-Zip\7z.exe'
    Run $seven @('x',$archive,"-o$Root",'-y')
    $main=Get-ChildItem $Root -Recurse -Filter main.py | Where-Object {$_.Directory.Name -eq 'ComfyUI'} | Select-Object -First 1
}
if (!$main) { throw 'ComfyUI main.py missing.' }
$comfy=$main.Directory.FullName
$portable=Split-Path $comfy
$embedded=Join-Path $portable 'python_embeded\python.exe'
if (!(Test-Path $embedded)) { throw 'Embedded Python missing.' }
$nodes=@{
 'ComfyUI-KJNodes'='https://github.com/kijai/ComfyUI-KJNodes.git'
 'comfyui_controlnet_aux'='https://github.com/Fannovel16/comfyui_controlnet_aux.git'
 'ComfyUI-segment-anything-2'='https://github.com/kijai/ComfyUI-segment-anything-2.git'
}
foreach ($name in $nodes.Keys) {
    $dir=Join-Path "$comfy\custom_nodes" $name
    if (!(Test-Path $dir)) { Run 'git' @('clone','--depth','1',$nodes[$name],$dir) }
    $req=Join-Path $dir 'requirements.txt'
    if (Test-Path $req) { Run $embedded @('-m','pip','install','-r',$req) }
}
Run $py @("$PSScriptRoot\models.py",$comfy)
$launch=Join-Path $Root 'Start-ComfyUI.cmd'
$flags=''
if ($Gpu -eq 'cpu') { $flags='--cpu' }
if ($Gpu -eq 'intel') { $flags='--directml' ; Write-Warning 'Intel launch options depend on the portable package; prefer its bundled launcher.'; $flags='' }
@('@echo off',"cd /d `"$portable`"","`"$embedded`" -s `"$comfy\main.py`" --listen 127.0.0.1 --windows-standalone-build $flags",'pause') | Set-Content -Encoding ASCII $launch
Write-Output "Install steps completed. Launch: $launch"
Write-Output 'Open http://127.0.0.1:8188 and search Templates for Wan2.2 Animate.'
Write-Output 'First inference and GPU compatibility are not yet validated.'
