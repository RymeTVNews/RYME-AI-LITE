"""Boucle d'agent : le modèle réfléchit (réponse affichée mot par mot), appelle des outils (avec autorisation), puis répond."""
import json
import re
import httpx
from . import config, tools

_THINK = re.compile(r"<think>.*?</think>", re.S)


class OllamaError(Exception):
    pass


class _ThinkFilter:
    """Cache les passages <think>...</think> pendant l'affichage en continu (balises éventuellement coupées)."""
    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self):
        self.buf, self.inside = "", False

    def feed(self, text: str) -> str:
        self.buf += text
        out = []
        while True:
            tag = self.CLOSE if self.inside else self.OPEN
            i = self.buf.find(tag)
            if i >= 0:
                if not self.inside:
                    out.append(self.buf[:i])
                self.buf = self.buf[i + len(tag):]
                self.inside = not self.inside
                continue
            keep = 0
            for k in range(min(len(tag) - 1, len(self.buf)), 0, -1):
                if tag.startswith(self.buf[-k:]):
                    keep = k
                    break
            cut = len(self.buf) - keep
            if not self.inside:
                out.append(self.buf[:cut])
            self.buf = self.buf[cut:]
            break
        return "".join(out)

    def flush(self) -> str:
        r = "" if self.inside else self.buf
        self.buf = ""
        return r


def _payload(messages: list, with_tools: bool, stream: bool, s=None) -> dict:
    fast = bool(s is not None and s.fast)
    model = config.FAST_MODEL if fast else config.MODEL
    p = {"model": model, "messages": messages, "stream": stream,
         "options": {"num_ctx": config.FAST_NUM_CTX if fast else config.NUM_CTX}}
    if with_tools:
        p["tools"] = tools.active_schemas()
    if model.startswith("qwen3"):
        p["think"] = False if fast else config.THINK
    return p


def _chat(messages: list, with_tools: bool = True, s=None) -> dict:
    r = httpx.post(f"{config.OLLAMA_URL}/api/chat", json=_payload(messages, with_tools, False, s), timeout=900)
    r.raise_for_status()
    return r.json()["message"]


def _chat_stream(messages: list, s=None):
    """Produit ("token", texte) au fil de l'eau, puis ("message", message_complet)."""
    filt, parts, calls = _ThinkFilter(), [], []
    with httpx.stream("POST", f"{config.OLLAMA_URL}/api/chat", json=_payload(messages, True, True, s), timeout=900) as r:
        if r.status_code >= 400:
            r.read()
            r.raise_for_status()
        for line in r.iter_lines():
            if not line:
                continue
            chunk = json.loads(line)
            if chunk.get("error"):
                raise OllamaError(chunk["error"])
            m = chunk.get("message") or {}
            c = m.get("content") or ""
            if c:
                parts.append(c)
                vis = filt.feed(c)
                if vis:
                    yield "token", vis
            calls.extend(m.get("tool_calls") or [])
    tail = filt.flush()
    if tail:
        yield "token", tail
    msg = {"role": "assistant", "content": "".join(parts)}
    if calls:
        msg["tool_calls"] = calls
    yield "message", msg


def _size(h) -> int:
    return sum(len(m.get("content") or "") + len(json.dumps(m.get("tool_calls") or "")) for m in h)


def trim(s):
    """Garde la conversation dans la mémoire du modèle : retire les plus anciens échanges, puis raccourcit les résultats d'outils."""
    ctx = config.FAST_NUM_CTX if s.fast else config.NUM_CTX
    h, budget = s.history, ctx * 3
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
    summary = _THINK.sub("", _chat(msgs, with_tools=False, s=s).get("content", "")).strip()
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


def _done(reply, images, streamed=False, pending=None) -> dict:
    d = {"type": "done", "reply": reply, "images": images, "streamed": streamed}
    if pending:
        d["pending"] = pending
    return d


def _loop_gen(s, images: list):
    try:
        max_steps = config.FAST_MAX_STEPS if s.fast else config.MAX_STEPS
        for _ in range(max_steps):
            trim(s)
            emitted, msg = False, None
            for kind, val in _chat_stream(s.history, s):
                if kind == "token":
                    emitted = True
                    yield {"type": "token", "text": val}
                else:
                    msg = val
            s.history.append(msg)
            calls = msg.get("tool_calls") or []
            reply = _THINK.sub("", msg.get("content", "") or "").strip()
            if not calls:
                yield _done(reply, images, emitted)
                return
            if any(tools.needs_approval(c["function"]["name"], s) for c in calls):
                s.pending = calls
                items = [dict(tools.describe_call(c["function"]["name"], c["function"].get("arguments")),
                              ask=tools.needs_approval(c["function"]["name"], s)) for c in calls]
                yield _done(reply, images, emitted, items)
                return
            for c in calls:
                d = tools.describe_call(c["function"]["name"], c["function"].get("arguments"))
                yield {"type": "tool", "name": d["tool"], "text": d["text"][:100]}
            _exec_calls(s, calls, True, images)
    except httpx.ConnectError:
        yield _done("Ollama ne répond pas. Relancez RYME AI avec LANCER_RYME_AI.bat.", images)
        return
    except httpx.HTTPStatusError as e:
        yield _done(f"Ollama a renvoyé une erreur : {e.response.text[:300]}", images)
        return
    except OllamaError as e:
        yield _done(f"Ollama a renvoyé une erreur : {e}", images)
        return
    yield _done("Limite d'étapes atteinte sans réponse finale. Reformulez ou découpez la demande.", images)


def _repair(s):
    """Après une interruption (bouton Arrêter) : referme proprement un appel d'outil resté sans réponse."""
    h = s.history
    if h and h[-1].get("role") == "assistant" and h[-1].get("tool_calls") and not s.pending:
        for c in h[-1]["tool_calls"]:
            h.append({"role": "tool", "tool_name": c["function"]["name"], "content": "Interrompu."})


def run_stream(s, user_message: str):
    if s.pending:  # l'utilisateur écrit au lieu de répondre à la demande d'autorisation : on annule
        for c in s.pending:
            s.history.append({"role": "tool", "tool_name": c["function"]["name"],
                              "content": "Annulé : l'utilisateur a envoyé un autre message."})
        s.pending = None
    _repair(s)
    s.history.append({"role": "user", "content": user_message})
    yield from _loop_gen(s, [])


def resume_stream(s, approve: bool):
    if not s.pending:
        yield _done("Aucune action en attente.", [])
        return
    calls, s.pending, images = s.pending, None, []
    _exec_calls(s, calls, approve, images)
    yield from _loop_gen(s, images)


def _last(gen) -> dict:
    last = {}
    for ev in gen:
        if ev.get("type") == "done":
            last = ev
    return {k: v for k, v in last.items() if k not in ("type", "streamed")}


def run(s, user_message: str) -> dict:
    return _last(run_stream(s, user_message))


def resume(s, approve: bool) -> dict:
    return _last(resume_stream(s, approve))
