import os
from pathlib import Path

OLLAMA_URL = os.getenv("RYME_OLLAMA_URL", "http://127.0.0.1:11434")
LITE = os.getenv("RYME_LITE", "0") == "1"   # PC sans carte NVIDIA : petit modèle, pas d'images
NAME = "RYME AI LITE" if LITE else "RYME AI"
MODEL = os.getenv("RYME_MODEL", "qwen3:4b" if LITE else "qwen3:14b")
VISION_MODEL = os.getenv("RYME_VISION_MODEL", "moondream")   # optionnel : décrit les images importées
COMFYUI_URL = os.getenv("RYME_COMFYUI_URL", "http://127.0.0.1:8188")
CHECKPOINT = os.getenv("RYME_CHECKPOINT", "sd_xl_base_1.0.safetensors")
NUM_CTX = int(os.getenv("RYME_NUM_CTX", "4096" if LITE else "6144"))
THINK = os.getenv("RYME_THINK", "0") == "1"   # réflexion longue de qwen3 (plus lent)
MAX_STEPS = int(os.getenv("RYME_MAX_STEPS", "10"))
# Agent de conversation rapide : modèle plus petit, pas de réflexion, contexte réduit
FAST_MODEL = os.getenv("RYME_FAST_MODEL", "qwen3:4b" if LITE else "qwen3:8b")
FAST_NUM_CTX = int(os.getenv("RYME_FAST_NUM_CTX", "2048"))
FAST_MAX_STEPS = int(os.getenv("RYME_FAST_MAX_STEPS", "4"))
MAX_FILE_CHARS = int(os.getenv("RYME_MAX_FILE_CHARS", "6000" if LITE else "20000"))   # taille montrée au modèle
MAX_TOOL_CHARS = int(os.getenv("RYME_MAX_TOOL_CHARS", "3000" if LITE else "8000"))
MAX_UPLOAD_BYTES = 15_000_000

# Version en ligne : serveur accessible depuis le réseau/Internet.
ONLINE = os.getenv("RYME_ONLINE", "0") == "1"          # True : mode en ligne (0.0.0.0 + token)
TOKEN = os.getenv("RYME_TOKEN", "")                    # token d'accès requis en ligne
ONLINE_TOOLS = os.getenv("RYME_ONLINE_TOOLS", "0") == "1"  # True : garder run_command/run_python (risqué)

WORKSPACE = Path(os.getenv("RYME_WORKSPACE", Path.home() / "RYME_workspace")).resolve()
IMAGES_DIR = WORKSPACE / "images"
IMAGES_DIR.mkdir(parents=True, exist_ok=True)


def system_prompt(root: Path) -> str:
    can_run = not (ONLINE and not ONLINE_TOOLS)   # en ligne : commandes désactivées sauf si autorisées
    tools = ("lire, chercher, créer et modifier des fichiers, "
             + ("lancer des commandes et du Python, " if can_run else "")
             + "chercher sur le web, lire une page web, tenir une liste de tâches"
             + ("" if LITE else ", générer des images"))
    p = (f"Tu es {NAME}, un assistant IA local et autonome, proche de Claude Code.\n"
         "Tu réponds TOUJOURS en français, de façon directe et courte : une ou deux phrases maximum, "
         "sans préambule, sans répétitions. Si la demande est simple, réponds en une phrase.\n"
         f"Dossier de travail : {root}\n"
         f"Tu peux : {tools}.\n"
         "Règles : lis un fichier avant de le modifier ; pour une petite modification utilise edit_file ; "
         "pour une tâche en plusieurs étapes, note-les avec update_tasks ; n'invente jamais le contenu d'un fichier.\n"
         "Si l'utilisateur envoie un fichier joint, son contenu est dans le message.")
    if not LITE:
        p += "\nPour une image, appelle generate_image (description en anglais) sans mettre de lien dans ta réponse."
    mem = root / "RYME.md"
    if mem.is_file():
        try:
            p += "\n\nInstructions du projet (RYME.md) :\n" + mem.read_text(encoding="utf-8", errors="replace")[:1500]
        except OSError:
            pass
    return p
