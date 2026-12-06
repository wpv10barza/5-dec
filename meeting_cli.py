import argparse, queue, threading
from meeting_live import (PLATFORMS, GUIDES, physical_mics, physical_outputs, choose_cable, headphone_default, stream_worker, launch_platform)

def select(label, values, default=None):
    if not values: raise RuntimeError("No hay dispositivos: "+label)
    print(label)
    for i,v in enumerate(values,1): print(f"{i}. {v}")
    while True:
        s=input("Número (Enter = recomendado): ").strip()
        if not s and default in values: return default
        if s.isdigit() and 1<=int(s)<=len(values): return values[int(s)-1]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=["listen","zoom","teams","meet","two","route"],required=True)
    args=p.parse_args()
    from pedalboard.io import AudioStream
    ins=list(AudioStream.input_device_names); outs=list(AudioStream.output_device_names)
    mic=select("Micrófono físico",physical_mics(ins),AudioStream.default_input_device_name)
    preview=args.mode=="listen"
    cable=None if preview else choose_cable(ins,outs)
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
    input("Usa auriculares a volumen bajo. Enter para activar LIVE, Ctrl+C para cancelar: ")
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
    main()
