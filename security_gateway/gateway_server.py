import sys
import os

# allow imports from project root
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi import FastAPI, Request
import requests
import joblib
import pandas as pd

from security_logger import log_event
from auth_manager import authenticate_device, verify_fingerprint
from jwt_manager import issue_token, verify_token
from quarantine_manager import quarantine_device, is_quarantined
from threat_intelligence import block_ip, mark_suspicious, is_blocked
from rate_limiter import is_rate_limited
from ai_detection_engine.digital_twin import digital_twin_check

app = FastAPI()

API_SERVER = "http://127.0.0.1:8000/device/data"

SENSOR_FIELDS = ["temperature", "humidity", "gas", "pressure", "battery"]

# resolve model path relative to this file, not the working directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "..", "ai_detection_engine", "anomaly_model.pkl")

model_bundle = None
if os.path.exists(MODEL_PATH):
    model_bundle = joblib.load(MODEL_PATH)
    # backward-compat: older model files were saved as a bare estimator
    if not isinstance(model_bundle, dict):
        model_bundle = {
            "model": model_bundle,
            "columns": ["temperature"],
            "medians": {"temperature": 25},
        }
else:
    print(f"[gateway] WARNING: anomaly model not found at {MODEL_PATH}. "
          f"AI anomaly detection will be skipped until you run model_training.py")


def extract_sensor_readings(data):
    return {field: data[field] for field in SENSOR_FIELDS if field in data}


@app.post("/auth/token")
async def get_token(request: Request):
    """
    Devices call this once with their API key to get a short-lived JWT,
    which they then send as 'Authorization: Bearer <token>' on
    /device/data instead of resending the raw API key every time.
    """

    data = await request.json()
    device_id = data.get("device_id")
    api_key = data.get("api_key")

    if not authenticate_device(device_id, api_key):
        return {"status": "error", "reason": "Authentication failed"}

    token = issue_token(device_id)
    return {"status": "success", "token": token, "expires_in": 3600}


@app.post("/device/data")
async def gateway(request: Request):

    client_ip = request.client.host

    # ----------------------------
    # Threat Intelligence Check
    # ----------------------------

    if is_blocked(client_ip):
        log_event(
            event_type="IP_BLOCKED_HIT",
            device_id=None,
            ip=client_ip,
            details="request from an already-blocked IP"
        )
        return {
            "status": "blocked",
            "reason": "IP blocked by threat intelligence"
        }

    # ----------------------------
    # Rate Limiting
    # ----------------------------

    if is_rate_limited(client_ip):
        block_ip(client_ip)
        log_event(
            event_type="RATE_LIMIT_BLOCK",
            device_id=None,
            ip=client_ip,
            details="request rate exceeded"
        )
        return {
            "status": "blocked",
            "reason": "Too many requests - IP blocked"
        }

    # ----------------------------
    # Read Request Data
    # ----------------------------

    data = await request.json()

    device_id = data.get("device_id")
    api_key = data.get("api_key")
    chip_id = data.get("chip_id")
    firmware_version = data.get("firmware_version")

    # ----------------------------
    # Check Quarantine
    # ----------------------------

    if is_quarantined(device_id):
        mark_suspicious(client_ip)
        log_event(
            event_type="QUARANTINED_DEVICE_HIT",
            device_id=device_id,
            ip=client_ip,
            details="request from an already-quarantined device"
        )
        return {
            "status": "blocked",
            "reason": "device quarantined"
        }

    # ----------------------------
    # Device Authentication
    # (either a Bearer JWT from /auth/token, or a raw API key)
    # ----------------------------

    auth_header = request.headers.get("Authorization", "")
    authenticated = False

    if auth_header.startswith("Bearer "):
        token = auth_header.removeprefix("Bearer ").strip()
        token_device_id = verify_token(token)
        authenticated = token_device_id is not None and token_device_id == device_id
    else:
        authenticated = authenticate_device(device_id, api_key)

    if not authenticated:
        mark_suspicious(client_ip)
        log_event(
            event_type="AUTH_FAILURE",
            device_id=device_id,
            ip=client_ip,
            details=None
        )
        return {
            "status": "blocked",
            "reason": "Authentication failed"
        }

    # ----------------------------
    # Device Fingerprint Check (soft — logs but doesn't hard-block,
    # since a device impersonating a known device_id with valid
    # credentials but a wrong chip_id is itself a signal worth flagging
    # for follow-up rather than silently dropping)
    # ----------------------------

    fp_ok, fp_reason = verify_fingerprint(device_id, chip_id, firmware_version)

    if not fp_ok:
        mark_suspicious(client_ip)
        log_event(
            event_type="FINGERPRINT_MISMATCH",
            device_id=device_id,
            ip=client_ip,
            details=fp_reason
        )

    # ----------------------------
    # Digital Twin Check
    # ----------------------------

    readings = extract_sensor_readings(data)

    twin_ok, violations = digital_twin_check(device_id, readings)

    if not twin_ok:
        quarantine_device(device_id)
        log_event(
            event_type="DIGITAL_TWIN_ANOMALY",
            device_id=device_id,
            ip=client_ip,
            details="; ".join(violations)
        )
        return {
            "status": "blocked",
            "reason": "Digital twin anomaly - device quarantined",
            "violations": violations
        }

    # ----------------------------
    # AI Anomaly Detection
    # ----------------------------

    if model_bundle is not None and readings:
        columns = model_bundle["columns"]
        medians = model_bundle["medians"]

        feature_row = {col: readings.get(col, medians.get(col, 0)) for col in columns}
        df = pd.DataFrame([feature_row])[columns]

        prediction = model_bundle["model"].predict(df)[0]

        if prediction == -1:
            quarantine_device(device_id)
            log_event(
                event_type="AI_ANOMALY",
                device_id=device_id,
                ip=client_ip,
                details=readings
            )
            return {
                "status": "blocked",
                "reason": "AI anomaly detected"
            }

    # ----------------------------
    # Forward Request to API Server
    # ----------------------------

    try:
        response = requests.post(API_SERVER, json=data, timeout=5)
        return response.json()
    except requests.exceptions.RequestException as e:
        return {
            "status": "error",
            "reason": f"Failed to reach API server: {e}"
        }