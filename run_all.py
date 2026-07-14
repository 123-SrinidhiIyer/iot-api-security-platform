"""
One-command launcher for the IoT API Security Platform.

Starts the API server, security gateway, and dashboard together, tags
each process's output so you can tell them apart, and shuts everything
down cleanly on Ctrl+C.

Usage:
    python run_all.py
"""

import subprocess
import sys
import os
import threading
import time
import signal

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# (label, working directory, command)
SERVICES = [
    ("API-SERVER", os.path.join(BASE_DIR, "api_server"),
     [sys.executable, "-m", "uvicorn", "server:app", "--port", "8000"]),

    ("GATEWAY", os.path.join(BASE_DIR, "security_gateway"),
     [sys.executable, "-m", "uvicorn", "gateway_server:app", "--port", "9000"]),

    ("DASHBOARD", os.path.join(BASE_DIR, "monitoring_dashboard"),
     [sys.executable, "-m", "streamlit", "run", "dashboard_server.py",
      "--server.headless", "false"]),
]

COLORS = {
    "API-SERVER": "\033[94m",   # blue
    "GATEWAY": "\033[92m",      # green
    "DASHBOARD": "\033[95m",    # magenta
}
RESET = "\033[0m"

processes = []


def stream_output(label, proc):
    color = COLORS.get(label, "")
    for line in iter(proc.stdout.readline, b""):
        if not line:
            break
        try:
            text = line.decode(errors="replace").rstrip()
        except Exception:
            text = str(line)
        print(f"{color}[{label}]{RESET} {text}")


def ensure_streamlit_wont_prompt():
    """
    Streamlit shows a one-time interactive 'enter your email' prompt on
    first run. Since we launch it as a subprocess with no real stdin,
    that prompt would hang forever. Pre-writing an empty credentials
    file skips it permanently.
    """
    config_dir = os.path.join(os.path.expanduser("~"), ".streamlit")
    creds_path = os.path.join(config_dir, "credentials.toml")
    os.makedirs(config_dir, exist_ok=True)
    if not os.path.exists(creds_path):
        with open(creds_path, "w") as f:
            f.write('[general]\nemail = ""\n')


def start_service(label, cwd, cmd):
    print(f"Starting {label}  ({' '.join(cmd)})  in {cwd}")
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
    )
    processes.append((label, proc))
    t = threading.Thread(target=stream_output, args=(label, proc), daemon=True)
    t.start()
    return proc


def shutdown(*_):
    print("\nShutting down all services...")
    for label, proc in processes:
        if proc.poll() is None:
            print(f"  stopping {label} (pid {proc.pid})")
            proc.terminate()

    # give them a moment to exit gracefully, then force-kill stragglers
    time.sleep(2)
    for label, proc in processes:
        if proc.poll() is None:
            proc.kill()

    sys.exit(0)


def main():
    signal.signal(signal.SIGINT, shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown)

    print("=" * 60)
    print("IoT API Security Platform -- starting all services")
    print("=" * 60)

    ensure_streamlit_wont_prompt()

    # API server first (gateway forwards to it)
    start_service(*SERVICES[0])
    time.sleep(2)

    # gateway next (loads the model, needs api_server reachable)
    start_service(*SERVICES[1])
    time.sleep(2)

    # dashboard last
    start_service(*SERVICES[2])

    print("\nAll services starting up:")
    print("  API server : http://127.0.0.1:8000")
    print("  Gateway    : http://127.0.0.1:9000")
    print("  Dashboard  : http://127.0.0.1:8501  (opens in your browser)")
    print("\nPress Ctrl+C to stop everything.\n")

    # keep the main thread alive; exit if any service dies unexpectedly
    try:
        while True:
            time.sleep(1)
            for label, proc in processes:
                if proc.poll() is not None:
                    print(f"\n[{label}] exited unexpectedly (code {proc.returncode}). Shutting down.")
                    shutdown()
    except KeyboardInterrupt:
        shutdown()


if __name__ == "__main__":
    main()
