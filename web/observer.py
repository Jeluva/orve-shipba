"""Modo observador: mira el sistema real de Orve (servidor del agente en la VM) sin ser parte del camino.

Abre `ssh runtime` con un vigilante de solo lectura que sigue ~/.pendant-runtime/runtime.log y los logs nuevos de
~/.pendant-runtime/claude/ y convierte cada linea en eventos para la pagina:
  - runtime.log "botón: llegó /ask desde IP ..."  -> pedido entrante (sesion nueva, con la IP)
  - claude/<ts>-boton-<modo>.log                   -> lo que recibe el agente y el stream-json (tools, subagentes, respuesta)
  - claude/<ts>-proactivo.log / -resumen.log       -> corridas automaticas con su texto final
  - el resto de runtime.log                        -> linea de sistema
Ademas lee de GitHub las lineas nuevas del transcript del dia (las que sube la app del celular). El repo sale de
ORVE_TRANSCRIPT_REPO o de web/transcript_repo.txt (no se sube); sin repo, la columna de transcripcion queda vacia.
No escribe nada en la VM ni en el repo.
"""
import datetime as dt
import os
from pathlib import Path
import json
import re
import subprocess
import threading
import time
import uuid
from collections import deque

SSH_HOST = "runtime"
def _repo():
    f = Path(__file__).with_name("transcript_repo.txt")
    return os.environ.get("ORVE_TRANSCRIPT_REPO") or (f.read_text(encoding="utf-8").strip() if f.exists() else "")


REPO = _repo()
TRANSCRIPTS = ["Pendant iPhone", "Pendant"]  # sufijos de Transcripts/<dia> <sufijo>.md
POLL_TRANSCRIPT = 5

# Vigilante remoto: solo lee. Va por stdin a `python3 -u -`.
REMOTE = r'''
import os, time, json
H = os.path.expanduser("~/.pendant-runtime"); C = H + "/claude"; R = H + "/runtime.log"
pos, rest = {}, {}
def files():
    try:
        names = sorted(f for f in os.listdir(C) if f[:1].isdigit() and f.endswith(".log"))[-10:]
    except OSError:
        names = []
    return [R] + [C + "/" + n for n in names]
for f in files():
    pos[f] = os.path.getsize(f) if os.path.exists(f) else 0
print(json.dumps({"src": "hello"}), flush=True)
last = time.time()
while True:
    for f in files():
        try:
            size = os.path.getsize(f)
        except OSError:
            continue
        p = pos.get(f, 0)
        if size < p:
            p = 0
        if size > p:
            with open(f, "rb") as fh:
                fh.seek(p); data = fh.read(size - p)
            pos[f] = size
            text = rest.get(f, b"") + data
            lines = text.split(b"\n"); rest[f] = lines.pop()
            for ln in lines:
                print(json.dumps({"src": "runtime" if f == R else "file", "name": os.path.basename(f),
                                  "line": ln.decode("utf-8", "replace")}, ensure_ascii=False), flush=True)
    if time.time() - last > 15:
        print(json.dumps({"src": "ping"}), flush=True); last = time.time()
    time.sleep(0.5)
'''

ASK_RE = re.compile(r"botón: llegó /ask desde (\S+) \(([^)]*)\): (.*)$")
HEALTH_RE = re.compile(r"botón: /health desde (\S+)")


class Observer:
    def __init__(self, emit, summarize_result, clean_handback, summ):
        self.emit, self.summarize, self.clean, self.summ = emit, summarize_result, clean_handback, summ
        self.pending = deque()  # sesiones abiertas por "llegó /ask" que esperan su log
        self.files = {}  # nombre -> estado
        self.status = "arrancando"

    # ------------------------------------------------------------ ssh
    def start(self):
        threading.Thread(target=self._ssh_loop, daemon=True).start()
        if REPO:
            threading.Thread(target=self._transcript_loop, daemon=True).start()

    def _set_status(self, st):
        if st != self.status:
            self.status = st
            self.emit("observer", status=st)

    def _ssh_loop(self):
        while True:
            try:
                p = subprocess.Popen(
                    ["ssh", "-o", "BatchMode=yes", "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=3",
                     "-o", "ConnectTimeout=10", SSH_HOST, "python3 -u -"],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, encoding="utf-8", errors="replace", bufsize=1)
                p.stdin.write(REMOTE)
                p.stdin.close()
                for raw in p.stdout:
                    try:
                        msg = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    if msg.get("src") in ("hello", "ping"):
                        self._set_status("conectado")
                        continue
                    try:
                        self._handle(msg)
                    except Exception as e:  # noqa: BLE001
                        print(f"observador: error procesando una linea: {e!r}", flush=True)
                p.wait()
                err = (p.stderr.read() or "").strip()[-200:]
                print(f"observador: ssh se corto ({p.returncode}) {err}", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"observador: no pude abrir ssh: {e!r}", flush=True)
            self._set_status("reconectando")
            time.sleep(3)

    # ------------------------------------------------------------ lineas
    def _handle(self, msg):
        if msg["src"] == "runtime":
            return self._runtime_line(msg["line"])
        name, line = msg["name"], msg["line"]
        if "-boton-" in name:
            return self._boton_line(name, line)
        kind = next((k for k in ("proactivo", "resumen", "pedidos") if f"-{k}" in name), None)
        if kind:
            return self._batch_line(name, kind, line)

    def _runtime_line(self, line):
        text = line[20:] if re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ", line) else line
        hour = line[11:19] if len(line) > 19 else ""
        m = ASK_RE.search(text)
        if m:
            ip, mode, q = m.groups()
            q = q.strip().strip("'\"")
            sid = "vm-" + uuid.uuid4().hex[:8]
            self.pending.append(sid)
            self.emit("session_start", session=sid, parent=None, title=q, origin="celular", ip=ip, mode_vm=mode,
                      via="POST /ask desde " + ip)
            self.emit("pipe", stage="ask", ip=ip)
            return
        m = HEALTH_RE.search(text)
        if m:
            return self.emit("syslog", hour=hour, text=f"El celular ({m.group(1)}) chequeó el servidor")
        if text.startswith("botón (") and " -> " in text:
            return  # el final ya llega por el log de la sesion
        self.emit("syslog", hour=hour, text=text)

    def _boton_line(self, name, line):
        st = self.files.get(name)
        if st is None:
            sid = self.pending.popleft() if self.pending else None
            if sid is None:
                sid = "vm-" + uuid.uuid4().hex[:8]
                self.emit("session_start", session=sid, parent=None, title="Pedido al agente", origin="celular")
            st = self.files[name] = {"sid": sid, "payload": [], "json": False, "tasks": {}, "children": {},
                                     "header": line}
            return
        if not st["json"] and not line.startswith("{"):
            st["payload"].append(line)
            return
        if not st["json"]:
            st["json"] = True
            prompt = "\n".join(st["payload"]).strip()
            m = re.search(r"Pedido de Jero: (.*)$", prompt, re.S)
            self.emit("session_prompt", session=st["sid"], prompt=prompt, question=m.group(1).strip() if m else "",
                      header=st["header"].lstrip("$ ").strip())
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            return
        self._stream(st, d)

    def _stream(self, st, msg):
        sid, tasks, children = st["sid"], st["tasks"], st["children"]
        mtype = msg.get("type")
        parent_tool = msg.get("parent_tool_use_id")
        owner = tasks.get(parent_tool, sid) if parent_tool else sid
        if mtype == "assistant":
            for b in (msg.get("message") or {}).get("content") or []:
                if b.get("type") == "tool_use":
                    name, inp = b.get("name"), b.get("input") or {}
                    self.emit("tool_start", session=owner, tool_id=b.get("id"), name=name, input=inp)
                    self.emit("pipe", stage="tool")
                    if name in ("Task", "Agent"):
                        child = "sub-" + (b.get("id") or uuid.uuid4().hex)[-8:]
                        tasks[b.get("id")] = child
                        children[child] = ""
                        self.emit("session_start", session=child, parent=owner, origin="subagente",
                                  title=inp.get("description") or self.summ(inp.get("prompt", ""), 60))
                elif b.get("type") == "text" and b.get("text", "").strip():
                    if owner in children:
                        children[owner] = b["text"]
                    self.emit("thinking", session=owner, text=self.summ(b["text"], 300))
        elif mtype == "user":
            content = (msg.get("message") or {}).get("content") or []
            for b in content if isinstance(content, list) else []:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    tid, err = b.get("tool_use_id"), bool(b.get("is_error"))
                    c = b.get("content")
                    txt = " ".join((x.get("text") or "") if isinstance(x, dict) else str(x) for x in c) \
                        if isinstance(c, list) else str(c or "")
                    if tid in tasks:
                        child = tasks[tid]
                        if "async agent launched" in txt.lower():
                            self.emit("tool_end", session=owner, tool_id=tid, ok=True,
                                      summary="Subagente lanzado, trabaja en paralelo")
                            continue
                        last = children.pop(child, "") or self.clean(txt)
                        self.emit("tool_end", session=owner, tool_id=tid, ok=not err, summary=self.summ(last, 220))
                        self.emit("session_end", session=child, ok=not err, text=self.summ(last, 300))
                        continue
                    self.emit("tool_end", session=owner, tool_id=tid, ok=not err, summary=self.summarize(txt))
        elif mtype == "result":
            for child, last in children.items():
                self.emit("session_end", session=child, ok=True, text=self.summ(last, 300) if last else None)
            children.clear()
            secs = round((msg.get("duration_ms") or 0) / 1000, 1) or None
            self.emit("session_end", session=sid, ok=not msg.get("is_error"), text=msg.get("result") or "", secs=secs)

    def _batch_line(self, name, kind, line):
        st = self.files.get(name)
        if st is None:
            sid = "vm-" + uuid.uuid4().hex[:8]
            titles = {"proactivo": "Proactivo: revisa lo último que se escuchó",
                      "resumen": "Resumen de la hora", "pedidos": "Pedidos detectados en la charla"}
            st = self.files[name] = {"sid": sid, "out": [], "done": False}
            self.emit("session_start", session=sid, parent=None, title=titles[kind], origin=kind)
            return  # la primera linea es "$ claude -p (tipo)"
        if st["done"]:
            return
        if line.strip() == "--- stderr ---" or line.strip() == "timeout":
            st["done"] = True
            text = "\n".join(st["out"]).strip()
            ok = line.strip() != "timeout"
            self.emit("session_end", session=st["sid"], ok=ok, text=self.summ(text, 500) if text else
                      ("Sin novedades" if ok else "Se pasó de tiempo"))
            return
        st["out"].append(line)

    # ------------------------------------------------------------ transcript del celular
    def _transcript_loop(self):
        seen = {}
        first = True
        line_re = re.compile(r"^\*\*(\d\d:\d\d:\d\d)\*\* (.*)$")
        while True:
            day = dt.date.today().isoformat()
            for suf in TRANSCRIPTS:
                path = f"Transcripts/{day} {suf}.md"
                try:
                    r = subprocess.run(["gh", "api", f"repos/{REPO}/contents/{path}", "-H",
                                        "Accept: application/vnd.github.raw"], capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=20)
                except Exception:  # noqa: BLE001
                    continue
                if r.returncode != 0:
                    continue
                lines = [m.groups() for m in (line_re.match(x.strip()) for x in r.stdout.splitlines()) if m]
                n = seen.get(path)
                if n is None:
                    new = lines[-4:] if first else lines
                else:
                    new = lines[n:]
                seen[path] = len(lines)
                for hour, text in new:
                    self.emit("transcript", id=0, text=text, source="celular",
                              hour=hour, wake=False)
                if new:
                    self.emit("pipe", stage="transcript")
            first = False
            time.sleep(POLL_TRANSCRIPT)
