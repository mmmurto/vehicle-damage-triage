"""Start the local server if necessary and open the default browser."""

import subprocess, sys, time, webbrowser, urllib.request, json
from pathlib import Path

root = Path(__file__).resolve().parent
url = "http://127.0.0.1:8765/"


def ready():
    try:
        with urllib.request.urlopen(url + "health", timeout=2) as r:
            return json.load(r)["model"] == "CLIP ViT-B/32"
    except (OSError, ValueError, KeyError):
        return False


if ready():
    webbrowser.open(url)
else:
    print("Starting Nightshift. Keep this window open while using the site.")
    proc = subprocess.Popen([sys.executable, "server.py"], cwd=root)
    try:
        while proc.poll() is None:
            time.sleep(0.6)
            if ready():
                webbrowser.open(url)
                break
        sys.exit(proc.wait())
    except KeyboardInterrupt:
        proc.terminate()
