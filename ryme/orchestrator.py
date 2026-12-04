"""Boucle d'agent : le modèle réfléchit, appelle des outils (avec autorisation), puis répond."""
import json
import re
import httpx
from . import config, tools

_THINK = re.compile(r"<think>.*?</think>", re.S)


def _chat(messages: list, with_tools: bool = True) -> dict:
    payload = {"model": config.MODEL, "messages": messages, "stream": False,
               "options": {"num_ctx": config.NUM_CTX}}
    if with_tools:
        payload["tools"] = tools.active_schemas()
    if config.MODEL.startswith("qwen3"):
        payload["think"] = config.THINK
    r = httpx.post(f"{config.OLLAMA_URL}/api/chat", json=payload, timeout=900)
    r.raise_for_status()
    return r.json()["message"]


def _size(h) -> int:
    return sum(len(m.get("content") or "") + len(json.dumps(m.get("tool_calls") or "")) for m in h)


def trim(s):
    """Garde la conversation dans la mémoire du modèle : retire les plus anciens échanges, puis raccourcit les résultats d'outils."""
    h, budget = s.history, config.NUM_CTX * 3
    while _size(h) > budget:
        j = next((i for i in range(2, len(h)) if h[i]["role"] == "user"), None)
        if j is None:
            break
        del h[1:j]
    if _size(h) > budget:
        for m in h[1:]:
            if m["role"] == "tool" and len(m["content"]) > 800:
                m["content"] = m["content"][:800] + "\n[... tronqué]"


def compact(s) -> str:
    """Résume la conversation pour libérer de la mémoire (comme /compact de Claude Code)."""
    msgs = s.history + [{"role": "user", "content":
                         "Résume cette conversation en 8 lignes maximum : demande, décisions, fichiers touchés, ce qui reste à faire."}]
    summary = _THINK.sub("", _chat(msgs, with_tools=False).get("content", "")).strip()
    s.history = [s.history[0],
                 {"role": "user", "content": "Résumé de la conversation précédente :\n" + summary},
                 {"role": "assistant", "content": "Compris, je continue à partir de ce résumé."}]
    return summary


def _exec_calls(s, calls, approved: bool, images: list):
    for c in calls:
        fn = c["function"]
        name, args = fn["name"], fn.get("arguments") or {}
        if tools.needs_approval(name, s) and not approved:
            result = "Refusé par l'utilisateur : ne pas réessayer sans nouvelle demande."
        else:
            result = tools.call_tool(s, name, args)
        for line in result.splitlines():
            if line.startswith("IMAGE_URL:"):
                images.append(line[len("IMAGE_URL:"):].strip())
        s.history.append({"role": "tool", "tool_name": name, "content": result})


def _loop(s, images: list) -> dict:
    try:
        for _ in range(config.MAX_STEPS):
            trim(s)
            msg = _chat(s.history)
            s.history.append(msg)
            calls = msg.get("tool_calls") or []
            reply = _THINK.sub("", msg.get("content", "") or "").strip()
            if not calls:
                return {"reply": reply, "images": images}
            if any(tools.needs_approval(c["function"]["name"], s) for c in calls):
                s.pending = calls
                items = [dict(tools.describe_call(c["function"]["name"], c["function"].get("arguments")),
                              ask=tools.needs_approval(c["function"]["name"], s)) for c in calls]
                return {"reply": reply, "images": images, "pending": items}
            _exec_calls(s, calls, True, images)
    except httpx.ConnectError:
        return {"reply": "Ollama ne répond pas. Relancez RYME AI avec LANCER_RYME_AI.bat.", "images": images}
    except httpx.HTTPStatusError as e:
        return {"reply": f"Ollama a renvoyé une erreur : {e.response.text[:300]}", "images": images}
    return {"reply": "Limite d'étapes atteinte sans réponse finale. Reformulez ou découpez la demande.", "images": images}


def run(s, user_message: str) -> dict:
    if s.pending:  # l'utilisateur écrit au lieu de répondre à la demande d'autorisation : on annule
        for c in s.pending:
            s.history.append({"role": "tool", "tool_name": c["function"]["name"],
                              "content": "Annulé : l'utilisateur a envoyé un autre message."})
        s.pending = None
    s.history.append({"role": "user", "content": user_message})
    return _loop(s, [])


def resume(s, approve: bool) -> dict:
    if not s.pending:
        return {"reply": "Aucune action en attente.", "images": []}
    calls, s.pending, images = s.pending, None, []
    _exec_calls(s, calls, approve, images)
    return _loop(s, images)
