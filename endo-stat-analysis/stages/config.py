"""Shared paths, constants, and the Likert-to-ordinal encoding used across stages."""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # analysis/

DEFAULT_DATA_DIR = os.path.join(
    HERE, "..", "model",
    "mcphases-a-dataset-of-physiological-hormonal-and-self-reported-events-and-symptoms-for-menstrual-health-tracking-with-wearables-1.0.0",
)
DEFAULT_KI_DIR = os.path.join(
    HERE, "..", "model",
    "ki-endolist-endometriosis-longitudinal-individualized-symptoms-tracking-dataset-1.0.0",
)
DEFAULT_OUT_DIR = os.path.join(HERE, "output")
PLOTS_DIRNAME = "plots"

PHASE_ORDER = ["Menstrual", "Follicular", "Fertility", "Luteal"]
PHASE_COLORS = {"Menstrual": "#c0392b", "Follicular": "#2980b9", "Fertility": "#27ae60", "Luteal": "#8e44ad"}

# hormones_and_selfreport.csv encodes each symptom on a 0-5 Likert scale, but
# mixes two representations in the same column (text labels, and for
# `headaches`/`stress` specifically, literal digit strings too) -- this maps
# either representation to the same 0-4 ordinal.
LIKERT_MAP = {
    "Not at all": 0, "Very Low": 0, "Very Low/Little": 0,
    "Low": 1, "Somewhat Light": 1,
    "Moderate": 2,
    "High": 3,
    "Very High": 4,
}
FLOW_MAP = {
    "Not at all": 0, "Spotting / Very Light": 1, "Somewhat Light": 1, "Light": 2,
    "Moderate": 3, "Somewhat Heavy": 4, "Heavy": 5, "Very Heavy": 6,
}
LIKERT_COLS = [
    "appetite", "exerciselevel", "headaches", "cramps", "sorebreasts", "fatigue",
    "sleepissue", "moodswing", "stress", "foodcravings", "indigestion", "bloating",
]

# streaming-profiler tuning (stages/wearables_streaming.py) -- kept here so
# the memory/speed tradeoff is visible next to the other shared constants.
CHUNKSIZE = 500_000
PER_CHUNK_SAMPLE = 1000
RESERVOIR_CAP = 40_000


def encode_likert(series: pd.Series) -> pd.Series:
    def f(v):
        if pd.isna(v):
            return np.nan
        s = str(v).strip()
        if s in LIKERT_MAP:
            return LIKERT_MAP[s]
        try:
            return float(s)  # handles the mixed numeric-string coding found in headaches/stress
        except ValueError:
            return np.nan
    return series.map(f)
