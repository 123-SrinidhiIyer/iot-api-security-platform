import json
import os
import time

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "database", "quarantine_db.json")

QUARANTINE_TIME = 300  # seconds


def load_db():

    if not os.path.exists(DB_PATH):
        return {"quarantined_devices": {}}

    with open(DB_PATH, "r") as f:
        return json.load(f)


def save_db(data):

    with open(DB_PATH, "w") as f:
        json.dump(data, f, indent=4)


def quarantine_device(device_id):

    db = load_db()

    if "quarantined_devices" not in db:
        db["quarantined_devices"] = {}

    db["quarantined_devices"][device_id] = time.time()

    save_db(db)


def is_quarantined(device_id):

    db = load_db()

    devices = db.get("quarantined_devices", {})

    if device_id not in devices:
        return False

    quarantine_time = devices[device_id]

    if time.time() - quarantine_time > QUARANTINE_TIME:
        remove_device(device_id)
        return False

    return True


def remove_device(device_id):

    db = load_db()

    if device_id in db.get("quarantined_devices", {}):
        del db["quarantined_devices"][device_id]

    save_db(db)