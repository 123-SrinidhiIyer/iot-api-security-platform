import streamlit as st
import json
import os
import pandas as pd
import requests

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.join(BASE_DIR, "..")

TRAFFIC_LOG = os.path.join(PROJECT_ROOT, "logs", "traffic_logs.json")
SECURITY_LOG = os.path.join(PROJECT_ROOT, "logs", "security_events.json")
THREAT_DB = os.path.join(PROJECT_ROOT, "database", "threat_db.json")
QUARANTINE_DB = os.path.join(PROJECT_ROOT, "database", "quarantine_db.json")

st.set_page_config(page_title="IoT Security Dashboard", layout="wide")

st.title("IoT API Security Monitoring Dashboard")


@st.cache_data(ttl=3600)
def geolocate_ip(ip):
    """
    Free lookup via ip-api.com (45 requests/min limit, no key needed).
    Private/loopback IPs (127.0.0.1, 192.168.x.x, etc.) won't resolve to
    a real location -- that's expected on a LAN demo setup.
    """
    if ip in ("127.0.0.1", "localhost") or ip.startswith(("192.168.", "10.")):
        return {"country": "Local Network", "city": "-", "isp": "-"}

    try:
        resp = requests.get(f"http://ip-api.com/json/{ip}", timeout=3)
        data = resp.json()
        if data.get("status") == "success":
            return {
                "country": data.get("country", "-"),
                "city": data.get("city", "-"),
                "isp": data.get("isp", "-"),
            }
    except Exception:
        pass

    return {"country": "Unknown", "city": "-", "isp": "-"}

# ---------------------------
# REAL-TIME ATTACK COUNTERS
# ---------------------------

try:

    with open(SECURITY_LOG) as f:
        events = json.load(f)

    with open(THREAT_DB) as f:
        threat_db = json.load(f)

    with open(QUARANTINE_DB) as f:
        quarantine_db = json.load(f)

    total_attacks = len(events)

    # event types that actually result in a blocked request (i.e. the
    # gateway returned status="blocked"). FINGERPRINT_MISMATCH is
    # deliberately excluded -- it's a soft/logged-only check, not a block.
    BLOCKING_EVENTS = {"DIGITAL_TWIN_ANOMALY", "AI_ANOMALY", "RATE_LIMIT_BLOCK", "AUTH_FAILURE",
                        "IP_BLOCKED_HIT", "QUARANTINED_DEVICE_HIT"}

    blocked_requests = len([
        e for e in events
        if e.get("event", "") in BLOCKING_EVENTS
    ])

    active_threats = len(threat_db.get("blocked_ips", [])) + len(threat_db.get("suspicious_ips", []))

    quarantined_devices = len(quarantine_db.get("quarantined_devices", {}))

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Attacks", total_attacks)
    col2.metric("Blocked Requests", blocked_requests)
    col3.metric("Active Threats", active_threats)
    col4.metric("Quarantined Devices", quarantined_devices)

except:
    st.write("Counters not available yet")

# refresh button
if st.button("Refresh Dashboard"):
    st.rerun()

# ---------------------------
# TRAFFIC LOGS
# ---------------------------

st.header("Traffic Logs")

try:

    with open(TRAFFIC_LOG) as f:
        traffic = json.load(f)

    df = pd.json_normalize(traffic)

    st.dataframe(df.tail(20))

    st.subheader("Temperature Graph")

    if "data.temperature" in df.columns:
        temp_df = df.copy()
        temp_df["data.temperature"] = pd.to_numeric(temp_df["data.temperature"], errors="coerce")
        temp_df = temp_df.dropna(subset=["data.temperature"]).reset_index(drop=True)

        # Vega-Lite (which Altair uses) treats dots in field names as
        # nested-path lookups, not literal column names -- "data.temperature"
        # gets interpreted as "field temperature inside field data" rather
        # than the literal flat column pandas created. Rename to avoid it.
        temp_df = temp_df.rename(columns={
            "data.temperature": "temperature",
            "data.device_id": "device_id",
        })
        temp_df["reading_number"] = temp_df.index

        if not temp_df.empty:
            import altair as alt

            y_min = temp_df["temperature"].min()
            y_max = temp_df["temperature"].max()
            padding = max((y_max - y_min) * 0.1, 1)

            tooltip_fields = ["temperature", "timestamp"]
            if "device_id" in temp_df.columns:
                tooltip_fields.insert(0, "device_id")

            chart = alt.Chart(temp_df).mark_line(point=True).encode(
                x=alt.X("reading_number:Q", title="Reading #"),
                y=alt.Y("temperature:Q", title="Temperature",
                        scale=alt.Scale(domain=[y_min - padding, y_max + padding], zero=False)),
                tooltip=tooltip_fields,
            )

            st.altair_chart(chart, use_container_width=True)
        else:
            st.write("No numeric temperature data yet")

except:
    st.write("No traffic data yet")


# ---------------------------
# SECURITY EVENTS
# ---------------------------

st.header("Security Events")

try:

    with open(SECURITY_LOG) as f:
        events = json.load(f)

    edf = pd.DataFrame(events)

    st.dataframe(edf.tail(20))

    st.subheader("Attack Frequency")

    attack_counts = edf["event"].value_counts()

    st.bar_chart(attack_counts)

    st.subheader("Top Attacking Devices")

    device_counts = edf["device"].value_counts()

    st.bar_chart(device_counts)

except:
    st.write("No security events yet")
   
# ---------------------------
# THREAT INTELLIGENCE PANEL
# ---------------------------

st.header("Threat Intelligence")

try:

    with open(THREAT_DB) as f:
        threat_db = json.load(f)

    blocked_ips = threat_db.get("blocked_ips", [])
    suspicious_ips = threat_db.get("suspicious_ips", [])

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Blocked IPs")
        st.write(blocked_ips)

    with col2:
        st.subheader("Suspicious IPs")
        st.write(suspicious_ips)

    st.subheader("GeoIP Lookup")

    all_ips = sorted(set(blocked_ips + suspicious_ips))

    if all_ips:
        geo_rows = []
        for ip in all_ips:
            geo = geolocate_ip(ip)
            geo_rows.append({"ip": ip, **geo})
        st.dataframe(pd.DataFrame(geo_rows))
    else:
        st.write("No flagged IPs to look up yet")

except:
    st.write("No threat intelligence data")
# ---------------------------
# DEVICE QUARANTINE PANEL
# ---------------------------

import datetime

st.header("Device Quarantine")

try:

    with open(QUARANTINE_DB) as f:
        quarantine_db = json.load(f)

    quarantined_devices = quarantine_db.get("quarantined_devices", {})

    if len(quarantined_devices) == 0:
        st.write("No devices quarantined")

    else:
        st.subheader("Quarantined Devices")

        formatted = []

        for device, ts in quarantined_devices.items():
            time_str = datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
            formatted.append({
                "device": device,
                "quarantined_at": time_str
            })

        qdf = pd.DataFrame(formatted)

        st.dataframe(qdf)

except:
    st.write("No quarantine data")

# ---------------------------
# VULNERABILITY SCAN PANEL
# ---------------------------

st.subheader("Vulnerability Scan")

VULN_REPORT = os.path.join(PROJECT_ROOT, "database", "vulnerability_report.json")

SEVERITY_COLOR = {
    "critical": "🔴",
    "high": "🟠",
    "medium": "🟡",
    "low": "🔵",
    "info": "⚪",
}

try:
    with open(VULN_REPORT) as f:
        vuln_report = json.load(f)

    st.write(f"Last scanned: {vuln_report['scanned_at']} "
             f"-- {vuln_report['finding_count']} finding(s)")

    if vuln_report["finding_count"] == 0:
        st.write("No issues found.")
    else:
        for finding in vuln_report["findings"]:
            icon = SEVERITY_COLOR.get(finding["severity"], "⚪")
            with st.expander(f"{icon} [{finding['severity'].upper()}] {finding['title']}"):
                st.write(finding["detail"])

except FileNotFoundError:
    st.write("No scan run yet. From the `vulnerability_scanner/` folder, run: "
             "`python scanner.py`")
except Exception:
    st.write("Could not load vulnerability report")