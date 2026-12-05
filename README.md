# Voice Studio 2026 — Windows

Default installation is now voice-only. No Wan, ComfyUI, GPU or API subscription needed for local mode.

```powershell
git pull --ff-only origin main
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-voice.ps1
```

Run as your normal Windows user. Accept the Python installer elevation only if Windows requests it. The installer downloads Python 3.11 if absent, creates a private venv, installs FFmpeg (via imageio-ffmpeg), sounddevice, numpy and requests, performs a real audio self-test, then opens the GUI. Install path: %LOCALAPPDATA%\VoiceStudio2026. Run Start-VoiceStudio.cmd in that directory next time. Use -NoLaunch to install and test without opening the GUI.

Local mode: record 1–120 seconds or select an audio file, select pitch, transform, listen, save WAV. Pitch shifting is not AI voice cloning and is not a real-time virtual microphone. Rubber Band is used when available, otherwise FFmpeg pitch/tempo filters are used. Mic and speaker need Windows permissions and working audio devices.

ElevenLabs mode: optional authorized Voice ID and API key; explicitly confirm the upload and possible credits before sending. No cloud request during installation. API key is not saved. Official docs: https://elevenlabs.io/docs/api-reference/speech-to-speech/convert

Validation: local FFmpeg smoke tests performed in Linux using the same audio core; full Windows installation, GUI hardware, and real cloud calls not yet verified. See Actions.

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
