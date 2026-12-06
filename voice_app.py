"""Voice Studio: local by default, optional authorized cloud conversion."""
import os
import queue
import shutil
import tempfile
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import wave
from urllib.parse import quote
from voice_core import convert, run
from meeting_live import MeetingPanel, physical_mics

def cloud_convert(source, target, key, voice_id):
    import requests
    if not key or not voice_id:
        raise ValueError("Ingresa API key y Voice ID.")
    url = "https://api.elevenlabs.io/v1/voice-changer/" + quote(voice_id, safe="")
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp)/"source.wav"
        run("-y","-i",source,"-vn","-ar","44100","-ac","1",audio)
        with audio.open("rb") as f:
            response = requests.post(url, headers={"xi-api-key":key,"Accept":"audio/mpeg"},
                files={"audio":("voice.wav",f,"audio/wav")},
                data={"model_id":"eleven_multilingual_sts_v2"},
                params={"output_format":"mp3_44100_128"}, timeout=(15,180))
        if not response.ok:
            raise RuntimeError(f"ElevenLabs HTTP {response.status_code}: {response.text[:300]}")
        mp3=Path(tmp)/"result.mp3"
        mp3.write_bytes(response.content)
        run("-y","-i",mp3,"-ar","48000","-ac","1",target)

class App:
    def __init__(self, root):
        self.root=root
        root.title("Voice Studio 2026 | Windows")
        root.geometry("740x830")
        root.minsize(640,760)
        self.tmp=tempfile.TemporaryDirectory(prefix="voice_studio_")
        self.base=Path(self.tmp.name)
        self.source=None
        self.result=None
        self.busy=False
        self.events=queue.Queue()
        self.status=tk.StringVar(value="Carga un audio o graba tu propia voz.")
        self.pitch=tk.DoubleVar(value=-1.5)
        self.duration=tk.StringVar(value="10")
        self.preserve=tk.BooleanVar(value=True)
        self.key=tk.StringVar()
        self.voice_id=tk.StringVar()
        self.buttons=[]
        panel=ttk.Frame(root,padding=18)
        panel.pack(fill="both",expand=True)
        ttk.Label(panel,text="Voice Studio",font=("Segoe UI",22,"bold")).pack(anchor="w")
        ttk.Label(panel,text="Procesamiento local gratuito · sin cuenta ni GPU").pack(anchor="w",pady=(0,12))
        def button(parent,text,command):
            b=ttk.Button(parent,text=text,command=command)
            b.pack(side="left",padx=4,pady=4)
            self.buttons.append(b)
        row=ttk.Frame(panel); row.pack(fill="x")
        button(row,"Abrir audio",self.open_audio)
        button(row,"Grabar micrófono",self.record)
        ttk.Entry(row,textvariable=self.duration,width=5).pack(side="left")
        ttk.Label(row,text="segundos").pack(side="left",padx=4)
        row=ttk.Frame(panel); row.pack(fill="x")
        button(row,"Oír original",lambda:self.play(self.source))
        button(row,"Detener audio",self.stop_audio)
        ttk.Label(panel,text="Tono (semitonos): -12 grave / +12 agudo").pack(anchor="w",pady=(12,0))
        ttk.Scale(panel,from_=-12,to=12,variable=self.pitch).pack(fill="x")
        self.pitch_label=ttk.Label(panel,text="-1.5")
        self.pitch_label.pack(anchor="w")
        self.pitch.trace_add("write",lambda *_:self.pitch_label.configure(text=f"{self.pitch.get():+.1f}"))
        row=ttk.Frame(panel); row.pack(fill="x")
        for name,value in (("Grave suave",-1.5),("Natural",0),("Grave moderada",-2.5),("Brillo",1)):
            button(row,name,lambda value=value:self.pitch.set(value))
        ttk.Checkbutton(panel,text="Conservar timbre si FFmpeg lo admite",variable=self.preserve).pack(anchor="w")
        row=ttk.Frame(panel); row.pack(fill="x")
        button(row,"Transformar localmente",self.local)
        button(row,"Oír resultado",lambda:self.play(self.result))
        button(row,"Guardar WAV",self.save)
        self.meeting=MeetingPanel(panel, self.pitch, self.prepare_live)
        self.meeting.pack(fill="x", pady=(8,0))
        cloud=ttk.LabelFrame(panel,text="ElevenLabs opcional (internet y posibles cargos)",padding=8)
        cloud.pack(fill="x",pady=12)
        ttk.Label(cloud,text="API key").grid(row=0,column=0,sticky="w")
        ttk.Entry(cloud,textvariable=self.key,show="*").grid(row=0,column=1,sticky="ew")
        ttk.Label(cloud,text="Voice ID autorizado").grid(row=1,column=0,sticky="w")
        ttk.Entry(cloud,textvariable=self.voice_id).grid(row=1,column=1,sticky="ew")
        cloud.columnconfigure(1,weight=1)
        row=ttk.Frame(cloud); row.grid(row=2,column=0,columnspan=2,sticky="w")
        button(row,"Transformar con ElevenLabs",self.cloud)
        ttk.Label(panel,textvariable=self.status,wraplength=570).pack(anchor="w",pady=8)
        root.after(100,self.poll)
        root.protocol("WM_DELETE_WINDOW",self.close)
    def prepare_live(self):
        if self.busy:
            messagebox.showinfo("Voice Studio","Termina la tarea de audio antes de iniciar LIVE.")
            return False
        self.stop_audio()
        return True
    def task(self, label, fn, done):
        if self.busy: return
        if self.meeting.active:
            messagebox.showinfo("Voice Studio","Detén LIVE antes de grabar, convertir o reproducir audio.")
            return
        self.busy=True
        self.status.set(label)
        for b in self.buttons:b.configure(state="disabled")
        def worker():
            try:self.events.put((done,fn(),None))
            except Exception as exc:self.events.put((done,None,str(exc)))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:
            while True:
                done,value,error=self.events.get_nowait()
                self.busy=False
                for b in self.buttons:b.configure(state="normal")
                if error:
                    self.status.set("Error: "+error)
                    messagebox.showerror("Voice Studio",error)
                else:
                    done(value)
        except queue.Empty:pass
        self.root.after(100,self.poll)
    def set_source(self, path):
        self.source=Path(path)
        self.result=None
        self.status.set("Audio: "+self.source.name)
    def open_audio(self):
        name=filedialog.askopenfilename(filetypes=[("Audio","*.wav *.mp3 *.m4a *.flac *.ogg *.opus *.amr"),("Todos","*.*")])
        if name:self.set_source(name)
    def record(self):
        try:
            seconds=float(self.duration.get())
            if not 1<=seconds<=120:raise ValueError()
        except ValueError:
            messagebox.showerror("Duración","Usa entre 1 y 120 segundos.")
            return
        path=self.base/"record.wav"
        def work():
            import sounddevice as sd
            device=sd.query_devices(kind="input")
            if not physical_mics([device["name"]]):
                raise RuntimeError("Selecciona tu micrófono físico como entrada predeterminada de Windows.")
            rate=int(device["default_samplerate"])
            data=sd.rec(int(rate*seconds),samplerate=rate,channels=1,dtype="int16",blocking=True)
            with wave.open(str(path),"wb") as w:
                w.setparams((1,2,rate,0,"NONE","not compressed"))
                w.writeframes(data.tobytes())
            return path
        self.task("Grabando... habla ahora.",work,self.set_source)
    def need_source(self):
        if self.source:return True
        messagebox.showinfo("Audio","Primero carga o graba audio.")
        return False
    def set_result(self,path):
        self.result=path
        self.status.set("Resultado listo. Escucha y guarda el WAV.")
    def local(self):
        if not self.need_source():return
        src=self.source; dst=self.base/"local.wav"
        pitch=self.pitch.get(); preserve=self.preserve.get()
        def work():
            convert(src,dst,pitch,preserve)
            return dst
        self.task("Transformando localmente...",work,self.set_result)
    def cloud(self):
        if not self.need_source():return
        if not messagebox.askyesno("Confirmación","Se enviará audio a ElevenLabs y puede consumir créditos. ¿Tienes autorización para la voz de destino y el audio?"):return
        src=self.source; dst=self.base/"cloud.wav"
        key=self.key.get().strip() or os.environ.get("ELEVENLABS_API_KEY","")
        vid=self.voice_id.get().strip()
        def work():
            cloud_convert(src,dst,key,vid)
            return dst
        self.task("Transformando en ElevenLabs...",work,self.set_result)
    def play(self,path):
        if not path:
            messagebox.showinfo("Audio","No hay audio para reproducir.")
            return
        def work():
            import sounddevice as sd
            import numpy as np
            dst=self.base/"preview.wav"
            device=sd.query_devices(kind="output")
            if "cable" in device["name"].casefold():
                raise RuntimeError("Selecciona auriculares como salida predeterminada de Windows para escuchar.")
            rate=int(device["default_samplerate"])
            run("-y","-i",path,"-vn","-ar",rate,"-ac","1","-c:a","pcm_s16le",dst)
            with wave.open(str(dst),"rb") as w:
                samples=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").copy()
            sd.play(samples,rate,blocking=False)
        self.task("Preparando reproducción...",work,lambda _:self.status.set("Reproduciendo."))
    def stop_audio(self):
        import sounddevice as sd
        sd.stop()
        self.status.set("Audio detenido.")
    def save(self):
        if not self.result:
            messagebox.showinfo("Audio","Transforma una grabación primero.")
            return
        name=filedialog.asksaveasfilename(defaultextension=".wav",filetypes=[("WAV","*.wav")])
        if name:
            shutil.copyfile(self.result,name)
            self.status.set("Guardado: "+name)
    def close(self):
        if self.busy:
            messagebox.showinfo("Voice Studio","Espera a que termine el proceso actual.")
            return
        if not self.meeting.shutdown():
            messagebox.showinfo("Voice Studio","LIVE se está cerrando. Vuelve a intentar cerrar la ventana.")
            return
        try:self.stop_audio()
        except Exception:pass
        self.tmp.cleanup()
        self.root.destroy()

if __name__=="__main__":
    root=tk.Tk()
    App(root)
    root.mainloop()
