"""Local audio conversion. No network requests."""
import math
import subprocess
import tempfile
import wave
from pathlib import Path
import imageio_ffmpeg

def ffmpeg():
    return imageio_ffmpeg.get_ffmpeg_exe()

def run(*args):
    p = subprocess.run([ffmpeg(), "-hide_banner", "-nostdin", "-loglevel", "error", *map(str,args)], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or "FFmpeg failed")

def convert(source, target, semitones=0, preserve=True, force_fallback=False):
    if not math.isfinite(semitones) or not -12 <= semitones <= 12:
        raise ValueError("Pitch must be between -12 and +12")
    source, target = Path(source), Path(target)
    if source.resolve() == target.resolve():
        raise ValueError("Choose a different output file")
    factor = 2 ** (semitones / 12)
    filters = subprocess.check_output([ffmpeg(), "-hide_banner", "-filters"], text=True, stderr=subprocess.STDOUT)
    if abs(semitones) < 0.0001:
        effect = "anull"
    elif "rubberband" in filters and not force_fallback:
        formant = "preserved" if preserve else "shifted"
        effect = f"rubberband=pitch={factor:.9f}:formant={formant}"
    else:
        rate = round(48000 * factor)
        effect = f"aresample=48000,asetrate={rate},aresample=48000,atempo={48000/rate:.9f}"
    run("-y","-i",source,"-vn","-af",effect,"-ar","48000","-ac","1","-c:a","pcm_s16le",target)
    return effect

def self_test():
    with tempfile.TemporaryDirectory() as temp:
        src = Path(temp)/"source.wav"
        dst = Path(temp)/"output.wav"
        run("-y","-f","lavfi","-i","sine=frequency=440:duration=2","-ar","48000","-ac","1",src)
        for pitch in (-12,-5,0,5,12):
            for fallback in (False,True):
                effect=convert(src,dst,pitch,force_fallback=fallback)
                with wave.open(str(dst),"rb") as w:
                    seconds=w.getnframes()/w.getframerate()
                    assert 1.7 < seconds < 2.3, (pitch, seconds)
                    assert w.getsampwidth()==2 and w.getnchannels()==1
                print(f"PASS pitch={pitch:+}, duration={seconds:.3f}s, {effect}")
    print("Local audio smoke test passed.")

if __name__ == "__main__":
    self_test()
