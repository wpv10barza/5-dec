# Voice Studio 2026 — Windows

Default installation is now voice-only. No Wan, ComfyUI, GPU or API subscription needed for local mode.

```powershell
git pull --ff-only origin main
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-voice.ps1
```

Run as your normal Windows user. Accept the Python installer elevation only if Windows requests it. The installer downloads Python 3.11 if absent, creates a private venv, installs FFmpeg (via imageio-ffmpeg), sounddevice, numpy requests and Pedalboard, performs a real audio self-test, then opens the GUI. Install path: %LOCALAPPDATA%\VoiceStudio2026. Run Start-VoiceStudio.cmd in that directory next time. Use -NoLaunch to install and test without opening the GUI.

Local mode: record 1–120 seconds or select an audio file, select pitch, transform, listen, save WAV. Recorded-file pitch shifting is not AI voice cloning. Live mode is separate and uses Pedalboard. Rubber Band is used when available, otherwise FFmpeg pitch/tempo filters are used. Mic and speaker need Windows permissions and working audio devices.

ElevenLabs mode: optional authorized Voice ID and API key; explicitly confirm the upload and possible credits before sending. No cloud request during installation. API key is not saved. Official docs: https://elevenlabs.io/docs/api-reference/speech-to-speech/convert

Validation: local FFmpeg smoke tests performed in Linux using the same audio core; full Windows installation, GUI hardware, and real cloud calls not yet verified. See Actions.

## Restore normal Windows audio

Menu 13 runs Restore-Audio.ps1. It asks for confirmation, disables the Voice Studio Startup shortcut, stops only known Voice Studio Python scripts, and optionally installs AudioDeviceCmdlets from PSGallery with permission. Select physical playback and recording devices; virtual and stereo-mix devices are excluded. It sets defaults, unmutes, and sets playback 40%, recording 80%. It opens sound and volume mixer settings so you can disable CABLE Output Listen and reset per-app routing manually. In Zoom/Teams/Meet select physical mic and headphones. No driver is removed. This is a conventional configuration, not an exact rollback of previous settings. Optional -RestartAudio restarts Windows audio services and requires admin; close meetings first. -CheckOnly shows devices without changes, -SelfTest validates selection without touching devices.

## Automatic connection at Windows sign-in

First install the signed official VB-CABLE driver using menu 7 and restart Windows. Menu 10 prints Windows endpoints, installed audio driver and Pedalboard's device list. Both CABLE Input and CABLE Output must be visible. Menu 11 saves your exact physical mic, optional physical headphone monitor and pitch locally and explicitly asks for authorization before creating a visible per-user Startup shortcut. At sign-in the shortcut starts the route after eight seconds, without opening or joining any meeting, using the saved devices. Ctrl+C or close the console to stop capture. Menu 12 removes the shortcut; it does not stop a currently running route. The route fails safely if a saved device is absent. Do not open a second GUI LIVE route while automatic LIVE is running. Select CABLE Output in each meeting app once. If Windows shows both endpoints but Pedalboard does not, check disabled devices in mmsys.cpl and restart Voice Studio; hardware compatibility is not guaranteed.

## Console and headphone monitoring

Run PowerShell with -File "$env:LOCALAPPDATA\VoiceStudio2026\Start-Live.ps1" after installation. Choose one or two meeting apps, headphone-only preview, other app routing, signed VB-CABLE ZIP setup, GUI or sound settings. Use physical headphones at low volume, and select CABLE Output as microphone in each meeting app. Monitor reads CABLE Output and plays it at reduced gain. If monitoring fails, use mmsys.cpl > Recording > CABLE Output > Properties > Listen > headphones; do not enable both monitors. Natural pitch 0, gentle lower pitch -1.5 or -2.5 with mild EQ/compression. This is not neural voice conversion or a guarantee of formant preservation. Explicit start; no automatic meeting joining. Stop to change settings. Driver signature must verify or install manually from official source. Two apps share one audio feed; real devices must be tested.

## Live meetings on Windows

1. Install the official VB-CABLE driver from https://vb-audio.com/Cable/ (administrator only for the driver); restart Windows and open Voice Studio normally. Keep physical headphones as Windows playback output.
2. In Voice Studio choose a physical microphone and pitch (start at -2 or 0). The LIVE panel checks CABLE Input and CABLE Output.
3. Press Zoom, Teams or Meet and confirm that the microphone may be activated. The program starts local live processing and then attempts to open the registered desktop app/PWA, with an official web fallback.
4. In the meeting app select **CABLE Output (VB-Audio Virtual Cable)** as microphone and your physical headphones as speakers. This must be configured per app; the buttons do not override private settings or join meetings. Apps may remember the selected mic. Test the input meter before joining. If the driver was just installed, reopen Voice Studio.
5. Keep Voice Studio open. Press Detener LIVE to stop. To change pitch/buffer, stop and reconnect; select the physical microphone again in the meeting app when finished.

No cloud credits or AI model downloads for LIVE. It is live pitch/level processing, not neural voice cloning; the FFmpeg file conversion and LIVE may sound different. Use your own voice and comply with the meeting rules. No automatic meeting joining or recording. Physical hardware and actual meeting audio need a manual test; CI uses a fake device for the lifecycle test and a generated signal for DSP.

## Older optional video setup (not installed by default)

# AI Studio 2026

Windows 10/11 x64 installer for ComfyUI, Wan 2.2 Animate, audio tools, ElevenLabs and DreamAPI clients. The repository contains code, not large model binaries.

## Windows

Download/clone this repository. From PowerShell, inside the folder:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -CheckOnly
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -WithWan -Gpu nvidia
```

The second command installs packages via winget, creates an isolated Python environment and downloads models. Default installation path is %LOCALAPPDATA%\AIStudio2026. For audio only, omit -WithWan. For AMD or Intel use -Gpu amd or -Gpu intel, only if compatible upstream portable assets exist. Do not run ComfyUI as administrator. Start Start-ComfyUI.cmd as a normal user, then open http://127.0.0.1:8188. Search the Template Library for Wan2.2 Animate and follow its model/node prompts; additional models may be requested. Use a short clip and low resolution initially. 80 GB free disk space is a conservative initial guard, not a guarantee. A capable GPU is needed for practical inference.

## Cloud clients

Use your own or explicitly authorized media/voice. Do not commit API credentials. DreamAPI requires accessible media URLs; use approved private/signed links and never upload sensitive material without consent. Cloud requests may cost credits. Set keys in the current terminal only, preferably from a secret manager.

```powershell
$py="$env:LOCALAPPDATA\AIStudio2026\audio_env\Scripts\python.exe"
& $py .\studio.py --help
& $py .\studio.py tts YOUR_VOICE_ID "Hello" demo.mp3 --consent
& $py .\studio.py lipsync VIDEO_HTTPS_URL AUDIO_HTTPS_URL --consent
& $py .\studio.py translate VIDEO_HTTPS_URL es en --consent
& $py .\studio.py status TASK_ID
```

Set ELEVENLABS_API_KEY and DREAMAPI_KEY before real calls. Use ElevenLabs web interface for authorized voice creation. The status command returns the result URL once completed.

## Validation

See the Actions tab for CPU-only checks. Syntax and smoke checks do not establish successful full installation, GPU inference, or paid API calls. Linux cannot validate winget or Windows portable execution. Upstream package versions and model availability may change.

Official docs: https://docs.comfy.org/tutorials/video/wan/wan2-2-animate ; https://elevenlabs.io/docs/ ; https://api.newportai.com/api-docs/LipSync-2.0
