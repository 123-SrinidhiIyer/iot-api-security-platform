import yaml
import os

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "configs", "device_config.yaml")


def load_device_config():

    if not os.path.exists(CONFIG_PATH):
        return {}

    with open(CONFIG_PATH, "r") as f:
        config = yaml.safe_load(f)

    return config.get("devices", {}) if config else {}


def authenticate_device(device_id, api_key):
    """API-key authentication (legacy / initial handshake path)."""

    if not device_id or not api_key:
        return False

    devices = load_device_config()

    if device_id not in devices:
        return False

    expected_key = devices[device_id].get("api_key")

    return api_key == expected_key


def verify_fingerprint(device_id, chip_id=None, firmware_version=None):
    """
    Soft check: compares reported hardware fingerprint against the one
    on file for this device. Returns (matches: bool, reason: str|None).
    A device with no fingerprint on file always passes (fingerprinting
    is opt-in per device, so older/unconfigured devices aren't blocked).
    """

    devices = load_device_config()
    device_cfg = devices.get(device_id, {})
    expected = device_cfg.get("fingerprint")

    if not expected:
        return True, None

    if chip_id is not None and expected.get("chip_id") and chip_id != expected["chip_id"]:
        return False, f"chip_id mismatch (expected {expected['chip_id']}, got {chip_id})"

    if firmware_version is not None and expected.get("firmware_version") \
            and firmware_version != expected["firmware_version"]:
        return False, (
            f"firmware_version mismatch "
            f"(expected {expected['firmware_version']}, got {firmware_version})"
        )

    return True, None
