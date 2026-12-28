"""Warm local daemon so the Claude Code hook answers in ~50 ms instead of reloading the model.

Binds its unix socket FIRST (so the socket appears immediately and a liveness probe succeeds), then
loads the brain in a background thread and primes the caches. `ping`/`status` answer instantly while it
warms; brief/search/classify block only until the brain has finished loading. Idle-exits after a timeout.

    python -m ctf_brain.daemon start      # run in foreground (or background it yourself)
    python -m ctf_brain.daemon stop       # kill the running daemon by its pidfile
"""
from __future__ import annotations

import atexit
import json
import os
import signal
import socket
import sys
import threading
import time
from pathlib import Path

SOCK = Path(os.environ.get("CTF_BRAIN_SOCK", Path.home() / ".cache" / "ctf-brain" / "daemon.sock"))
PIDF = SOCK.parent / "daemon.pid"
IDLE_EXIT = float(os.environ.get("CTF_BRAIN_IDLE", "1800"))   # seconds


def _cleanup():
    for p in (SOCK, PIDF):
        try:
            p.unlink()
        except OSError:
            pass


def _serve():
    from . import format as F
    from .core import get_brain

    SOCK.parent.mkdir(parents=True, exist_ok=True)
    if SOCK.exists():
        SOCK.unlink()
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(str(SOCK))                       # bind BEFORE loading: the socket is live within milliseconds
    srv.listen(8)
    srv.settimeout(IDLE_EXIT)
    PIDF.write_text(str(os.getpid()))
    atexit.register(_cleanup)
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))   # clean exit -> atexit removes socket + pidfile

    ready = threading.Event()

    def _warm():
        b = get_brain()
        try:
            b.classify("warm aes ecb"); b.search("warm", k=1)
        except Exception:
            pass
        ready.set()
    threading.Thread(target=_warm, daemon=True).start()

    def handle(conn):
        with conn:
            data = b""
            conn.settimeout(5)
            while not data.endswith(b"\n"):
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
            try:
                req = json.loads(data.decode("utf-8"))
                op = req.get("op", "brief")
                if op == "ping":
                    out = "pong"
                elif op == "status":
                    out = "ready" if ready.is_set() else "warming"
                else:
                    brain = get_brain()          # cached + thread-safe; blocks only if still loading
                    if op == "brief":
                        out = F.fmt_brief(req["text"], brain.brief(req["text"], k=req.get("k", 6)), req.get("k", 6))
                    elif op == "search":
                        out = F.fmt_search(brain.search(req["text"], k=req.get("k", 8), category=req.get("category")))
                    elif op == "classify":
                        out = F.fmt_classify(brain.classify(req["text"]))
                    else:
                        out = ""
            except Exception as e:  # noqa: BLE001
                out = f"<!-- ctf-brain daemon error: {e} -->"
            try:
                conn.sendall((out + "\n\x00").encode("utf-8"))
            except OSError:
                pass

    print(f"ctf-brain daemon listening on {SOCK} (pid {os.getpid()}, warming in background)", flush=True)
    last = time.time()
    try:
        while True:
            try:
                conn, _ = srv.accept()
            except TimeoutError:
                if time.time() - last > IDLE_EXIT:
                    print("idle timeout, exiting", flush=True)
                    break
                continue
            last = time.time()
            threading.Thread(target=handle, args=(conn,), daemon=True).start()
    finally:
        srv.close()
        _cleanup()


def query(req: dict, timeout: float = 3.0) -> str | None:
    """Client: send one request to a running daemon. Returns None if no daemon is up or the socket is stale."""
    if not SOCK.exists():
        return None
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(str(SOCK))
        s.sendall((json.dumps(req) + "\n").encode("utf-8"))
        buf = b""
        while not buf.endswith(b"\x00"):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
        return buf.decode("utf-8").rstrip("\x00\n")
    except (TimeoutError, ConnectionRefusedError, FileNotFoundError, OSError):
        return None
    finally:
        s.close()


def _read_pid():
    try:
        return int(PIDF.read_text().strip())
    except Exception:
        return None


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "start"
    if cmd == "stop":
        pid, killed = _read_pid(), False
        if pid:
            try:
                os.kill(pid, signal.SIGTERM); killed = True
            except ProcessLookupError:
                pass
            except OSError:
                pass
        _cleanup()
        print("stopped daemon (pid %s)" % pid if killed else "no running daemon (cleaned up any stale socket)")
        return
    _serve()


if __name__ == "__main__":
    main()
