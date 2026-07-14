import json
import os
import sys
from datetime import datetime

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LOG_FILE = os.path.join(BASE_DIR, "logs", "security_events.json")

sys.path.append(os.path.dirname(__file__))
from alert_manager import send_alert  # noqa: E402


def log_event(event_type, device_id=None, ip=None, details=None):

    event = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "event": event_type,
        "device": device_id,
        "ip": ip,
        "details": details
    }

    # ensure log directory exists
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

    # if file does not exist create it
    if not os.path.exists(LOG_FILE):
        with open(LOG_FILE, "w") as f:
            json.dump([], f)

    try:
        with open(LOG_FILE, "r") as f:
            data = json.load(f)
    except:
        data = []

    data.append(event)

    with open(LOG_FILE, "w") as f:
        json.dump(data, f, indent=4)

    # best-effort alert -- never let a notification failure break logging
    try:
        send_alert(event_type, device_id, ip, details)
    except Exception as e:
        print(f"[security_logger] alert dispatch failed: {e}")
