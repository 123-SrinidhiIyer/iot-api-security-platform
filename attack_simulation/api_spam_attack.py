"""
Botnet-style attack simulator -- sends rapid, randomized (and sometimes
anomalous) traffic to the gateway from multiple simulated devices at
once, to exercise rate limiting, digital twin validation, and quarantine.

Usage:
    python api_spam_attack.py                # runs until Ctrl+C
    python api_spam_attack.py --duration 30   # runs for 30 seconds then stops
"""

import requests
import random
import time
import threading
import argparse
import sys

URL = "http://127.0.0.1:9000/device/data"

# matches configs/device_config.yaml exactly -- device1 plus bot_device_0..9
devices = [{"device_id": "device1", "api_key": "KEY123"}]
for i in range(10):
    devices.append({"device_id": f"bot_device_{i}", "api_key": "KEY123"})

stop_event = threading.Event()

stats_lock = threading.Lock()
stats = {"sent": 0, "success": 0, "blocked": 0, "error": 0}


def attack(device):
    while not stop_event.is_set():

        payload = {
            "device_id": device["device_id"],
            "api_key": device["api_key"],
            "temperature": random.choice([
                25, 26, 27,          # normal
                999, 888,            # obviously anomalous
                random.randint(100, 500),  # anomalous, varied
            ]),
        }

        try:
            r = requests.post(URL, json=payload, timeout=3)
            body = r.json()

            with stats_lock:
                stats["sent"] += 1
                if body.get("status") == "success":
                    stats["success"] += 1
                elif body.get("status") == "blocked":
                    stats["blocked"] += 1
                else:
                    stats["error"] += 1

        except requests.exceptions.RequestException:
            with stats_lock:
                stats["sent"] += 1
                stats["error"] += 1

        time.sleep(random.uniform(0.05, 0.2))


def print_stats_loop():
    while not stop_event.is_set():
        time.sleep(2)
        with stats_lock:
            print(f"[stats] sent={stats['sent']}  "
                  f"success={stats['success']}  "
                  f"blocked={stats['blocked']}  "
                  f"error={stats['error']}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration", type=int, default=None,
                         help="Stop automatically after N seconds (default: run until Ctrl+C)")
    args = parser.parse_args()

    print(f"Starting attack simulation against {URL}")
    print(f"Simulating {len(devices)} devices (device1 + bot_device_0..9)")
    print("Press Ctrl+C to stop.\n" if not args.duration
          else f"Will run for {args.duration} seconds.\n")

    threads = []
    for device in devices:
        t = threading.Thread(target=attack, args=(device,), daemon=True)
        t.start()
        threads.append(t)

    stats_thread = threading.Thread(target=print_stats_loop, daemon=True)
    stats_thread.start()

    try:
        if args.duration:
            time.sleep(args.duration)
        else:
            while True:
                time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        print("\nStopping...")
        stop_event.set()
        # daemon threads die with the process -- no need to join them,
        # and joining infinite-loop threads is exactly what caused the
        # original hang
        with stats_lock:
            print(f"Final: sent={stats['sent']}  success={stats['success']}  "
                  f"blocked={stats['blocked']}  error={stats['error']}")
        sys.exit(0)


if __name__ == "__main__":
    main()