"""Génération d'images via ComfyUI (workflow SDXL texte -> image)."""
import random
import time
import httpx
from . import config


def _free_ollama():
    """Libère la VRAM du modèle de texte avant de dessiner."""
    try:
        httpx.post(f"{config.OLLAMA_URL}/api/generate",
                   json={"model": config.MODEL, "keep_alive": 0}, timeout=30)
    except Exception:
        pass


def _free_comfy():
    try:
        httpx.post(f"{config.COMFYUI_URL}/free",
                   json={"unload_models": True, "free_memory": True}, timeout=30)
    except Exception:
        pass


def _workflow(prompt: str, seed: int) -> dict:
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": config.CHECKPOINT}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["1", 1]}},
        "3": {"class_type": "CLIPTextEncode",
              "inputs": {"text": "blurry, low quality, deformed, watermark, text", "clip": ["1", 1]}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}},
        "5": {"class_type": "KSampler", "inputs": {
            "model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0],
            "latent_image": ["4", 0], "seed": seed, "steps": 25, "cfg": 7.0,
            "sampler_name": "dpmpp_2m", "scheduler": "karras", "denoise": 1.0}},
        "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
        "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": "RYME"}},
    }


def generate(prompt: str, timeout_s: int = 400) -> str:
    _free_ollama()
    try:
        r = httpx.post(f"{config.COMFYUI_URL}/prompt",
                       json={"prompt": _workflow(prompt, random.randint(0, 2**32 - 1))}, timeout=30)
    except Exception:
        return "ComfyUI ne répond pas. Vérifiez que sa fenêtre est ouverte (LANCER_RYME_AI.bat)."
    if r.status_code != 200:
        return f"ComfyUI a refusé la demande : {r.text[:300]}"
    pid = r.json()["prompt_id"]
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        time.sleep(2)
        h = httpx.get(f"{config.COMFYUI_URL}/history/{pid}", timeout=30).json()
        if pid in h:
            imgs = h[pid].get("outputs", {}).get("7", {}).get("images", [])
            if not imgs:
                return "ComfyUI n'a produit aucune image."
            i = imgs[0]
            data = httpx.get(f"{config.COMFYUI_URL}/view",
                             params={"filename": i["filename"], "subfolder": i.get("subfolder", ""),
                                     "type": i.get("type", "output")}, timeout=60).content
            name = f"ryme_{int(time.time())}.png"
            (config.IMAGES_DIR / name).write_bytes(data)
            _free_comfy()
            return f"IMAGE_URL:/files/images/{name}\nImage générée avec succès."
    return "Délai dépassé pendant la génération de l'image."
