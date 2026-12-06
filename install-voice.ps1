[CmdletBinding()]
param([switch]$CheckOnly,[switch]$NoLaunch,[string]$Root="$env:LOCALAPPDATA\VoiceStudio2026")
$ErrorActionPreference='Stop'
function Run([string]$Exe,[string[]]$Arguments) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Exe failed with exit code $LASTEXITCODE" }
}
if ($CheckOnly) { Write-Output 'Voice Studio: no changes made.'; return }
if ($env:OS -ne 'Windows_NT') { throw 'This installer is for Windows.' }
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Windows x64 required.' }
function Find-Python {
    $candidates=@("$env:LOCALAPPDATA\Programs\Python\Python311\python.exe","$env:ProgramFiles\Python311\python.exe")
    $launcher=Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) {
        try {
            $out=& $launcher.Source -3.11 -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $out) { $candidates=@($out)+$candidates }
        } catch {}
    }
    $onPath=Get-Command python.exe -ErrorAction SilentlyContinue
    if ($onPath -and $onPath.Source -notlike '*WindowsApps*') {
        try {
            $version=& $onPath.Source -c 'import sys; print(sys.version_info.major*100+sys.version_info.minor)' 2>$null
            if ($LASTEXITCODE -eq 0 -and $version -eq '311') { $candidates=@($onPath.Source)+$candidates }
        } catch {}
    }
    foreach ($p in $candidates) { if (Test-Path -LiteralPath $p -PathType Leaf) { return $p } }
    return $null
}
$python=Find-Python
if (!$python) {
    if (!(Get-Command winget.exe -ErrorAction SilentlyContinue)) { throw 'Install Microsoft App Installer or Python 3.11 x64 from python.org first.' }
    & winget.exe install --id Python.Python.3.11 --exact --source winget --accept-package-agreements --accept-source-agreements --disable-interactivity
    $env:Path=[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')+';'+$env:Path
    $python=Find-Python
    if (!$python) { throw 'Python 3.11 not found after installation. Reopen PowerShell and run again.' }
}
New-Item -ItemType Directory -Path $Root -Force | Out-Null
$venv=Join-Path $Root 'venv'
$py=Join-Path $venv 'Scripts\python.exe'
if (!(Test-Path $py)) { Run $python @('-m','venv',$venv) }
Run $py @('-m','pip','install','--upgrade','pip')
Run $py @('-m','pip','install','--only-binary=:all:','-r',"$PSScriptRoot\voice-requirements.txt")
Run $py @('-m','pip','check')
Run $py @('-c','import tkinter, sounddevice, numpy, imageio_ffmpeg, requests, pedalboard')
$app=Join-Path $Root 'app'
New-Item -ItemType Directory -Path $app -Force | Out-Null
Copy-Item "$PSScriptRoot\voice_core.py","$PSScriptRoot\voice_app.py","$PSScriptRoot\meeting_live.py","$PSScriptRoot\meeting_cli.py" -Destination $app -Force
Run $py @("$app\voice_core.py")
Run $py @("$PSScriptRoot\test_meeting_live.py")
Write-Output "For meetings install VB-CABLE separately: https://vb-audio.com/Cable/"
$cmd=Join-Path $Root 'Start-VoiceStudio.cmd'
@('@echo off',"cd /d `"$app`"","`"$py`" `"$app\voice_app.py`"",'if errorlevel 1 pause') | Set-Content -Path $cmd -Encoding ASCII
Copy-Item "$PSScriptRoot\Start-Live.ps1","$PSScriptRoot\Restore-Audio.ps1" -Destination $Root -Force
Write-Output "Voice Studio installed. Launcher: $cmd"
Write-Output "Console menu: $Root\Start-Live.ps1"
if (!$NoLaunch) { Run $py @("$app\voice_app.py") }
