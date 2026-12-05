"""Download Wan 2.2 models into ComfyUI; no personal files or keys."""
import sys
from pathlib import Path
from huggingface_hub import hf_hub_download, HfApi

MODELS = [
    ("diffusion_models", "Kijai/WanVideo_comfy_fp8_scaled", "Wan22Animate/Wan2_2-Animate-14B_fp8_e4m3fn_scaled_KJ.safetensors"),
    ("clip_vision", "Comfy-Org/Wan-2.1", "split_files/clip_vision/clip_vision_h.safetensors"),
    ("loras", "Kijai/WanVideo_comfy", "Lightx2v/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors"),
    ("loras", "Kijai/WanVideo_comfy", "LoRAs/Wan22_relight/WanAnimate_relight_lora_fp16.safetensors"),
    ("vae", "Comfy-Org/Wan-2.2", "split_files/vae/wan_2.1_vae.safetensors"),
    ("text_encoders", "Comfy-Org/Wan-2.1", "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
]

def main():
    root = Path(sys.argv[1]).resolve() / "models"
    api = HfApi()
    for folder, repo, file in MODELS:
        info = api.model_info(repo, files_metadata=True)
        entry = next((x for x in info.siblings if x.rfilename == file), None)
        if entry is None or not entry.size:
            raise RuntimeError(f"Missing model or size: {repo}/{file}")
        dest = root / folder / Path(file).name
        if dest.exists() and dest.stat().st_size == entry.size:
            print(f"Already present: {dest.name}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        downloaded = Path(hf_hub_download(repo, file, revision=info.sha, local_dir=root / ".download"))
        if downloaded.stat().st_size != entry.size:
            raise RuntimeError(f"Size mismatch: {file}")
        downloaded.replace(dest)
        print(f"Installed: {dest.name}")

if __name__ == "__main__":
    main()
