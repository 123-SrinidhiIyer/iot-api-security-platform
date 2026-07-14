"""
One-command launcher for the IoT API Security Platform.
Starts the API server, the security gateway, and the dashboard together,
and shuts all three down cleanly on Ctrl+C.

Usage:
    python start_all.py
"""

import subprocess
import sys
import os
import threading
import time
import signal

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# python executable currently running this script (works inside venvs too)
PYTHON = sys.executable

SERVICES = [
    {
        "name": "API-SERVER",
        "cwd": os.path.join(BASE_DIR, "api_server"),
        "cmd": [PYTHON, "-m", "uvicorn", "server:app", "--port", "8000"],
    },
    {
        "name": "GATEWAY   ",
        "cwd": os.path.join(BASE_DIR, "security_gateway"),
        "cmd": [PYTHON, "-m", "uvicorn", "gateway_server:app", "--port", "9000"],
        "delay": 1.5,  # give the API server a head start
    },
    {
        "name": "DASHBOARD ",
        "cwd": os.path.join(BASE_DIR, "monitoring_dashboard"),
        "cmd": [PYTHON, "-m", "streamlit", "run", "dashboard_server.py",
                "--server.headless", "true"],
        "delay": 2.0,  # give the gateway a head start
    },
]

processes = []


def stream_output(proc, name):
    """Reads a subprocess's stdout line by line and prefixes it with its
    service name, so all three services' logs are readable in one window."""
    for line in iter(proc.stdout.readline, b""):
        if not line:
            break
        try:
            text = line.decode(errors="replace").rstrip()
        except Exception:
            text = str(line)
        print(f"[{name}] {text}")


def start_service(service):
    if "delay" in service:
        time.sleep(service["delay"])

    print(f"[{service['name']}] starting...")

    proc = subprocess.Popen(
        service["cmd"],
        cwd=service["cwd"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    processes.append(proc)

    t = threading.Thread(target=stream_output, args=(proc, service["name"]), daemon=True)
    t.start()


def shutdown(*_args):
    print("\nShutting down all services...")
    for proc in processes:
        if proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass

    # give them a moment to exit cleanly, then force-kill anything left
    time.sleep(2)
    for proc in processes:
        if proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass

    sys.exit(0)


def main():
    signal.signal(signal.SIGINT, shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown)

    print("=" * 60)
    print("IoT API Security Platform -- starting all services")
    print("=" * 60)
    print("API Server : http://127.0.0.1:8000")
    print("Gateway    : http://127.0.0.1:9000")
    print("Dashboard  : http://127.0.0.1:8501")
    print("=" * 60)
    print("Press Ctrl+C to stop everything.\n")

    threads = []
    for service in SERVICES:
        t = threading.Thread(target=start_service, args=(service,))
        t.start()
        threads.append(t)

    for t in threads:
        t.join()

    # keep the main thread alive while the services run in the background
    try:
        while True:
            time.sleep(1)
            # if any service died unexpectedly, say so (but keep others running)
            for proc, service in zip(processes, SERVICES):
                if proc.poll() is not None:
                    pass
    except KeyboardInterrupt:
        shutdown()


if __name__ == "__main__":
    main()
