[CmdletBinding()]
param([switch]$CheckOnly,[switch]$SelfTest,[switch]$RestartAudio,[switch]$NoSettings)
$ErrorActionPreference='Stop'
$root=Join-Path $env:LOCALAPPDATA 'VoiceStudio2026'
function Get-PhysicalCandidates($Devices,[string]$Type) {
    @($Devices | Where-Object {
        $_.Type -eq $Type -and $_.Name -notmatch 'CABLE|VB-Audio|Voicemeeter|Virtual|Stereo Mix|Mezcla|Loopback|What U Hear'
    } | Sort-Object @{Expression={if ($_.Name -match 'Realtek') {0} else {1}}},Name)
}
function Select-Physical($Devices,[string]$Type) {
    $items=@(Get-PhysicalCandidates $Devices $Type)
    if (!$items.Count) { throw "No physical $Type device detected." }
    Write-Host "Choose physical $Type device:"
    for ($i=0;$i -lt $items.Count;$i++) { Write-Host ($i+1) $items[$i].Name }
    do {
        $n=0
        $valid=[int]::TryParse((Read-Host 'Number (0 cancels)'),[ref]$n)
    } until ($valid -and $n -ge 0 -and $n -le $items.Count)
    if ($n -eq 0) { throw 'Device selection canceled.' }
    return $items[$n-1]
}
if ($SelfTest) {
    $devices=@(
        [pscustomobject]@{Type='Playback';Name='CABLE Input';ID='1'},
        [pscustomobject]@{Type='Playback';Name='Speakers Realtek';ID='2'},
        [pscustomobject]@{Type='Recording';Name='Stereo Mix Realtek';ID='3'},
        [pscustomobject]@{Type='Recording';Name='Mic Realtek';ID='4'},
        [pscustomobject]@{Type='Recording';Name='CABLE Output';ID='5'}
    )
    $p=@(Get-PhysicalCandidates $devices 'Playback')
    $r=@(Get-PhysicalCandidates $devices 'Recording')
    if ($p.Count -ne 1 -or $p[0].ID -ne '2' -or $r.Count -ne 1 -or $r[0].ID -ne '4') { throw 'Physical device selection test failed.' }
    Write-Host 'Restore audio selection self-test passed. No changes made.'
    return
}
if ($CheckOnly) {
    Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue | Format-Table Status,FriendlyName -AutoSize
    Write-Host 'Diagnostic only. No changes made.'
    return
}
Write-Host 'This stops Voice Studio and disables its automatic microphone startup. Close meetings first.'
if ((Read-Host 'Continue? [s/N]') -ne 's') { return }
$shortcut=Join-Path ([Environment]::GetFolderPath('Startup')) 'Voice Studio LIVE.lnk'
if (Test-Path -LiteralPath $shortcut) { Remove-Item -LiteralPath $shortcut -Force }
# Only stop Python processes running the known scripts within this installation.
$prefix=[regex]::Escape($root.TrimEnd('\'))+'\\'
Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match '^python(w)?\.exe$' -and
    $_.CommandLine -match ($prefix+'(?:app\\(?:meeting_cli|voice_app)\.py|(?:live_voice|meeting_voice)\.py)(?:"|\s|$)')
} | ForEach-Object {
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
}
if ($RestartAudio) {
    $principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Write-Warning 'RestartAudio requires administrator. Skipping service restart.'
    } else {
        try {
            Stop-Service Audiosrv -Force
            Restart-Service AudioEndpointBuilder -Force
        } finally {
            Start-Service Audiosrv
        }
    }
}
try {
    if (!(Get-Module -ListAvailable AudioDeviceCmdlets)) {
        Write-Host 'Optional AudioDeviceCmdlets module from PowerShell Gallery enables default-device selection.'
        if ((Read-Host 'Install this module for current user? [s/N]') -eq 's') {
            [Net.ServicePointManager]::SecurityProtocol=[Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            Install-Module AudioDeviceCmdlets -Scope CurrentUser -Repository PSGallery -ErrorAction Stop
        }
    }
    if (Get-Module -ListAvailable AudioDeviceCmdlets) {
        Import-Module AudioDeviceCmdlets -ErrorAction Stop
        $devices=Get-AudioDevice -List
        $speaker=Select-Physical $devices 'Playback'
        $mic=Select-Physical $devices 'Recording'
        Set-AudioDevice -ID $speaker.ID | Out-Host
        Set-AudioDevice -ID $mic.ID | Out-Host
        Set-AudioDevice -PlaybackMute $false
        Set-AudioDevice -PlaybackVolume 40
        Set-AudioDevice -RecordingMute $false
        Set-AudioDevice -RecordingVolume 80
        Get-AudioDevice -Playback | Out-Host
        Get-AudioDevice -Recording | Out-Host
    } else {
        Write-Warning 'Set physical playback and recording defaults manually in Windows sound settings.'
    }
} catch {
    Write-Warning ("Automatic device selection not completed: "+$_.Exception.Message)
}
Write-Host 'VB-CABLE and Realtek drivers were not removed.'
Write-Host 'In Sound > Recording > CABLE Output > Properties > Listen: disable Listen to this device.'
Write-Host 'In Volume mixer: Reset app sound devices and volumes. In meeting apps select physical mic and headphones.'
Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue | Format-Table Status,FriendlyName -AutoSize
if (!$NoSettings) {
    Start-Process 'control.exe' -ArgumentList 'mmsys.cpl'
    Start-Process 'ms-settings:apps-volume'
}
