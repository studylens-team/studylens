"""One command for the day of the demo, from the repo root:

    python scripts/start_demo.py            # real mode: checks .env, tests the key, starts the server
    python scripts/start_demo.py --demo     # demo mode (mocks), no key needed
    python scripts/start_demo.py --check    # only the checks, starts nothing

It:
1. reads .env (values already set in the shell win) and says what is set or missing, never
   printing the key;
2. in real mode, runs scripts/smoke_real.py once, so a wrong key or model name shows before the
   jury does (skip with --no-smoke);
3. with --seed, loads "yesterday's" mistake (scripts/seed_demo.py) for the habit part of the demo;
   with --recall, also the demo's past mistake in French, recalled at the start of a live session
   ("Reminder: ..."; DEMO ONLY);
4. starts the server on all interfaces and waits for /health;
5. prints the address to type in the app (or to put in app/local.properties before Build);
6. opens the live test page, the parents' settings and the dashboard in the browser
   (skip with --no-browser).
Ctrl+C stops the server.
"""

import argparse
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from smoke_real import load_env  # noqa: E402

DEFAULT_PORT = 8000
PAGES = ("/live/test", "/settings", "/dashboard/")


def lan_ip() -> str:
    """The laptop's address on the hotspot or Wi-Fi. A UDP "connect" sends no packet; it only
    picks the interface that would reach the internet. Falls back to 127.0.0.1."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
    except OSError:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def check_env(demo: bool, env_file: Path = ROOT / ".env") -> list:
    """Lines saying what is ready, and "!" lines for what is missing. Reads .env into os.environ."""
    lines = []
    if env_file.exists():
        load_env(env_file)
        lines.append("ok  .env found")
    else:
        lines.append("!   no .env: copy .env.example to .env and fill it in" if not demo
                     else "ok  no .env (fine in demo mode)")
    if demo:
        lines.append("ok  demo mode: mocks, no OpenAI key used")
        return lines
    key = (os.getenv("OPENAI_API_KEY") or "").strip()
    lines.append("ok  OPENAI_API_KEY is set" if key else "!   OPENAI_API_KEY is empty: put the organisers' key in .env")
    if os.getenv("USE_MOCKS", "1") != "0":
        lines.append("!   USE_MOCKS is not 0: real mode needs USE_MOCKS=0 in .env (this run sets it for the server)")
    for name, default in (("OPENAI_REALTIME_MODEL", "gpt-realtime-2.1-mini (default)"),
                          ("OPENAI_VISION_MODEL", "tool default"), ("OPENAI_CODEX_MODEL", "tool default")):
        lines.append(f"ok  {name} = {(os.getenv(name) or '').strip() or default}")
    lines.append("ok  SETTINGS_PIN set: parents type it on /settings" if (os.getenv("SETTINGS_PIN") or "").strip()
                 else "ok  no SETTINGS_PIN: anyone on the network can change /settings (fine for the demo)")
    return lines


def wait_for_health(port: int, timeout_s: float = 25.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except OSError:
            time.sleep(0.5)
    return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Start StudyLens for the demo.")
    ap.add_argument("--demo", action="store_true", help="demo mode (mocks), no key needed")
    ap.add_argument("--check", action="store_true", help="only print the checks")
    ap.add_argument("--no-smoke", action="store_true", help="skip the real-tools test")
    ap.add_argument("--no-browser", action="store_true", help="don't open the pages")
    ap.add_argument("--seed", action="store_true", help="load yesterday's mistake for the habit demo")
    ap.add_argument("--recall", action="store_true",
                    help="also load the demo's past mistake for the 'Rappel' at the start of a session (demo only)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = ap.parse_args(argv)

    print("StudyLens: checks")
    lines = check_env(args.demo)
    for line in lines:
        print("  " + line)
    blocking = [line for line in lines if line.startswith("!") and ("OPENAI_API_KEY" in line or "no .env" in line)]
    ip = lan_ip()
    server = f"http://{ip}:{args.port}"
    print(f"\nServer address for the app: {server}")
    print(f"  (or before Build, in app/local.properties: studylens.server_url={server})")
    if args.check:
        return 1 if blocking else 0
    if blocking:
        print("\nFix the lines marked ! above, or run with --demo.")
        return 1

    env = dict(os.environ, USE_MOCKS="1" if args.demo else "0")
    if not args.demo and not args.no_smoke:
        print("\nTesting the real tools once (scripts/smoke_real.py)...")
        code = subprocess.call([sys.executable, str(ROOT / "scripts" / "smoke_real.py")], cwd=ROOT, env=env)
        if code != 0:
            print("! Some tools failed above. Fix the model names in .env, or run with --demo as a backup.")
    if args.seed or args.recall:
        subprocess.call([sys.executable, str(ROOT / "scripts" / "seed_demo.py")] + (["--recall"] if args.recall else []),
                        cwd=ROOT, env=env)

    print(f"\nStarting the server on port {args.port} ({'demo' if args.demo else 'real'} mode)...")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0",
                             "--port", str(args.port)], cwd=ROOT, env=env)
    try:
        if not wait_for_health(args.port):
            print("! The server didn't answer /health. Look at the errors above.")
            proc.terminate()
            return 1
        print("\nReady.")
        print(f"  Glasses relay app: {server}")
        for page in PAGES:
            print(f"  On this laptop: http://localhost:{args.port}{page}")
        print("  (The camera works on the laptop only through localhost.)  Ctrl+C to stop.")
        if not args.no_browser:
            for page in PAGES:
                webbrowser.open(f"http://localhost:{args.port}{page}")
        return proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        proc.wait(timeout=10)
        return 0


if __name__ == "__main__":
    sys.exit(main())
