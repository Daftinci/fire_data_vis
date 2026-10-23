"""Loading and preparing the FIRMS fire detections."""
import json
import zipfile

import pandas as pd

from .config import ARCHIVE_JSON, DATA_DIR, NRT_JSON, ZIP_PATH
from .geo import filter_inside, load_indonesia


def extract_zip():
    """Extract the FIRMS zip when the json files are missing or older than the zip."""
    jsons = [ARCHIVE_JSON, NRT_JSON]
    if all(p.exists() and p.stat().st_mtime >= ZIP_PATH.stat().st_mtime for p in jsons):
        return
    with zipfile.ZipFile(ZIP_PATH, "r") as zip_ref:
        zip_ref.extractall(DATA_DIR)


def load_fire_data(only_indonesia=True):
    """All detections (archive + near real time) with a UTC datetime index.

    The NRT (Near Real Time) file has no "type" column because of NRT limitations, and this
    project counts every hotspot, so "type" is dropped from the archive before concatenating.
    The "datetime" column is also kept as the index (drop=False).
    """
    extract_zip()
    with open(ARCHIVE_JSON) as f:
        archive = pd.json_normalize(json.load(f))
    with open(NRT_JSON) as f:
        nrt = pd.json_normalize(json.load(f))

    df = pd.concat([archive.drop(columns=["type"]), nrt], ignore_index=True)
    df["datetime"] = pd.to_datetime(
        df["acq_date"] + " " + df["acq_time"], format="%Y-%m-%d %H%M", utc=True)
    df = df.set_index("datetime", drop=False)

    if only_indonesia:
        df = filter_inside(df, load_indonesia())
    return df


def daily_counts(df):
    """Detections per day, with a centred 7-day rolling mean ("Rolling 7D")."""
    df_day = df.resample("D").size().reset_index(name="Total Count")
    df_day["Rolling 7D"] = df_day["Total Count"].rolling(7, center=True, min_periods=1).mean()
    return df_day
