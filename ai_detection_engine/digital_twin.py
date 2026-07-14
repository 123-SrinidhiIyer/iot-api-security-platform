import yaml
import os

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "configs", "device_config.yaml")

# sensors we know how to validate; each maps to a default safe range
# used only if a device's config doesn't specify that sensor
DEFAULT_LIMITS = {
    "temperature": {"min": 20, "max": 40},
    "humidity": {"min": 20, "max": 90},
    "gas": {"min": 0, "max": 400},
    "pressure": {"min": 950, "max": 1050},
    "battery": {"min": 3.0, "max": 4.2},
}


def load_device_profiles():

    if not os.path.exists(CONFIG_PATH):
        return {}

    with open(CONFIG_PATH, "r") as f:
        config = yaml.safe_load(f)

    devices = config.get("devices", {}) if config else {}

    profiles = {}

    for device_id, cfg in devices.items():
        limits = cfg.get("limits", {}) if cfg else {}

        # backward-compat: old config used flat min_temp/max_temp
        if not limits and ("min_temp" in cfg or "max_temp" in cfg):
            limits = {
                "temperature": {
                    "min": cfg.get("min_temp", 20),
                    "max": cfg.get("max_temp", 40),
                }
            }

        profiles[device_id] = limits

    return profiles


def digital_twin_check(device_id, readings):
    """
    readings: dict of sensor_name -> value, e.g.
              {"temperature": 25, "humidity": 45, "gas": 120}
    Any missing sensor is skipped (not every device has every sensor).
    Returns (is_ok: bool, violations: list[str]).
    """

    if isinstance(readings, (int, float)):
        # backward-compat: caller passed a bare temperature value
        readings = {"temperature": readings}

    profiles = load_device_profiles()
    device_limits = profiles.get(device_id, {})

    violations = []

    for sensor, value in readings.items():
        if value is None:
            continue

        limits = device_limits.get(sensor) or DEFAULT_LIMITS.get(sensor)
        if limits is None:
            continue  # unknown sensor type, nothing to validate against

        if value < limits["min"] or value > limits["max"]:
            violations.append(
                f"{sensor}={value} outside expected range "
                f"[{limits['min']}, {limits['max']}]"
            )

    return (len(violations) == 0, violations)
