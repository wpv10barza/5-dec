"""Cloud calls require explicit consent, API keys and may incur charges."""
import argparse
import json
import os
import urllib.request
from pathlib import Path

def post(path, payload):
    key = os.environ.get("DREAMAPI_KEY")
    if not key:
        raise SystemExit("Set DREAMAPI_KEY in your environment.")
    req = urllib.request.Request("https://api.newportai.com" + path,
        data=json.dumps(payload).encode(), headers={"Authorization": "Bearer " + key,
        "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as response:
        result = json.load(response)
    if result.get("code") != 0:
        raise RuntimeError(result.get("message", "DreamAPI error"))
    return result

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    t = sub.add_parser("tts")
    t.add_argument("voice_id")
    t.add_argument("text")
    t.add_argument("output", type=Path)
    l = sub.add_parser("lipsync")
    l.add_argument("video_url")
    l.add_argument("audio_url")
    v = sub.add_parser("translate")
    v.add_argument("video_url")
    v.add_argument("source")
    v.add_argument("target")
    p = sub.add_parser("status")
    p.add_argument("task_id")
    for command in (t, l, v):
        command.add_argument("--consent", action="store_true", required=True,
            help="Confirm rights to media/voice and possible API charges")
    args = parser.parse_args()
    if args.command == "tts":
        from elevenlabs.client import ElevenLabs
        key = os.environ.get("ELEVENLABS_API_KEY")
        if not key:
            raise SystemExit("Set ELEVENLABS_API_KEY first.")
        audio = ElevenLabs(api_key=key).text_to_speech.convert(
            voice_id=args.voice_id, text=args.text, model_id="eleven_multilingual_v2",
            output_format="mp3_44100_128")
        with args.output.open("xb") as stream:
            for chunk in audio:
                stream.write(chunk)
        return
    if args.command == "lipsync":
        result = post("/api/async/lipsync/2.0", {
            "srcVideoUrl": args.video_url, "audioUrl": args.audio_url,
            "videoParams": {"video_width": 0, "video_height": 0, "video_enhance": 0}})
    elif args.command == "translate":
        result = post("/api/async/video_translate/2.0", {
            "videoUrl": args.video_url, "sourceLanguage": args.source,
            "targetLanguage": args.target, "enableLipSync": True})
    else:
        result = post("/api/getAsyncResult", {"taskId": args.task_id})
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
