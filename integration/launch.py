"""Start the live API and review UI together on loopback; Ctrl-C stops both."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

from integration.apiserver import db_up

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--ui-port", type=int, default=8501)
    args = parser.parse_args()
    if not all(1 <= port <= 65535 for port in (args.api_port, args.ui_port)):
        parser.error("Ports must be between 1 and 65535")
    if args.api_port == args.ui_port:
        parser.error("API and UI must use different ports")
    ready, reason = db_up()
    if not ready:
        raise SystemExit(f"Start project PostgreSQL first: {reason}")
    processes = []
    env = {
        **os.environ,
        "MODE": "live",
        "API_URL": f"http://127.0.0.1:{args.api_port}",
        "API_PORT": str(args.api_port),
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
        ui = subprocess.Popen(  # noqa: S603 — fixed module and validated integer port
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "app.py",
                "--server.address",
                "127.0.0.1",
                "--server.port",
                str(args.ui_port),
                "--server.headless",
                "true",
            ],
            cwd=ROOT / "m6_ui",
            env=env,
        )
        processes.append(ui)
        print(f"Open http://127.0.0.1:{args.ui_port} — Ctrl-C stops API and UI.", flush=True)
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
