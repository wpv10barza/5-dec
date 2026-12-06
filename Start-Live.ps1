[CmdletBinding()]
param([string]$CableZip,[switch]$AutoStart)
$ErrorActionPreference='Stop'
$root=Join-Path $env:LOCALAPPDATA 'VoiceStudio2026'
$py=Join-Path $root 'venv\Scripts\python.exe'
$app=Join-Path $root 'app'
if (!(Test-Path $py)) { throw 'Run install-voice.ps1 first.' }
$config=Join-Path $root 'live-config.json'
$startup=[Environment]::GetFolderPath('Startup')
$shortcut=Join-Path $startup 'Voice Studio LIVE.lnk'
if ($AutoStart) {
    Write-Host 'VOICE STUDIO: automatic local microphone route. Ctrl+C or close this window to stop.'
    Start-Sleep -Seconds 8
    & $py "$app\meeting_cli.py" --mode auto --config $config
    if ($LASTEXITCODE -ne 0) { Write-Warning 'Automatic connection failed. Run diagnostic menu and configure again.'; Read-Host 'Enter to close' }
    return
}
function Diagnose {
    Write-Host 'Windows audio endpoints:'
    Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue | Format-Table Status,FriendlyName -AutoSize
    Write-Host 'VB-Audio driver:'
    Get-PnpDevice -Class Media -ErrorAction SilentlyContinue | Where-Object FriendlyName -Match 'VB-Audio|CABLE' | Format-Table Status,FriendlyName -AutoSize
    & $py "$app\meeting_cli.py" --mode diagnose
}
function Enable-Auto {
    & $py "$app\meeting_cli.py" --mode configure --config $config
    if ($LASTEXITCODE -ne 0) { Write-Warning 'Configuration not completed.'; return }
    $shell=New-Object -ComObject WScript.Shell
    $lnk=$shell.CreateShortcut($shortcut)
    $lnk.TargetPath="$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $lnk.Arguments='-NoProfile -ExecutionPolicy Bypass -File "'+$PSCommandPath+'" -AutoStart'
    $lnk.WorkingDirectory=$root
    $lnk.WindowStyle=1
    $lnk.Save()
    Write-Host 'Automatic LIVE enabled at sign-in; no meeting will be opened. Option 12 disables it.'
}
function Install-Cable {
    $endpoints=@(Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue | Where-Object {$_.Status -eq 'OK'})
    if (($endpoints | Where-Object FriendlyName -Match 'CABLE Input') -and ($endpoints | Where-Object FriendlyName -Match 'CABLE Output')) {
        Write-Host 'Both cable endpoints present. Run option 10 to verify Python detection.'
        return
    }
    $zip=$CableZip
    if (!$zip) { $zip=Read-Host 'Path of official VBCABLE ZIP' }
    $zip=$zip.Trim('"')
    if (!(Test-Path -LiteralPath $zip -PathType Leaf)) { throw 'ZIP not found.' }
    $dir=Join-Path $env:TEMP ('VoiceStudio-Cable-'+[guid]::NewGuid().ToString())
    Expand-Archive -LiteralPath $zip -DestinationPath $dir
    $exe=Get-ChildItem -LiteralPath $dir -Recurse -File -Filter 'VBCABLE_Setup_x64.exe' | Select-Object -First 1
    if (!$exe) { throw '64-bit setup not found.' }
    $sig=Get-AuthenticodeSignature -FilePath $exe.FullName
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'VB-Audio|Vincent Burel') {
        throw 'Publisher/signature not verified. Verify at https://vb-audio.com/Cable/ and install manually.'
    }
    Write-Host $sig.SignerCertificate.Subject
    if ((Read-Host 'Run signed installer as administrator? [s/N]') -ne 's') { return }
    Start-Process -FilePath $exe.FullName -WorkingDirectory $exe.DirectoryName -Verb RunAs -Wait
    Write-Host 'Click Install Driver, then restart Windows.'
}
while ($true) {
    Write-Host ''
    Write-Host 'VOICE STUDIO 2026 LIVE'
    Write-Host '1. Zoom'
    Write-Host '2. Teams'
    Write-Host '3. Meet'
    Write-Host '4. Open two meeting apps'
    Write-Host '5. Hear my voice (headphones, no meeting)'
    Write-Host '6. Other app / virtual mic only'
    Write-Host '7. Install VB-CABLE from ZIP'
    Write-Host '8. Open Voice Studio GUI'
    Write-Host '9. Windows sound settings'
    Write-Host '10. Diagnose VB-CABLE and audio devices'
    Write-Host '11. Configure automatic LIVE at Windows sign-in'
    Write-Host '12. Disable automatic LIVE at sign-in'
    Write-Host '13. Restore normal Windows audio (physical mic and speakers)'
    Write-Host '0. Exit'
    $option=Read-Host 'Choose'
    $mode=@{'1'='zoom';'2'='teams';'3'='meet';'4'='two';'5'='listen';'6'='route'}[$option]
    if ($mode) {
        if ($mode -ne 'listen') {
            & $py "$app\meeting_cli.py" --mode diagnose
            if ($LASTEXITCODE -ne 0) {
                Write-Warning 'VB-CABLE is not ready. Install option 7, restart, then option 10.'
                if ($CableZip -and (Read-Host 'Open signed driver installer now? [s/N]') -eq 's') {
                    try { Install-Cable } catch { Write-Warning $_.Exception.Message }
                }
                continue
            }
        }
        & $py "$app\meeting_cli.py" --mode $mode
        if ($LASTEXITCODE -ne 0) { Write-Warning 'LIVE error. Check audio devices.' }
        continue
    }
    switch ($option) {
        '7' { try { Install-Cable } catch { Write-Warning $_.Exception.Message } }
        '8' { & $py "$app\voice_app.py" }
        '9' { Start-Process 'control.exe' -ArgumentList 'mmsys.cpl' }
        '10' { Diagnose }
        '11' { Enable-Auto }
        '12' { if (Test-Path -LiteralPath $shortcut) { Remove-Item -LiteralPath $shortcut -Force }; Write-Host 'Automatic start disabled. Close any running LIVE window.' }
        '13' { try { & "$root\Restore-Audio.ps1" } catch { Write-Warning $_.Exception.Message } }
        '0' { return }
        default { Write-Host 'Invalid choice.' }
    }
}
