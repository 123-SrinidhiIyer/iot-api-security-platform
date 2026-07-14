# ESP8266 Firmware

`esp8266_firmware.ino` — the client sketch that turns a real ESP8266 into
a device the gateway recognizes.

## Arduino IDE setup
1. Install the ESP8266 board package (Board Manager URL:
   `http://arduino.esp8266.com/stable/package_esp8266com_index.json`).
2. Install the **ArduinoJson** library (by Benoit Blanchon) via Library Manager.
3. Select your board (e.g. NodeMCU 1.0) and the correct COM port.

## Before flashing
Edit the top of the sketch:
- `WIFI_SSID` / `WIFI_PASSWORD`
- `GATEWAY_HOST` — your laptop's LAN IP (find with `ipconfig`/`ifconfig`),
  **not** `127.0.0.1` — that would mean "the ESP8266 itself."
- `DEVICE_ID` / `API_KEY` / `CHIP_ID` / `FIRMWARE_VERSION` — must exactly
  match an entry in `configs/device_config.yaml` on the gateway.

## Sensor wiring
The `read*()` functions at the top of the sketch are stubbed with random
values so the sketch compiles and runs without hardware attached. Replace
them with real sensor reads once you've wired up your DHT22 / MQ-2 / etc.
Any sensor you don't have connected — just don't send that field; the
gateway's digital twin check only validates fields that are present.

## Firewall
Make sure your laptop's firewall allows inbound connections on the
gateway's port (9000) from your local network, or the ESP8266's requests
will time out even though everything else is configured correctly.
