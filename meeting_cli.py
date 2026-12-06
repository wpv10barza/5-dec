import argparse, queue, threading, json, math, sys
from pathlib import Path
from meeting_live import (PLATFORMS, GUIDES, physical_mics, physical_outputs, choose_cable, headphone_default, stream_worker, launch_platform)

def select(label, values, default=None):
    if not values: raise RuntimeError("No hay dispositivos: "+label)
    print(label)
    for i,v in enumerate(values,1): print(f"{i}. {v}")
    while True:
        s=input("Número (Enter = recomendado): ").strip()
        if not s and default in values: return default
        if s.isdigit() and 1<=int(s)<=len(values): return values[int(s)-1]

def validate_config(config, ins, outs):
    mic=config.get("mic")
    if mic not in physical_mics(ins):
        raise RuntimeError("El micrófono guardado no está disponible. Reconfigura el inicio automático.")
    cable=choose_cable(ins,outs)
    monitor=config.get("monitor")
    if monitor is not None and monitor not in physical_outputs(outs):
        raise RuntimeError("Los auriculares guardados no están disponibles. Reconfigura el inicio automático.")
    pitch=float(config.get("pitch",0))
    if not math.isfinite(pitch) or not -12<=pitch<=12:
        raise ValueError("Perfil inválido.")
    return mic,cable,monitor,pitch

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=["listen","zoom","teams","meet","two","route","diagnose","configure","auto"],required=True)
    p.add_argument("--config",type=Path)
    args=p.parse_args()
    from pedalboard.io import AudioStream
    ins=list(AudioStream.input_device_names); outs=list(AudioStream.output_device_names)
    if args.mode=="diagnose":
        print("ENTRADAS:",repr(ins))
        print("SALIDAS:",repr(outs))
        print("VB-CABLE:",choose_cable(ins,outs))
        return
    if args.mode=="auto":
        if not args.config: raise ValueError("Falta configuración.")
        mic,cable,monitor,pitch=validate_config(json.loads(args.config.read_text(encoding="utf-8")),ins,outs)
        print("Inicio automático autorizado. Micrófono:",mic,"| Ctrl+C para detener.",flush=True)
        run_live(mic,cable,monitor,pitch,False,[])
        return
    preview=args.mode=="listen"
    cable=None if preview else choose_cable(ins,outs)
    mics=physical_mics(ins)
    actual=next((n for n in mics if "realtek" in n.casefold()),None)
    mic=select("Micrófono físico",mics,actual or AudioStream.default_input_device_name)
    monitor=None
    if preview or input("¿Escuchar también tu voz? [S/n]: ").strip().lower()!="n":
        monitor=select("Auriculares físicos (no altavoces)",physical_outputs(outs),headphone_default(outs))
    presets={"1":0,"2":-1.5,"3":-2.5,"4":1}
    print("1. Natural (0) | 2. Grave suave (-1.5) | 3. Grave moderado (-2.5) | 4. Brillo (+1)")
    pitch=presets[input("Perfil [2]: ").strip() or "2"]
    apps=[]
    if args.mode=="two":
        first=select("Primera plataforma",list(PLATFORMS))
        apps=[first,select("Segunda plataforma",[v for v in PLATFORMS if v!=first])]
    elif args.mode in ("zoom","teams","meet"):
        apps=[{"zoom":"Zoom","teams":"Teams","meet":"Meet"}[args.mode]]
    if args.mode=="configure":
        if not args.config: raise ValueError("Falta configuración.")
        cfg={"mic":mic,"monitor":monitor,"pitch":pitch}
        validate_config(cfg,ins,outs)
        if input("¿Autorizar micrófono activo al iniciar sesión, con consola visible? Escribe SI: ").strip().upper()!="SI":
            raise RuntimeError("Inicio automático cancelado.")
        args.config.parent.mkdir(parents=True,exist_ok=True)
        args.config.write_text(json.dumps(cfg,ensure_ascii=False),encoding="utf-8")
        print("Configuración guardada. No se abre ninguna reunión automáticamente.")
        return
    input("Usa auriculares a volumen bajo. Enter para activar LIVE, Ctrl+C para cancelar: ")
    run_live(mic,cable,monitor,pitch,preview,apps)

def run_live(mic,cable,monitor,pitch,preview,apps):
    # Prevent simultaneous console routes on Windows.
    if sys.platform=="win32":
        import msvcrt
        lock= open(Path.home()/ "AppData"/"Local"/"VoiceStudio2026"/"live.lock","a+b")
        try:
            lock.seek(0); msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            lock.close(); raise RuntimeError("Ya hay una sesión LIVE de consola. Ciérrala primero.")
        try:
            _run_live(mic,cable,monitor,pitch,preview,apps)
        finally: lock.close()
    else:
        _run_live(mic,cable,monitor,pitch,preview,apps)

def _run_live(mic,cable,monitor,pitch,preview,apps):
    stop=threading.Event(); events=queue.Queue()
    t=threading.Thread(target=stream_worker,daemon=True,args=(mic,monitor if preview else cable,pitch,512,stop,events),kwargs={"monitor":monitor,"preview":preview})
    t.start()
    try:
        while t.is_alive() or not events.empty():
            try: kind,value=events.get(timeout=.2)
            except queue.Empty: continue
            if kind=="ready":
                print("LIVE ACTIVO:",value)
                for app in apps:
                    try:
                        print(app,launch_platform(app))
                        print(GUIDES[app],"CABLE Output; auriculares físicos.")
                    except Exception as exc: print("Abre manualmente:",exc)
                print("Ctrl+C para detener.")
            elif kind=="error": raise RuntimeError(value)
            elif kind=="monitor_error": print("Monitor no disponible:",value,"Alternativa: mmsys.cpl > Grabación > CABLE Output > Escuchar > auriculares.")
            elif kind=="stopped": break
    except KeyboardInterrupt: pass
    finally:
        stop.set(); t.join(timeout=5)
        print("LIVE detenido.")

if __name__=="__main__":
    try: main()
    except (RuntimeError,ValueError,OSError,KeyError) as exc:
        print("ERROR:",exc,file=sys.stderr)
        raise SystemExit(2)
