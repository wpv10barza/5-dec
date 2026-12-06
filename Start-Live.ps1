[CmdletBinding()]
param([string]$CableZip)
$ErrorActionPreference='Stop'
$root=Join-Path $env:LOCALAPPDATA 'VoiceStudio2026'
$py=Join-Path $root 'venv\Scripts\python.exe'
$app=Join-Path $root 'app'
if (!(Test-Path $py)) { throw 'Run install-voice.ps1 first.' }
function Install-Cable {
    if (Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue | Where-Object {$_.Status -eq 'OK' -and $_.FriendlyName -match 'CABLE Input'}) {
        Write-Host 'CABLE Input already present. Check CABLE Output in sound settings.'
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
    Write-Host '0. Exit'
    $option=Read-Host 'Choose'
    $mode=@{'1'='zoom';'2'='teams';'3'='meet';'4'='two';'5'='listen';'6'='route'}[$option]
    if ($mode) {
        & $py "$app\meeting_cli.py" --mode $mode
        if ($LASTEXITCODE -ne 0) { Write-Warning 'LIVE error. Check audio devices.' }
        continue
    }
    switch ($option) {
        '7' { try { Install-Cable } catch { Write-Warning $_.Exception.Message } }
        '8' { & $py "$app\voice_app.py" }
        '9' { Start-Process 'control.exe' -ArgumentList 'mmsys.cpl' }
        '0' { return }
        default { Write-Host 'Invalid choice.' }
    }
}
