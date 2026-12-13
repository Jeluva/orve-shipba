"""Orve Live: transcripcion en vivo + agente con tools visibles.

Uso:
    python server.py                 # http://127.0.0.1:8765
    python server.py --host 0.0.0.0  # para que el ESP32 mande audio por WiFi
"""
import argparse
import io
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import uuid
import wave
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import requests

HERE = Path(__file__).resolve().parent
VAULT = Path.home() / "Documents" / "Vault"
GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_MODEL = "whisper-large-v3-turbo"

# Misma busqueda que ~/live-transcribe: variable de entorno y despues los archivos conocidos.
KEY_FILES = [
    Path.home() / "live-transcribe" / "groq.key",
    Path.home() / "Documents" / "pendant" / "bench" / ".env",
]


def load_key():
    if os.environ.get("GROQ_API_KEY"):
        return os.environ["GROQ_API_KEY"].strip()
    for f in KEY_FILES:
        try:
            for line in f.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line.startswith("GROQ_API_KEY="):
                    val = line.split("=", 1)[1].strip().strip("\"'")
                    if val:
                        return val
                elif f.suffix == ".key" and line and not line.startswith("#") and "=" not in line:
                    return line
        except OSError:
            continue
    return None


GROQ_KEY = load_key()

# ---------------------------------------------------------------- eventos SSE

_clients = []
_clients_lock = threading.Lock()
_history = []
HISTORY_MAX = 300


def emit(kind, **data):
    ev = {"type": kind, "ts": time.time(), **data}
    with _clients_lock:
        _history.append(ev)
        del _history[:-HISTORY_MAX]
        for q in list(_clients):
            q.put(ev)
    return ev


# ---------------------------------------------------------------- transcripcion

HALLUCINATIONS = [
    r"^gracias[.!]*$", r"^muchas gracias[.!]*$", r"^thank you[.!]*$", r"^thanks for watching[.!]*$",
    r"subt[ií]tulos", r"amara\.org", r"^\.+$", r"^¡?gracias por ver", r"^chau[.!]*$", r"^adi[oó]s[.!]*$",
    r"^you$", r"^bye[.!]*$", r"suscr[ií]bete", r"^\W*$", r"^m[mh]+[.!]*$",
]
HALL_RE = [re.compile(p, re.I) for p in HALLUCINATIONS]
WAKE_RE = re.compile(r"^\W*(?:hola\W+|ey\W+|oye\W+)?(orve|orbe|orb|orve's|horve|horbe|orwe|orvé)\b[\s,.:;!?¿¡-]*", re.I)


def is_hallucination(text):
    t = text.strip()
    return not t or any(r.search(t) for r in HALL_RE)


def transcribe(audio_bytes, filename, mime):
    if not GROQ_KEY:
        raise RuntimeError("No encontre la key de Groq (GROQ_API_KEY o ~/live-transcribe/groq.key)")
    r = requests.post(
        GROQ_URL,
        headers={"Authorization": f"Bearer {GROQ_KEY}"},
        files={"file": (filename, audio_bytes, mime)},
        data={"model": GROQ_MODEL, "language": "es", "response_format": "json", "temperature": "0"},
        timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError(f"Groq {r.status_code}: {r.text[:200]}")
    return (r.json().get("text") or "").strip()


_seq_lock = threading.Lock()
_seq = [0]


def handle_audio(audio_bytes, filename, mime, source):
    if len(audio_bytes) < 2000:
        return {"ok": True, "text": "", "skipped": "muy corto"}
    try:
        text = transcribe(audio_bytes, filename, mime)
    except Exception as e:  # noqa: BLE001
        emit("error", where="transcripcion", message=str(e))
        return {"ok": False, "error": str(e)}
    return handle_text(text, source)


def handle_text(text, source, hour=None):
    """Una frase ya transcripta (del micro de la laptop, del ESP32 o del celular) entra al flujo."""
    text = (text or "").strip()
    if is_hallucination(text):
        return {"ok": True, "text": "", "skipped": "silencio"}
    with _seq_lock:
        _seq[0] += 1
        n = _seq[0]
    wake = WAKE_RE.match(text)
    emit("transcript", id=n, text=text, source=source, hour=hour or datetime.now().strftime("%H:%M:%S"), wake=bool(wake))
    if wake:
        pedido = text[wake.end():].strip()
        if pedido:
            start_agent(pedido, origin="voz")
    return {"ok": True, "text": text}


def pcm_to_wav(raw, sr=16000, channels=1, width=2):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(sr)
        w.writeframes(raw[: len(raw) // (width * channels) * (width * channels)])
    return buf.getvalue()


# ---------------------------------------------------------------- agente

SYSTEM = (
    "Sos Orve, un segundo cerebro que escucha el dia de Jero y actua por el. Responde en espanol en 1 o 2 frases, "
    "sin markdown. Hoy es {hoy} y la hora es {hora} (Buenos Aires). "
    "Para agendar usa Bash con `python Sync/google_calendar.py create \"TITULO\" --start YYYY-MM-DDTHH:MM --end YYYY-MM-DDTHH:MM` "
    "(calendario de jejo.luca, horas de Buenos Aires, una hora de duracion si no dicen otra); para ver la agenda "
    "`python Sync/google_calendar.py list --json`. Para tareas usa `python Sync/google_tasks.py --json` (listar) o "
    "`python Sync/google_tasks.py --create \"TITULO\" --due YYYY-MM-DD` (crear). Para preguntas sobre la vida, el trabajo "
    "o las personas de Jero busca en este vault de Obsidian con Grep, Glob y Read (empeza por los _indice.md). "
    "No pidas confirmacion: actua y despues contesta que hiciste."
)
ALLOWED = [
    "Read", "Grep", "Glob", "Task", "Agent",
    "Bash(python Sync/google_calendar.py:*)",
    "Bash(python Sync/google_tasks.py:*)",
]
DISALLOWED = ["Write", "Edit", "NotebookEdit", "WebFetch", "WebSearch"]
CLAUDE = shutil.which("claude") or "claude"
AGENT_MODEL = os.environ.get("ORVE_MODEL", "sonnet")

_agent_lock = threading.Lock()


def build_system():
    now = datetime.now()
    return SYSTEM.format(hoy=now.strftime("%A %Y-%m-%d"), hora=now.strftime("%H:%M"))


def start_agent(pedido, origin="boton"):
    sid = uuid.uuid4().hex[:8]
    # prompt y context son exactamente lo que recibe el agente (se muestran en "Lo que recibe el agente")
    emit("session_start", session=sid, parent=None, title=pedido, origin=origin, prompt=pedido, context=build_system(),
         mode="local" if AGENT_STATE["auth_ok"] is False else "claude")
    threading.Thread(target=run_agent, args=(sid, pedido), daemon=True).start()
    return sid


def run_agent(sid, pedido):
    with _agent_lock:  # un agente por vez, para que la demo no se pise
        _run_agent(sid, pedido)


def _summ(s, n=140):
    s = re.sub(r"\s+", " ", str(s)).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def summarize_result(txt):
    """Si el resultado es JSON (agenda, tareas), lo resume en algo legible para la tarjeta."""
    try:
        data = json.loads(txt)
    except (json.JSONDecodeError, TypeError):
        return _summ(txt, 220)
    if isinstance(data, dict):
        data = data.get("items") or data.get("tasks") or data.get("events") or [data]
    if isinstance(data, list):
        names = []
        for it in data:
            if isinstance(it, dict):
                t = it.get("titulo") or it.get("title") or it.get("summary") or ""
                when = str(it.get("inicio") or it.get("start") or it.get("due") or "")[:16].replace("T", " ")
                names.append(f"{when} {t}".strip())
        if names:
            return _summ(f"{len(data)} resultados: " + "; ".join(names[:4]), 260)
        return f"{len(data)} resultados"
    return _summ(txt, 220)


def clean_handback(txt):
    """Saca las etiquetas y el preambulo que Claude Code agrega al resultado de un subagente."""
    t = re.sub(r"<([\w-]+)>.*?</\1>", "", txt, flags=re.S)
    t = re.sub(r"\[Subagent hand-back\].*?(?:carry[^.]*\.|$)", "", t, count=1, flags=re.S)
    return t.strip() or "Subagente terminado"


def _result_text(content):
    if isinstance(content, list):
        parts = []
        for c in content:
            if isinstance(c, dict):
                parts.append(c.get("text") or "")
            else:
                parts.append(str(c))
        return " ".join(parts)
    return str(content or "")


AUTH_FAIL_RE = re.compile(r"Failed to authenticate|claude auth login|Invalid API key|not logged in", re.I)
OBS = {"obj": None}
AGENT_STATE = {"auth_ok": None, "failed_at": 0}


def agent_env():
    """El server puede correr dentro de otra sesion de Claude: limpiamos sus variables para que el CLI
    use su propio login (o CLAUDE_CODE_OAUTH_TOKEN si esta definido)."""
    env = {k: v for k, v in os.environ.items()
           if not (k.startswith("CLAUDE") or k.startswith("ANTHROPIC")) or k == "CLAUDE_CODE_OAUTH_TOKEN"}
    env["PYTHONIOENCODING"] = "utf-8"
    return env


# ---------------------------------------------------------------- agente local de respaldo
# Si el CLI de Claude no esta logueado, entiende "agendame ..." y "anota una tarea ..." con reglas
# y llama a los mismos scripts, emitiendo las mismas tarjetas.

DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
NUM = {"una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
       "nueve": 9, "diez": 10, "once": 11, "doce": 12}


def _norm(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def parse_when(text):
    import datetime as dt
    t = _norm(text.lower())
    today = dt.date.today()
    day = None
    if "pasado manana" in t:
        day = today + dt.timedelta(days=2)
    elif "manana" in t:
        day = today + dt.timedelta(days=1)
    elif "hoy" in t:
        day = today
    else:
        for i, d in enumerate(DIAS):
            if re.search(rf"\b{d}\b", t):
                delta = (i - today.weekday()) % 7 or 7
                day = today + dt.timedelta(days=delta)
                break
    m = re.search(r"a las? (\d{1,2}|" + "|".join(NUM) + r")(?:[:.](\d{2})| y media| y cuarto)?(?:\s*(?:hs|horas|h))?"
                  r"(\s*de la (?:tarde|noche)|\s*pm)?", t)
    hour = minute = None
    if m:
        hour = int(m.group(1)) if m.group(1).isdigit() else NUM[m.group(1)]
        minute = int(m.group(2)) if m.group(2) else (30 if "y media" in m.group(0) else 15 if "y cuarto" in m.group(0) else 0)
        if m.group(3) and hour < 12:
            hour += 12
        elif not m.group(3) and 1 <= hour <= 7:
            hour += 12  # "a las 5" casi siempre es de la tarde
    return day, hour, minute


def clean_title(text):
    t = text
    t = re.sub(r"(?i)^\W*(por favor\W+)?(ag[eé]nd[aá](me|r|)|agend[aá](me|r|)|an[oó]t[aá](me|r|)|cr[eé][aá](me|r|)|p[oó]n[eé](me|r|)|rec[oó]rd[aá](me|)|s[uú]m[aá](me|r|))\b", "", t)
    t = re.sub(r"(?i)\b(pasado )?ma[nñ]ana\b|\bhoy\b|\bel (lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo)\b", "", t)
    t = re.sub(r"(?i)\ba las? \w+([:.]\d{2}| y media| y cuarto)?( ?(hs|horas|h))?( de la (tarde|noche)| ?pm)?", "", t)
    t = re.sub(r"(?i)\b(en (el|mi) calendario|en la agenda|una tarea( de| para| que)?|un evento( de| para)?|que tengo)\b", "", t)
    t = re.sub(r"(?i)^\W*(una|un|la|el)\s+", "", t.strip())
    t = re.sub(r"\s+", " ", t).strip(" ,.;:")
    return (t[:1].upper() + t[1:]) if t else "Evento de Orve"


def _run_cli(sid, args):
    tid = "local-" + uuid.uuid4().hex[:8]
    cmd = "python " + " ".join(a if re.fullmatch(r"[\w:./-]+", a) else '"' + a + '"' for a in args)
    emit("tool_start", session=sid, tool_id=tid, name="Bash", input={"command": cmd})
    try:
        r = subprocess.run(["python", *args], cwd=str(VAULT), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60, env=agent_env())
        out = (r.stdout or r.stderr).strip()
        emit("tool_end", session=sid, tool_id=tid, ok=r.returncode == 0, summary=summarize_result(out))
        return r.returncode == 0, out
    except Exception as e:  # noqa: BLE001
        emit("tool_end", session=sid, tool_id=tid, ok=False, summary=str(e))
        return False, str(e)


def local_agent(sid, pedido, t0=None):
    t0 = t0 or time.time()
    n = _norm(pedido.lower())
    day, hour, minute = parse_when(pedido)
    if re.search(r"tarea|recorda|anota", n) and not re.search(r"agend|reunion|evento|turno", n):
        title = clean_title(pedido)
        args = ["Sync/google_tasks.py", "--create", title]
        if day:
            args += ["--due", day.isoformat()]
        if hour is not None:
            args += ["--at", f"{hour:02d}:{minute:02d}"]
        ok, _ = _run_cli(sid, args)
        text = f"Listo, anoté la tarea \"{title}\"." if ok else "No pude crear la tarea."
    elif re.search(r"agend|reunion|evento|turno|cita", n) and day and hour is not None:
        import datetime as dt
        title = clean_title(pedido)
        start = dt.datetime.combine(day, dt.time(hour, minute))
        end = start + dt.timedelta(hours=1)
        ok, out = _run_cli(sid, ["Sync/google_calendar.py", "create", title, "--start", start.strftime("%Y-%m-%dT%H:%M"),
                                 "--end", end.strftime("%Y-%m-%dT%H:%M")])
        text = (f"Listo, agendé \"{title}\" el {DIAS[day.weekday()]} {day.day} a las {hour}:{minute:02d}."
                if ok else "No pude crear el evento.")
    elif re.search(r"agenda|que tengo", n):
        import datetime as dt
        args = ["Sync/google_calendar.py", "list", "--json", "--limit", "5"]
        if day:
            args += ["--from", day.isoformat(), "--to", (day + dt.timedelta(days=1)).isoformat()]
        ok, out = _run_cli(sid, args)
        text = ("Tus próximos eventos: " + summarize_result(out).split(": ", 1)[-1]) if ok else "No pude leer la agenda."
    else:
        text = "Sin el agente de Claude solo puedo agendar, anotar tareas y leer la agenda."
        ok = False
    emit("session_end", session=sid, ok=ok, text=text, secs=round(time.time() - t0, 1), mode="local")


def check_claude_login():
    """Una vez al arrancar: si el CLI no esta logueado, el agente usa directo el de respaldo."""
    try:
        r = subprocess.run([CLAUDE, "auth", "status"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=30, env=agent_env())
        logged = json.loads(r.stdout).get("loggedIn")
    except Exception:  # noqa: BLE001
        logged = None
    AGENT_STATE["auth_ok"] = logged
    if logged is False:
        AGENT_STATE["failed_at"] = float("inf")
    return logged


def _run_agent(sid, pedido):
    # si el login de Claude fallo hace menos de 2 minutos no lo reintentamos (cada intento cuesta unos segundos)
    if os.environ.get("ORVE_AGENT") == "local" or time.time() - AGENT_STATE["failed_at"] < 120:
        return local_agent(sid, pedido)
    system = build_system()
    cmd = [
        CLAUDE, "-p", pedido,
        "--output-format", "stream-json", "--verbose",
        "--model", AGENT_MODEL,
        "--append-system-prompt", system,
        "--allowedTools", *ALLOWED,
        "--disallowedTools", *DISALLOWED,
    ]
    # tool_use_id -> session id (para colgar subagentes y sus tools de la sesion correcta)
    task_sessions = {}
    open_children = {}  # sesion hija -> ultimo texto (los subagentes async siguen despues de su tool_result)
    t0 = time.time()
    try:
        proc = subprocess.Popen(
            cmd, cwd=str(VAULT), env=agent_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
        )
    except Exception as e:  # noqa: BLE001
        emit("session_end", session=sid, ok=False, text=f"No pude lanzar el agente: {e}")
        return
    final_text = None
    ok = True
    for line in proc.stdout:
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        mtype = msg.get("type")
        parent_tool = msg.get("parent_tool_use_id")
        owner = task_sessions.get(parent_tool, sid) if parent_tool else sid
        if mtype == "assistant":
            for block in (msg.get("message") or {}).get("content") or []:
                bt = block.get("type")
                if bt == "tool_use":
                    name = block.get("name")
                    inp = block.get("input") or {}
                    emit("tool_start", session=owner, tool_id=block.get("id"), name=name, input=inp)
                    if name in ("Task", "Agent"):
                        child = "sub-" + (block.get("id") or uuid.uuid4().hex)[-8:]
                        task_sessions[block.get("id")] = child
                        open_children[child] = ""
                        emit("session_start", session=child, parent=owner,
                             title=inp.get("description") or _summ(inp.get("prompt", ""), 60), origin="subagente")
                elif bt == "text" and block.get("text", "").strip() and not AUTH_FAIL_RE.search(block["text"]):
                    if owner in open_children:
                        open_children[owner] = block["text"]
                    emit("thinking", session=owner, text=_summ(block["text"], 300))
        elif mtype == "user":
            for block in (msg.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    tid = block.get("tool_use_id")
                    txt = _result_text(block.get("content"))
                    err = bool(block.get("is_error"))
                    if tid in task_sessions and "async agent launched" in txt.lower():
                        emit("tool_end", session=owner, tool_id=tid, ok=True, summary="Subagente lanzado, trabaja en paralelo")
                        continue
                    if tid in task_sessions:
                        child = task_sessions[tid]
                        last = open_children.pop(child, "") or clean_handback(txt)
                        emit("tool_end", session=owner, tool_id=tid, ok=not err, summary=_summ(last, 220))
                        emit("session_end", session=child, ok=not err, text=_summ(last, 300))
                        continue
                    emit("tool_end", session=owner, tool_id=tid, ok=not err, summary=summarize_result(txt))
        elif mtype == "result":
            final_text = msg.get("result")
            ok = not msg.get("is_error")
    proc.wait()
    for child, last in open_children.items():
        emit("session_end", session=child, ok=True, text=_summ(last, 300) if last else None)
    if final_text and AUTH_FAIL_RE.search(final_text):
        AGENT_STATE["auth_ok"] = False
        AGENT_STATE["failed_at"] = time.time()
        print("Claude Code sin sesion: paso al agente local de respaldo", flush=True)
        local_agent(sid, pedido, t0)
        return
    if final_text is not None and ok:
        AGENT_STATE["auth_ok"] = True
    if final_text is None:
        err = (proc.stderr.read() or "").strip()
        ok = False
        final_text = f"El agente termino sin respuesta. {_summ(err, 300)}"
    emit("session_end", session=sid, ok=ok, text=final_text, secs=round(time.time() - t0, 1))


# ---------------------------------------------------------------- HTTP


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        if "/events" not in (args[0] if args else ""):
            print(f"[{datetime.now():%H:%M:%S}] {fmt % args}", flush=True)

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False)
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self._send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/test.wav":
            return self._send(200, (HERE / "test_pendiente.wav").read_bytes(), "audio/wav")
        if path == "/health":
            return self._send(200, {"ok": True, "groq": bool(GROQ_KEY), "claude": CLAUDE, "model": AGENT_MODEL,
                                    "agent_auth": AGENT_STATE["auth_ok"],
                                    "observer": OBS["obj"].status if OBS["obj"] else "apagado"})
        if path == "/events":
            return self._sse()
        self._send(404, {"error": "no existe"})

    def _sse(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        q = queue.Queue()
        with _clients_lock:
            backlog = list(_history)
            _clients.append(q)
        if OBS["obj"]:
            backlog.append({"type": "observer", "status": OBS["obj"].status, "ts": time.time()})
        try:
            for ev in backlog:
                self.wfile.write(f"data: {json.dumps(ev, ensure_ascii=False)}\n\n".encode("utf-8"))
            self.wfile.flush()
            while True:
                try:
                    ev = q.get(timeout=15)
                    self.wfile.write(f"data: {json.dumps(ev, ensure_ascii=False)}\n\n".encode("utf-8"))
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            with _clients_lock:
                if q in _clients:
                    _clients.remove(q)
        self.close_connection = True

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Sample-Rate, X-Source")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/chunk":
            data = self._body()
            mime = (self.headers.get("Content-Type") or "audio/webm").split(";")[0]
            ext = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/wav": "wav", "audio/x-wav": "wav",
                   "audio/mp4": "m4a", "audio/mpeg": "mp3"}.get(mime, "webm")
            source = (self.headers.get("X-Source") or "laptop").lower()[:20]
            return self._send(200, handle_audio(data, f"chunk.{ext}", mime, source))
        if path == "/audio":
            data = self._body()
            if data[:4] != b"RIFF":
                sr = int(self.headers.get("X-Sample-Rate") or 16000)
                data = pcm_to_wav(data, sr=sr)
            return self._send(200, handle_audio(data, "esp32.wav", "audio/wav", "esp32"))
        if path == "/phrase":
            try:
                payload = json.loads(self._body() or b"{}")
            except json.JSONDecodeError:
                return self._send(400, {"ok": False, "error": "JSON invalido"})
            text = (payload.get("text") or "").strip()
            if not text:
                return self._send(400, {"ok": False, "error": "falta text"})
            source = str(payload.get("source") or "iphone").lower()[:20]
            hour = None
            if payload.get("ts"):
                try:
                    t = datetime.fromisoformat(str(payload["ts"]).replace("Z", "+00:00"))
                    hour = (t.astimezone() if t.tzinfo else t).strftime("%H:%M:%S")
                except ValueError:
                    pass
            return self._send(200, handle_text(text, source, hour))
        if path == "/ask":
            try:
                payload = json.loads(self._body() or b"{}")
            except json.JSONDecodeError:
                payload = {}
            text = (payload.get("text") or "").strip()
            if not text:
                return self._send(400, {"error": "falta text"})
            text = WAKE_RE.sub("", text).strip() or text
            emit("transcript", id=0, text=text, source="teclado", hour=datetime.now().strftime("%H:%M:%S"), wake=True)
            return self._send(200, {"ok": True, "session": start_agent(text, origin="boton")})
        if path == "/reset":
            with _clients_lock:
                _history.clear()
            emit("reset")
            return self._send(200, {"ok": True})
        self._send(404, {"error": "no existe"})


def main():
    ap = argparse.ArgumentParser(description="Orve Live")
    ap.add_argument("--host", default="127.0.0.1", help="0.0.0.0 para recibir audio del ESP32 por WiFi")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-open", action="store_true", help="no abrir el navegador")
    ap.add_argument("--no-observer", action="store_true", help="no mirar el servidor del agente en la VM")
    a = ap.parse_args()
    url = f"http://127.0.0.1:{a.port}"
    if not a.no_open:
        import webbrowser
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    print(f"Orve Live en http://{'127.0.0.1' if a.host == '0.0.0.0' else a.host}:{a.port}", flush=True)
    print(f"Groq: {'ok' if GROQ_KEY else 'SIN KEY'} | agente: {CLAUDE} ({AGENT_MODEL}) | vault: {VAULT}", flush=True)
    if not a.no_observer:
        import observer
        OBS["obj"] = observer.Observer(emit, summarize_result, clean_handback, _summ)
        OBS["obj"].start()
        print("Observador: mirando ssh runtime (~/.pendant-runtime) y el transcript del dia en GitHub", flush=True)
    logged = check_claude_login()
    print("Agente: " + ("Claude Code" if logged else "LOCAL DE RESPALDO (Claude Code sin sesion: correr `claude auth login` y reiniciar)"
                        if logged is False else "Claude Code (no pude verificar el login)"), flush=True)
    ThreadingHTTPServer.daemon_threads = True
    if os.name == "nt":  # en Windows reuse_address deja que dos servers escuchen el mismo puerto: mejor fallar
        ThreadingHTTPServer.allow_reuse_address = False
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
