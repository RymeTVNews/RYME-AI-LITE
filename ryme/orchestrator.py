"""Boucle d'agent : le modèle réfléchit, appelle des outils, puis répond."""
import re
import httpx
from . import config, tools

_THINK = re.compile(r"<think>.*?</think>", re.S)


def _chat(messages: list) -> dict:
    payload = {"model": config.MODEL, "messages": messages, "tools": tools.active_schemas(),
               "stream": False, "options": {"num_ctx": config.NUM_CTX}}
    if config.MODEL.startswith("qwen3"):
        payload["think"] = config.THINK
    r = httpx.post(f"{config.OLLAMA_URL}/api/chat", json=payload, timeout=900)
    r.raise_for_status()
    return r.json()["message"]


def new_session() -> list:
    return [{"role": "system", "content": config.SYSTEM_PROMPT}]


def run(history: list, user_message: str, allow_local_code: bool = False) -> dict:
    """Renvoie {"reply": texte, "images": [urls]}."""
    images: list[str] = []
    history.append({"role": "user", "content": user_message})
    try:
        for _ in range(config.MAX_STEPS):
            msg = _chat(history)
            history.append(msg)
            calls = msg.get("tool_calls") or []
            if not calls:
                return {"reply": _THINK.sub("", msg.get("content", "")).strip(), "images": images}
            for c in calls:
                fn = c["function"]
                result = tools.call_tool(fn["name"], fn.get("arguments") or {}, allow_local_code)
                for line in result.splitlines():
                    if line.startswith("IMAGE_URL:"):
                        images.append(line[len("IMAGE_URL:"):].strip())
                history.append({"role": "tool", "tool_name": fn["name"], "content": result})
    except httpx.ConnectError:
        return {"reply": "Ollama ne répond pas. Relancez RYME AI avec LANCER_RYME_AI.bat.", "images": images}
    except httpx.HTTPStatusError as e:
        return {"reply": f"Ollama a renvoyé une erreur : {e.response.text[:300]}", "images": images}
    return {"reply": "Limite d'étapes atteinte sans réponse finale.", "images": images}
