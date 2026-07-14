# AI-Based IoT API Security Platform

## Setup
```bash
pip install -r requirements.txt
```

## Running everything -- one command
```bash
python start_all.py
```
This starts the API server, security gateway, and dashboard together in
one window -- each line is tagged with which service it's from. Press
**Ctrl+C once** to stop all three cleanly.

- Windows: double-click `start_all.bat` instead
- Mac/Linux: `./start_all.sh` instead

Once running:
- API Server: http://127.0.0.1:8000
- Gateway: http://127.0.0.1:9000
- Dashboard: http://127.0.0.1:8501 (open this in your browser)

## Running services individually (for debugging one at a time)
If something's misbehaving and you want to isolate which service, run
them separately in their own terminals instead of `start_all.py`:

**API server (backend)**
```bash
cd api_server
uvicorn server:app --port 8000
```

**Security Gateway**
```bash
cd security_gateway
uvicorn gateway_server:app --port 9000
```

**Dashboard**
```bash
cd monitoring_dashboard
streamlit run dashboard_server.py
```

## Environment variables (optional)
```bash
# JWT signing secret -- if unset, falls back to a dev-only default
export GATEWAY_JWT_SECRET="pick-a-long-random-string"

# Telegram alerts for DIGITAL_TWIN_ANOMALY / AI_ANOMALY / RATE_LIMIT_BLOCK /
# FINGERPRINT_MISMATCH events -- if unset, alerts are silently skipped and
# events are still logged normally.
export TELEGRAM_BOT_TOKEN="123456:ABC-DEF..."
export TELEGRAM_CHAT_ID="your_chat_id"
```
Set these before running `start_all.py` / `start_all.bat` if you want them.

## Training the AI anomaly model
Needs some traffic in `logs/traffic_logs.json` first (run the system for a
while, or run the attack simulator below, then train):
```bash
cd ai_detection_engine
python model_training.py
```
Restart the gateway (or re-run `start_all.py`) after training so it picks
up the new model file.

## Simulating an attack
```bash
cd attack_simulation
python api_spam_attack.py
```

## Sending a real request (API-key flow)
```bash
curl -X POST http://127.0.0.1:9000/device/data \
  -H "Content-Type: application/json" \
  -d '{"device_id":"device1","api_key":"KEY123","temperature":25,"humidity":45}'
```

## Sending a real request (JWT flow)
```bash
# 1. Get a token
curl -X POST http://127.0.0.1:9000/auth/token \
  -H "Content-Type: application/json" \
  -d '{"device_id":"device1","api_key":"KEY123"}'

# 2. Use it
curl -X POST http://127.0.0.1:9000/device/data \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token from step 1>" \
  -d '{"device_id":"device1","temperature":25,"humidity":45,"chip_id":"ESP8266_001","firmware_version":"1.0.0"}'
```

## ESP8266 hardware
See `esp32_devices/README.md` and `esp32_devices/esp8266_firmware.ino`.

## Project layout
- `start_all.py` / `start_all.bat` / `start_all.sh` -- one-command launcher
- `api_server/` -- backend that only ever sees traffic the gateway has approved
- `security_gateway/` -- auth (API key + JWT), rate limiting, threat intel,
  quarantine, digital twin + AI anomaly checks, alerting
- `ai_detection_engine/` -- digital twin validation + Isolation Forest anomaly model
- `monitoring_dashboard/` -- Streamlit SOC dashboard
- `attack_simulation/` -- botnet-style load generator for testing
- `esp32_devices/` -- real ESP8266 firmware
- `configs/device_config.yaml` -- per-device API keys, sensor limits, fingerprints
- `database/`, `logs/` -- runtime state (JSON files, not meant for git)
