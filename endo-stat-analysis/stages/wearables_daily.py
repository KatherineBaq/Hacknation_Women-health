"""Stage 3: profile the mid-size (<55MB) daily-summary Fitbit/Dexcom files.
Small enough to load fully with pandas; each is aggregated to one row per
(id, day_in_study) and cached for the stage-4 join.
"""
import json

import numpy as np
import pandas as pd

# no real mmol/L CGM reading exceeds this -- see the unit-mixing note below
GLUCOSE_MGDL_THRESHOLD = 25
GLUCOSE_MGDL_TO_MMOL = 18.0182


def _basic_profile(df: pd.DataFrame, numeric_cols: list) -> dict:
    p = {"n_rows": len(df), "n_subjects": df["id"].nunique(),
         "missingness": df.isna().mean().round(4).to_dict()}
    for c in numeric_cols:
        if c in df.columns:
            p[f"{c}_stats"] = df[c].describe().round(3).to_dict()
    return p


def profile_daily_wearable_files(data_dir: str, out_dir: str) -> dict:
    results = {}

    sleep = pd.read_csv(f"{data_dir}/sleep.csv")
    results["sleep"] = _basic_profile(sleep, ["efficiency", "minutesasleep", "minutesawake", "timeinbed"])
    sleep.groupby(["id", "sleep_start_day_in_study"]).agg(
        sleep_efficiency=("efficiency", "mean"), sleep_minutesasleep=("minutesasleep", "sum"),
        sleep_minutesawake=("minutesawake", "sum"), sleep_timeinbed=("timeinbed", "sum"),
    ).reset_index().rename(columns={"sleep_start_day_in_study": "day_in_study"}).to_parquet(f"{out_dir}/_cache_daily_sleep.parquet")

    sleep_score = pd.read_csv(f"{data_dir}/sleep_score.csv")
    results["sleep_score"] = _basic_profile(sleep_score, ["overall_score", "restlessness", "deep_sleep_in_minutes"])
    sleep_score.groupby(["id", "day_in_study"]).agg(
        sleep_overall_score=("overall_score", "mean"), sleep_restlessness=("restlessness", "mean"),
    ).reset_index().to_parquet(f"{out_dir}/_cache_daily_sleep_score.parquet")
    sleep_score.groupby(["id", "day_in_study"]).agg(
        deep_sleep_min=("deep_sleep_in_minutes", "mean"),
    ).reset_index().to_parquet(f"{out_dir}/_cache_daily_deep_sleep.parquet")

    rhr = pd.read_csv(f"{data_dir}/resting_heart_rate.csv")
    results["resting_heart_rate"] = _basic_profile(rhr, ["value"])
    rhr.groupby(["id", "day_in_study"]).agg(resting_hr=("value", "mean")).reset_index().to_parquet(f"{out_dir}/_cache_daily_resting_heart_rate.parquet")

    resp = pd.read_csv(f"{data_dir}/respiratory_rate_summary.csv")
    results["respiratory_rate_summary"] = _basic_profile(resp, ["full_sleep_breathing_rate"])
    resp.groupby(["id", "day_in_study"]).agg(resp_rate=("full_sleep_breathing_rate", "mean")).reset_index().to_parquet(f"{out_dir}/_cache_daily_respiratory_rate.parquet")

    stress = pd.read_csv(f"{data_dir}/stress_score.csv")
    results["stress_score"] = _basic_profile(stress, ["stress_score"])
    stress.groupby(["id", "day_in_study"]).agg(stress_score=("stress_score", "mean")).reset_index().to_parquet(f"{out_dir}/_cache_daily_stress_score.parquet")

    hrv = pd.read_csv(f"{data_dir}/heart_rate_variability_details.csv")
    results["heart_rate_variability_details"] = _basic_profile(hrv, ["rmssd", "low_frequency", "high_frequency"])
    hrv.groupby(["id", "day_in_study"]).agg(
        hrv_rmssd=("rmssd", "mean"), hrv_lf=("low_frequency", "mean"), hrv_hf=("high_frequency", "mean"),
    ).reset_index().to_parquet(f"{out_dir}/_cache_daily_hrv.parquet")

    temp = pd.read_csv(f"{data_dir}/computed_temperature.csv")
    results["computed_temperature"] = _basic_profile(temp, ["nightly_temperature"])
    temp.groupby(["id", "sleep_start_day_in_study"]).agg(nightly_temp=("nightly_temperature", "mean")).reset_index().rename(
        columns={"sleep_start_day_in_study": "day_in_study"}).to_parquet(f"{out_dir}/_cache_daily_computed_temperature.parquet")

    active_min = pd.read_csv(f"{data_dir}/active_minutes.csv")
    results["active_minutes"] = _basic_profile(active_min, ["moderately", "very"])
    active_min.groupby(["id", "day_in_study"]).agg(
        active_min_moderate=("moderately", "sum"), active_min_very=("very", "sum"),
    ).reset_index().to_parquet(f"{out_dir}/_cache_daily_active_minutes.parquet")

    hr_zones = pd.read_csv(f"{data_dir}/time_in_heart_rate_zones.csv")
    results["time_in_heart_rate_zones"] = _basic_profile(hr_zones, ["in_default_zone_2", "in_default_zone_3"])
    hr_zones.groupby(["id", "day_in_study"]).agg(
        hr_zone_cardio_min=("in_default_zone_2", "mean"), hr_zone_peak_min=("in_default_zone_3", "mean"),
    ).reset_index().to_parquet(f"{out_dir}/_cache_daily_hr_zones.parquet")

    azm = pd.read_csv(f"{data_dir}/active_zone_minutes.csv")
    results["active_zone_minutes"] = _basic_profile(azm, ["total_minutes"])
    azm.groupby(["id", "day_in_study"]).agg(azm_total_minutes=("total_minutes", "sum")).reset_index().to_parquet(f"{out_dir}/_cache_daily_azm.parquet")

    # glucose.csv has a real unit-mixing bug: ~4.1% of rows are recorded in
    # mg/dL (range 40-253, median ~115 -- a dead ringer for mg/dL fasting/
    # postprandial glucose) while the rest are in mmol/L (median ~6.1).
    # Converting rather than dropping keeps ~34k otherwise-valid readings.
    glucose = pd.read_csv(f"{data_dir}/glucose.csv")
    glucose["glucose_mmol"] = np.where(
        glucose.glucose_value > GLUCOSE_MGDL_THRESHOLD, glucose.glucose_value / GLUCOSE_MGDL_TO_MMOL, glucose.glucose_value,
    )
    results["glucose"] = _basic_profile(glucose, ["glucose_value"])
    results["glucose"]["unit_mixing_bug"] = {
        "frac_rows_in_mgdl": round(float((glucose.glucose_value > GLUCOSE_MGDL_THRESHOLD).mean()), 4),
        "conversion_factor": GLUCOSE_MGDL_TO_MMOL,
    }
    glucose.groupby(["id", "day_in_study"]).agg(
        glucose_mean=("glucose_mmol", "mean"), glucose_std=("glucose_mmol", "std"),
    ).reset_index().to_parquet(f"{out_dir}/_cache_daily_glucose.parquet")

    with open(f"{out_dir}/stage3_daily_wearables_profile.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    print("[3/10] profiled", len(results), "mid-size daily summary files")
    return results
