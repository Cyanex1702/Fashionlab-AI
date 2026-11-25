"""Start the local API and web studio with an ephemeral shared API credential."""

import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path


def available(port):
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) != 0


def main():
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    if "--api" in sys.argv:
        from fashionlab.api.server import run_server

        run_server(port=8000)
        return
    if not available(8000) or not available(3000):
        raise SystemExit(
            "Ports 8000 and 3000 must be free. Close the existing app before starting."
        )
    environment = os.environ.copy()
    token = secrets.token_urlsafe(32)
    environment.update(
        FASHIONLAB_API_TOKEN=token,
        FASHIONLAB_REMOTE_API_TOKEN=token,
        FASHIONLAB_API_URL="http://127.0.0.1:8000",
        FASHIONLAB_WEB_ORIGINS="http://127.0.0.1:3000",
    )
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise SystemExit("Node.js and npm must be installed.")
    processes = []
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        processes.append(
            subprocess.Popen(
                [sys.executable, __file__, "--api"], env=environment, creationflags=flags
            )
        )
        for _ in range(120):
            if processes[0].poll() is not None:
                raise RuntimeError("API exited during startup; check its error above.")
            try:
                request = urllib.request.Request(
                    "http://127.0.0.1:8000/api/v1/health",
                    headers={"Authorization": f"Bearer {token}"},
                )
                with urllib.request.urlopen(request, timeout=1):
                    break
            except OSError:
                time.sleep(0.5)
        else:
            raise RuntimeError("API did not become ready within 60 seconds.")
        processes.append(
            subprocess.Popen(
                [npm, "run", "start"], cwd=root / "apps/web", env=environment, creationflags=flags
            )
        )
        for _ in range(60):
            try:
                with urllib.request.urlopen("http://127.0.0.1:3000", timeout=1):
                    break
            except OSError:
                if processes[-1].poll() is not None:
                    raise RuntimeError("Web studio exited during startup.") from None
                time.sleep(0.5)
        else:
            raise RuntimeError("Web studio did not become ready within 30 seconds.")
        if not os.environ.get("FASHIONLAB_NO_BROWSER"):
            webbrowser.open("http://127.0.0.1:3000")
        print("FashionLab is running. Keep this window open; press Ctrl+C to stop.")
        while all(process.poll() is None for process in processes):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True
                    )
                else:
                    process.terminate()
                process.wait(timeout=15)


if __name__ == "__main__":
    main()
