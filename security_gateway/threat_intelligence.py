import json
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "database", "threat_db.json")


def load_db():

    default = {"blocked_ips": [], "suspicious_ips": []}

    if not os.path.exists(DB_PATH):
        return default

    try:
        with open(DB_PATH, "r") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return default

    # guard against legacy/corrupted files that aren't the expected
    # {"blocked_ips": [...], "suspicious_ips": [...]} shape -- rather
    # than crash every request, fall back to a safe empty state
    if not isinstance(data, dict):
        return default

    data.setdefault("blocked_ips", [])
    data.setdefault("suspicious_ips", [])

    return data


def save_db(data):

    with open(DB_PATH, "w") as f:
        json.dump(data, f, indent=4)


def block_ip(ip):

    db = load_db()

    if ip not in db["blocked_ips"]:
        db["blocked_ips"].append(ip)

    save_db(db)


def mark_suspicious(ip):

    db = load_db()

    if ip not in db["suspicious_ips"]:
        db["suspicious_ips"].append(ip)

    save_db(db)


def is_blocked(ip):

    db = load_db()

    return ip in db.get("blocked_ips", [])


def is_suspicious(ip):

    db = load_db()

    return ip in db.get("suspicious_ips", [])