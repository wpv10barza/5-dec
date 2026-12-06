"""Local live microphone routing. No recording, cloud API or meeting access."""
import math
import os
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser

PLATFORMS = {
    "Zoom": "https://zoom.us/join",
    "Teams": "https://teams.microsoft.com/",
    "Meet": "https://meet.google.com/",
}
GUIDES = {
    "Zoom": "Zoom > Configuración > Audio > Micrófono.",
    "Teams": "Teams > Configuración > Dispositivos > Micrófono.",
    "Meet": "Meet > Configuración > Audio > Micrófono.",
}
DRIVER_URL = "https://vb-audio.com/Cable/"


def physical_mics(names):
    return [n for n in names if not any(
        word in n.casefold() for word in
        ("cable", "voicemeeter", "loopback", "stereo mix", "mezcla estéreo",
         "virtual", "what u hear"))]


def choose_cable(inputs, outputs):
    cable = next((n for n in outputs if "cable input" in n.casefold()), None)
    if not cable or not any("cable output" in n.casefold() for n in inputs):
        raise RuntimeError("Falta VB-CABLE Input/Output. Instala el controlador oficial, reinicia Windows y vuelve a abrir Voice Studio.")
    return cable


def make_board(pitch):
    from pedalboard import Pedalboard, PitchShift, Compressor, Limiter
    if not math.isfinite(pitch) or not -12 <= pitch <= 12:
        raise ValueError("Tono fuera de rango.")
    effects = [] if abs(pitch) < 0.01 else [PitchShift(semitones=pitch)]
    return Pedalboard(effects + [Compressor(threshold_db=-20, ratio=2.0),
                                Limiter(threshold_db=-3)])


def stream_worker(mic, cable, pitch, buffer, stop, events, stream_class=None):
    try:
        if stream_class is None:
            from pedalboard.io import AudioStream
            stream_class = AudioStream
        inputs = list(stream_class.input_device_names)
        outputs = list(stream_class.output_device_names)
        if mic not in physical_mics(inputs):
            raise RuntimeError("Selecciona un micrófono físico disponible.")
        if cable != choose_cable(inputs, outputs):
            raise RuntimeError("La salida virtual cambió. Actualiza los dispositivos.")
        board = make_board(pitch)
        if stop.is_set():
            return
        with stream_class(input_device_name=mic, output_device_name=cable,
                          plugins=board, buffer_size=buffer,
                          num_input_channels=1, num_output_channels=2,
                          allow_feedback=True) as stream:
            if not stream.running:
                raise RuntimeError("No se inició el flujo de audio.")
            if not stop.is_set():
                events.put(("ready", f"{stream.sample_rate:.0f} Hz"))
            while not stop.wait(0.2):
                if not stream.running:
                    raise RuntimeError("El dispositivo de audio se desconectó.")
    except Exception as exc:
        events.put(("error", str(exc)))
    finally:
        events.put(("stopped", ""))


def launch_platform(platform):
    """Prefer a registered Windows desktop/PWA app; otherwise open official web."""
    if platform not in PLATFORMS:
        raise ValueError("Plataforma no válida.")
    if os.name == "nt":
        if platform == "Zoom":
            candidates = [
                os.path.join(os.environ.get("APPDATA", ""), "Zoom", "bin", "Zoom.exe"),
                os.path.join(os.environ.get("ProgramFiles", ""), "Zoom", "bin", "Zoom.exe"),
                os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Zoom", "bin", "Zoom.exe"),
            ]
            for exe in candidates:
                if os.path.isabs(exe) and os.path.isfile(exe):
                    try:
                        os.startfile(exe)
                        return "aplicación de escritorio"
                    except OSError:
                        continue
        # Start menu registrations also cover modern Teams and installed PWAs.
        try:
            import json
            ps = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
                capture_output=True, encoding="utf-8", errors="replace", timeout=8,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if result.returncode == 0 and result.stdout.strip():
                apps = json.loads(result.stdout)
                if isinstance(apps, dict):
                    apps = [apps]
                allowed = {"Zoom": ("zoom", "zoom workplace"),
                           "Teams": ("microsoft teams", "teams", "microsoft teams (work or school)"),
                           "Meet": ("google meet", "meet")}[platform]
                app = next((a for a in apps
                            if a.get("Name", "").casefold() in allowed and a.get("AppID")), None)
                if app:
                    subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + app["AppID"]])
                    return "aplicación registrada en Windows"
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    if webbrowser.open(PLATFORMS[platform]):
        return "navegador"
    raise RuntimeError("No se pudo abrir la plataforma. Ábrela manualmente.")


class MeetingPanel(ttk.LabelFrame):
    def __init__(self, parent, pitch_var, before_start):
        super().__init__(parent, text="Reuniones · voz en vivo (local)", padding=8)
        self.pitch_var = pitch_var
        self.before_start = before_start
        self.phase = "idle"
        self.worker = None
        self.stop_event = None
        self.events = queue.Queue()
        self.platform = None
        self.cable = None
        self.status = tk.StringVar(value="Selecciona el micrófono físico y una plataforma.")
        self.mic = tk.StringVar()
        self.buffer = tk.StringVar(value="512")
        row = ttk.Frame(self); row.pack(fill="x")
        ttk.Label(row, text="Micrófono:").pack(side="left")
        self.mic_box = ttk.Combobox(row, textvariable=self.mic, state="readonly", width=35)
        self.mic_box.pack(side="left", fill="x", expand=True, padx=4)
        self.refresh_button = ttk.Button(row, text="Actualizar", command=self.refresh)
        self.refresh_button.pack(side="left")
        row = ttk.Frame(self); row.pack(fill="x", pady=(4, 0))
        self.platform_buttons = []
        for platform in PLATFORMS:
            b = ttk.Button(row, text=platform, command=lambda p=platform:self.connect(p))
            b.pack(side="left", padx=(0,4))
            self.platform_buttons.append(b)
        self.stop_button = ttk.Button(row, text="Detener LIVE", command=self.stop, state="disabled")
        self.stop_button.pack(side="left", padx=4)
        row = ttk.Frame(self); row.pack(fill="x", pady=4)
        ttk.Label(row, text="Búfer:").pack(side="left")
        self.buffer_box = ttk.Combobox(row, textvariable=self.buffer, state="readonly",
                                       values=("256","512","1024","2048"), width=6)
        self.buffer_box.pack(side="left", padx=4)
        ttk.Button(row, text="Instalar VB-CABLE", command=lambda:webbrowser.open(DRIVER_URL)).pack(side="left")
        ttk.Label(self, textvariable=self.status, wraplength=600).pack(anchor="w")
        self.refresh()
        self.after(100, self.poll)

    @property
    def active(self):
        return self.phase != "idle"

    def refresh(self):
        if self.active:
            return
        try:
            from pedalboard.io import AudioStream
            inputs = list(AudioStream.input_device_names)
            outputs = list(AudioStream.output_device_names)
            mics = physical_mics(inputs)
            self.mic_box["values"] = mics
            if self.mic.get() not in mics:
                default = AudioStream.default_input_device_name
                self.mic.set(default if default in mics else (mics[0] if mics else ""))
            self.cable = choose_cable(inputs, outputs)
            self.status.set("VB-CABLE disponible. Selecciona el tono y pulsa Zoom, Teams o Meet.")
            if not mics:
                self.status.set("VB-CABLE disponible, pero no hay micrófono físico.")
        except Exception as exc:
            self.cable = None
            self.status.set(str(exc))

    def state(self, phase):
        self.phase = phase
        self.mic_box.configure(state="disabled" if self.active else "readonly")
        self.buffer_box.configure(state="disabled" if self.active else "readonly")
        self.refresh_button.configure(state="disabled" if self.active else "normal")
        for b in self.platform_buttons:
            b.configure(state="disabled" if phase in ("starting", "stopping") else "normal")
        self.stop_button.configure(state="normal" if phase in ("starting", "live") else "disabled")

    def connect(self, platform):
        if self.phase == "live":
            self.open_platform(platform)
            return
        if self.active:
            return
        self.refresh()
        if not self.cable or not self.mic.get():
            messagebox.showwarning("Audio no disponible", self.status.get(), parent=self)
            return
        if not self.before_start():
            return
        if not messagebox.askokcancel("Activar micrófono en vivo",
                "Se enviará tu voz en directo a CABLE Output. Usa auriculares, "
                "selecciona ese micrófono en la reunión y respeta las reglas de la sesión. "
                "No se grabará ni se enviará audio a ElevenLabs. ¿Activar?", parent=self):
            return
        self.platform = platform
        self.stop_event = threading.Event()
        self.state("starting")
        pitch = self.pitch_var.get()
        self.status.set(f"Conectando {self.mic.get()} a {self.cable}...")
        self.worker = threading.Thread(target=stream_worker, daemon=True, args=(
            self.mic.get(), self.cable, pitch, int(self.buffer.get()),
            self.stop_event, self.events))
        self.worker.start()

    def open_platform(self, platform):
        self.platform = platform
        self.status.set("LIVE activo. " + GUIDES[platform] +
                        " Elige CABLE Output y auriculares como altavoces.")
        def launch():
            try:
                method = launch_platform(platform)
                self.events.put(("launched", (platform, method)))
            except Exception as exc:
                self.events.put(("launch_error", str(exc)))
        threading.Thread(target=launch, daemon=True).start()

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "ready" and self.phase == "starting":
                    self.state("live")
                    self.open_platform(self.platform)
                elif kind == "error":
                    self.status.set("Error LIVE: " + value)
                    messagebox.showerror("Audio LIVE", value, parent=self)
                elif kind == "stopped":
                    if self.phase == "stopping":
                        self.status.set("LIVE detenido. Puedes volver al micrófono físico.")
                    self.state("idle")
                elif kind == "launched" and self.phase == "live":
                    platform, method = value
                    if platform == self.platform:
                        self.status.set(f"LIVE activo · {platform} ({method}). "
                                        + GUIDES[platform] + " Elige CABLE Output y auriculares.")
                elif kind == "launch_error" and self.phase == "live":
                    self.status.set("LIVE activo; abre la reunión manualmente. " + value)
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def stop(self):
        if self.stop_event and self.active:
            self.state("stopping")
            self.stop_event.set()
            self.status.set("Deteniendo micrófono en vivo...")

    def shutdown(self):
        if self.worker and self.worker.is_alive():
            self.stop()
            self.worker.join(timeout=3)
        return not (self.worker and self.worker.is_alive())
