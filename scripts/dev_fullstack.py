#!/usr/bin/env python3
"""Launch OpenMizan local HTTP API (live SEC EDGAR lookup) + Vite web UI together."""

from __future__ import annotations

import os
import signal
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    port = os.environ.get("OPENMIZAN_API_PORT", "8765")
    venv_bin = ROOT / ".venv" / "bin" / "openmizan"
    api_cmd = [str(venv_bin), "serve-local", "--port", port]
    web_cmd = ["pnpm", "--dir", str(ROOT / "apps" / "web"), "run", "dev"]

    env = dict(os.environ)
    env.setdefault("OPENMIZAN_LIVE_SEC", "1")
    env.setdefault("VITE_API_PROXY_TARGET", f"http://127.0.0.1:{port}")

    print(f"Starting OpenMizan API on http://127.0.0.1:{port} and Vite web UI...")
    api_proc = subprocess.Popen(api_cmd, cwd=ROOT, env=env)
    web_proc = subprocess.Popen(web_cmd, cwd=ROOT, env=env)

    stopping = False

    def _shutdown(_sig: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True
        for proc in (web_proc, api_proc):
            if proc.poll() is None:
                proc.terminate()

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    try:
        while not stopping:
            if api_proc.poll() is not None or web_proc.poll() is not None:
                break
            time.sleep(0.3)
    finally:
        for proc in (web_proc, api_proc):
            if proc.poll() is None:
                proc.terminate()
        for proc in (web_proc, api_proc):
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
