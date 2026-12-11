"""
5G NSA measurement CSV processing
---------------------------------
Place raw CSV files in: Dataset/raw/
Run: python main.py

The script:
1. Loads and combines CSV files.
2. Standardizes common column-name variants.
3. Cleans timestamps and numeric radio measurements.
4. Detects serving-cell changes as candidate handover events.
5. Exports cleaned data, handover events, summary statistics, and plots.

IMPORTANT:
- A serving Cell ID change is treated as a candidate handover indicator.
- Confirm handover events against your measurement procedure/logs before
  reporting them as confirmed handovers.
- If your CSV headers differ, extend ALIASES below.
"""

from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "Dataset" / "raw"
PROCESSED_DIR = BASE_DIR / "Dataset" / "processed"
GRAPH_DIR = BASE_DIR / "Results" / "graphs"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
GRAPH_DIR.mkdir(parents=True, exist_ok=True)

# Canonical column names and common alternatives.
ALIASES = {
    "timestamp": [
        "timestamp", "time", "date_time", "datetime", "date time",
        "measurement_time"
    ],
    "serving_cell_id": [
        "serving_cell_id", "serving cell id", "cell_id", "cell id",
        "lte serving cell id", "nr serving cell id"
    ],
    "neighbor_cell_id": [
        "neighbor_cell_id", "neighbor cell id", "neighbor_cell",
        "neighbor cell", "neighbor"
    ],
    "pci": ["pci", "physical_cell_id", "physical cell id"],
    "tac": ["tac", "tracking_area_code", "tracking area code"],
    "arfcn": ["arfcn", "earfcn", "nrarfcn", "frequency_channel_number"],
    "rsrp": ["rsrp", "lte_rsrp", "nr_rsrp", "ss_rsrp"],
    "rsrq": ["rsrq", "lte_rsrq", "nr_rsrq", "ss_rsrq"],
    "sinr": ["sinr", "snr", "ss_sinr"],
    "latitude": ["latitude", "lat", "gps_latitude", "gps latitude"],
    "longitude": ["longitude", "lon", "lng", "gps_longitude", "gps longitude"],
}

def normalize_header(value):
    """Normalize a CSV header for matching."""
    return str(value).strip().lower().replace("-", "_")

def standardize_columns(df):
    """Rename recognized CSV headers to canonical names."""
    rename_map = {}
    normalized = {normalize_header(col): col for col in df.columns}

    for canonical, candidates in ALIASES.items():
        for candidate in candidates:
            key = normalize_header(candidate)
            if key in normalized:
                rename_map[normalized[key]] = canonical
                break

    return df.rename(columns=rename_map)

def load_csv_files():
    files = sorted(RAW_DIR.glob("*.csv"))
    if not files:
        raise FileNotFoundError(
            f"No CSV files found. Copy your measurement CSV files into: {RAW_DIR}"
        )

    frames = []
    for file in files:
        try:
            frame = pd.read_csv(file, encoding="utf-8-sig")
        except UnicodeDecodeError:
            frame = pd.read_csv(file, encoding="cp1252")

        frame = standardize_columns(frame)
        frame["source_file"] = file.name
        frames.append(frame)
        print(f"Loaded: {file.name} ({len(frame)} rows)")

    return pd.concat(frames, ignore_index=True, sort=False)

def clean_data(df):
    """Clean timestamps, measurements, duplicate rows, and sort records."""
    if "timestamp" not in df.columns:
        raise ValueError(
            "Timestamp column was not identified. Check your CSV header and ALIASES."
        )

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")

    numeric_columns = [
        "serving_cell_id", "neighbor_cell_id", "pci", "tac", "arfcn",
        "rsrp", "rsrq", "sinr", "latitude", "longitude"
    ]

    for col in numeric_columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["timestamp"])
    df = df.drop_duplicates()
    df = df.sort_values("timestamp").reset_index(drop=True)

    return df

def detect_candidate_handovers(df):
    """
    Detect changes in serving_cell_id between consecutive measurements.
    These are candidate handover events, not proof of a completed handover.
    """
    if "serving_cell_id" not in df.columns:
        print("WARNING: serving_cell_id column not found; handover detection skipped.")
        return pd.DataFrame()

    events = df.copy()
    events["previous_serving_cell_id"] = events["serving_cell_id"].shift(1)

    changed = (
        events["serving_cell_id"].notna()
        & events["previous_serving_cell_id"].notna()
        & (events["serving_cell_id"] != events["previous_serving_cell_id"])
    )

    result_columns = [
        "timestamp", "previous_serving_cell_id", "serving_cell_id"
    ]
    for col in ["pci", "tac", "arfcn", "rsrp", "rsrq", "sinr",
                "latitude", "longitude", "source_file"]:
        if col in events.columns:
            result_columns.append(col)

    handovers = events.loc[changed, result_columns].copy()
    handovers = handovers.rename(
        columns={"serving_cell_id": "new_serving_cell_id"}
    )
    handovers.insert(0, "event_number", range(1, len(handovers) + 1))
    return handovers

def create_summary(df, handovers):
    """Create descriptive statistics for available radio measurements."""
    metrics = [c for c in ["rsrp", "rsrq", "sinr"] if c in df.columns]

    if metrics:
        summary = df[metrics].describe().T
        summary.to_csv(PROCESSED_DIR / "radio_measurement_summary.csv")
    else:
        print("WARNING: No RSRP/RSRQ/SINR columns found; summary skipped.")

    counts = pd.DataFrame({
        "metric": ["measurement_rows", "candidate_serving_cell_changes"],
        "value": [len(df), len(handovers)]
    })
    counts.to_csv(PROCESSED_DIR / "dataset_counts.csv", index=False)

def create_plots(df):
    """Save time-series plots for available radio measurements."""
    for metric in ["rsrp", "rsrq", "sinr"]:
        if metric not in df.columns:
            continue

        plot_data = df.dropna(subset=["timestamp", metric])
        if plot_data.empty:
            continue

        plt.figure(figsize=(12, 5))
        plt.plot(plot_data["timestamp"], plot_data[metric], linewidth=1)
        plt.xlabel("Time")
        plt.ylabel(metric.upper())
        plt.title(f"{metric.upper()} over time")
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        output = GRAPH_DIR / f"{metric}_over_time.png"
        plt.savefig(output, dpi=200)
        plt.close()
        print(f"Saved graph: {output}")

def main():
    print("=== 5G NSA CSV processing started ===")

    data = load_csv_files()
    data = clean_data(data)

    handovers = detect_candidate_handovers(data)

    data.to_csv(
        PROCESSED_DIR / "combined_cleaned_dataset.csv",
        index=False,
        encoding="utf-8-sig"
    )
    handovers.to_csv(
        PROCESSED_DIR / "candidate_handover_events.csv",
        index=False,
        encoding="utf-8-sig"
    )

    create_summary(data, handovers)
    create_plots(data)

    print("\n=== Processing completed ===")
    print(f"Cleaned measurement rows: {len(data)}")
    print(f"Candidate serving-cell changes: {len(handovers)}")
    print(f"Output folder: {PROCESSED_DIR}")
    print(f"Graph folder: {GRAPH_DIR}")

if __name__ == "__main__":
    main()
