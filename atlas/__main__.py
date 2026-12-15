"""python -m atlas  -> start the local web server."""
import argparse
import webbrowser
import threading
import socket

import uvicorn

from .config import port as cfg_port


def free_port(p):
    for cand in [p] + list(range(p + 1, p + 20)):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", cand))
                return cand
            except OSError:
                continue
    return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=cfg_port())
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    p = free_port(a.port)
    url = f"http://localhost:{p}"
    print(f"DST Map Viewer running at {url}  (local only; close this window to stop)")
    if not a.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run("atlas.server:app", host="127.0.0.1", port=p, log_level="warning")
