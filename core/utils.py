from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from tensorflow.keras.models import load_model

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "turbofan_model.h5"
SCALER_PATH = BASE_DIR / "scaler.pkl"
SEQUENCE_LENGTH = 40

_model = None
_scaler = None
_artifacts_checked = False
_artifacts_error = None
DISPLAY_METRIC_PREFERENCES = [
    ("sensor_11", "Sensor 11"),
    ("sensor_7", "Sensor 7"),
    ("sensor_15", "Sensor 15"),
]


def _coerce_dataframe(file_or_data):
    if hasattr(file_or_data, "read"):
        if hasattr(file_or_data, "seek"):
            file_or_data.seek(0)
        return pd.read_csv(file_or_data)
    if isinstance(file_or_data, pd.DataFrame):
        return file_or_data.copy()
    return pd.DataFrame(file_or_data)


def _load_artifacts():
    global _model, _scaler, _artifacts_checked, _artifacts_error

    if _artifacts_checked:
        return _model, _scaler

    _artifacts_checked = True

    if not MODEL_PATH.exists() or not SCALER_PATH.exists():
        missing = []
        if not MODEL_PATH.exists():
            missing.append(MODEL_PATH.name)
        if not SCALER_PATH.exists():
            missing.append(SCALER_PATH.name)
        _artifacts_error = f"Missing ML artifacts: {', '.join(missing)}"
        return None, None

    try:
        _scaler = joblib.load(SCALER_PATH)
        _model = load_model(MODEL_PATH)
    except Exception as exc:
        _artifacts_error = f"Unable to load ML artifacts: {exc}"
        _model = None
        _scaler = None

    return _model, _scaler


def get_prediction_warning():
    _load_artifacts()
    return _artifacts_error


def _prepare_features(df, scaler):
    feature_names = getattr(scaler, "feature_names_in_", None)
    if feature_names is None:
        raise ValueError("The scaler is missing feature metadata needed for prediction.")

    missing_features = [name for name in feature_names if name not in df.columns]
    if missing_features:
        raise ValueError(
            "Uploaded data is missing required columns: "
            + ", ".join(missing_features[:5])
        )

    features = df.loc[:, feature_names]
    if len(features) <= SEQUENCE_LENGTH:
        raise ValueError(
            f"Need more than {SEQUENCE_LENGTH} rows of telemetry for prediction."
        )

    return features, feature_names


def _build_metric_cards(df):
    metric_cards = []

    for column_name, label in DISPLAY_METRIC_PREFERENCES:
        if column_name in df.columns:
            value = df[column_name].iloc[-1]
            metric_cards.append(
                {
                    "label": label,
                    "value": f"{float(value):.2f}",
                    "caption": f"Latest value from {column_name}",
                }
            )

    metric_cards.insert(
        0,
        {
            "label": "Telemetry Rows",
            "value": str(len(df)),
            "caption": f"Sequence window {SEQUENCE_LENGTH}",
        },
    )

    return metric_cards[:4]


def analyze_telemetry(file_or_data):
    df = _coerce_dataframe(file_or_data)
    model, scaler = _load_artifacts()

    if model is None or scaler is None:
        raise RuntimeError(_artifacts_error or "Prediction artifacts could not be loaded.")

    features, feature_names = _prepare_features(df, scaler)
    scaled = scaler.transform(features)
    sequences = np.array(
        [scaled[index:index + SEQUENCE_LENGTH] for index in range(len(scaled) - SEQUENCE_LENGTH)]
    )
    predictions = model.predict(sequences, verbose=0)
    cycles = int(predictions[-1][0])

    health = "Good" if cycles > 100 else "Warning" if cycles > 50 else "Critical"
    color = "#4ade80" if health == "Good" else "#facc15" if health == "Warning" else "#ef4444"

    return {
        "cycles": cycles,
        "health": health,
        "color": color,
        "telemetry_rows": len(features),
        "feature_count": len(feature_names),
        "sequence_length": SEQUENCE_LENGTH,
        "metric_cards": _build_metric_cards(df),
        "vibration": round(float(df["sensor_11"].iloc[-1]), 2) if "sensor_11" in df.columns else None,
        "pressure": round(float(df["sensor_7"].iloc[-1]), 2) if "sensor_7" in df.columns else None,
        "fuel_flow": round(float(df["sensor_15"].iloc[-1]), 2) if "sensor_15" in df.columns else None,
    }


def predict(file_or_data):
    return analyze_telemetry(file_or_data)["cycles"]
