import os
from pathlib import Path

OLLAMA_URL = os.getenv("RYME_OLLAMA_URL", "http://127.0.0.1:11434")
LITE = os.getenv("RYME_LITE", "0") == "1"   # PC sans carte NVIDIA : petit modèle, pas d'images
NAME = "RYME AI LITE" if LITE else "RYME AI"
MODEL = os.getenv("RYME_MODEL", "qwen3:4b" if LITE else "qwen3:14b")
COMFYUI_URL = os.getenv("RYME_COMFYUI_URL", "http://127.0.0.1:8188")
CHECKPOINT = os.getenv("RYME_CHECKPOINT", "sd_xl_base_1.0.safetensors")
NUM_CTX = int(os.getenv("RYME_NUM_CTX", "4096" if LITE else "6144"))
THINK = os.getenv("RYME_THINK", "0") == "1"   # réflexion longue de qwen3 (plus lent)
MAX_FILE_CHARS = int(os.getenv("RYME_MAX_FILE_CHARS", "6000" if LITE else "20000"))  # taille max du fichier montré au modèle
MAX_STEPS = int(os.getenv("RYME_MAX_STEPS", "8"))

WORKSPACE = Path(os.getenv("RYME_WORKSPACE", Path.home() / "RYME_workspace")).resolve()
IMAGES_DIR = WORKSPACE / "images"
IMAGES_DIR.mkdir(parents=True, exist_ok=True)

_IMG = ("Pour générer une image, appelle generate_image avec une description détaillée EN ANGLAIS ; "
        "ne mets jamais de lien d'image dans ta réponse (l'interface l'affiche toute seule).")
_TOOLS = ("lire/écrire des fichiers (espace de travail), exécuter du Python, chercher sur le web"
          + ("" if LITE else ", générer une image à partir d'une description"))
SYSTEM_PROMPT = f"""Tu es {NAME}, un assistant IA local et autonome.
Tu réponds dans la langue de l'utilisateur, de façon claire et concise.
Outils disponibles : {_TOOLS}.
Utilise un outil seulement quand c'est utile. {"" if LITE else _IMG}
Si tu n'es pas sûr, dis-le au lieu d'inventer."""
