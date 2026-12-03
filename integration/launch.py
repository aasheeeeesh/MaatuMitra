"""Start the live API and review UI together on loopback; Ctrl-C stops both."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

from integration.apiserver import db_up

ROOT = Path(__file__).resolve().parents[1]


def main():
    ready, reason = db_up()
    if not ready:
        raise SystemExit(f"Start project PostgreSQL first: {reason}")
    processes = []
    env = {
        **os.environ,
        "MODE": "live",
        "API_URL": "http://127.0.0.1:8000",
        "PYTHONPATH": str(ROOT),
    }
    try:
        api = subprocess.Popen([sys.executable, "-m", "integration.live_app"], cwd=ROOT, env=env)
        processes.append(api)
        for _ in range(60):
            if api.poll() is not None:
                raise RuntimeError("API failed to start; see terminal output")
            try:
                if httpx.get(env["API_URL"] + "/auth/token", timeout=1).status_code == 405:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
        else:
            raise RuntimeError("API did not become ready")
        ui = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "app.py",
                "--server.address",
                "127.0.0.1",
                "--server.port",
                "8501",
                "--server.headless",
                "true",
            ],
            cwd=ROOT / "m6_ui",
            env=env,
        )
        processes.append(ui)
        print("Open http://127.0.0.1:8501 — Ctrl-C stops API and UI.", flush=True)
        while all(p.poll() is None for p in processes):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in reversed(processes):
            p.terminate()
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    main()
