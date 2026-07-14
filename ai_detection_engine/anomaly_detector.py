import json
import os
import pandas as pd
from sklearn.ensemble import IsolationForest

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, "..", "logs", "traffic_logs.json")

SENSOR_FIELDS = ["temperature", "humidity", "gas", "pressure", "battery"]


def load_logs():

    with open(LOG_FILE) as f:
        logs = json.load(f)

    rows = []

    for entry in logs:
        record = entry["data"]
        row = {field: record[field] for field in SENSOR_FIELDS if field in record}
        if row:
            rows.append(row)

    df = pd.DataFrame(rows)
    return df.fillna(df.median(numeric_only=True)) if not df.empty else df


def train_model(df):

    model = IsolationForest(contamination=0.1)
    model.fit(df)
    return model


def detect_anomalies(model, df):

    predictions = model.predict(df)
    df = df.copy()
    df["anomaly"] = predictions
    return df


if __name__ == "__main__":

    df = load_logs()

    if df.empty:
        print("No usable log data found yet.")
    else:
        model = train_model(df)
        result = detect_anomalies(model, df)
        print(result)
