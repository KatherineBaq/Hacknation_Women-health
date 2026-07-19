"""Stage 2: profile the six multi-hundred-MB-to-2GB per-timestamp Fitbit
files (heart_rate.csv alone is ~2GB / 63M rows) without ever loading a full
file into memory. Only small per-subject/per-day dicts and a bounded random
subsample are held at any time, so peak memory stays flat regardless of the
file's total row count -- this is the one part of the pipeline that has to
be careful about resource use on a shared/quota-limited system.
"""
import json

import numpy as np
import pandas as pd

from .config import CHUNKSIZE, PER_CHUNK_SAMPLE, RESERVOIR_CAP

# (filename, value column to aggregate, aggregation for the daily join, extra columns to null-profile)
BIG_FILES = [
    ("heart_rate.csv", "bpm", "mean", ["confidence"]),
    ("calories.csv", "calories", "sum", []),
    ("distance.csv", "distance", "sum", []),
    ("steps.csv", "steps", "sum", []),
    ("wrist_temperature.csv", "temperature_diff_from_baseline", "mean", []),
    ("estimated_oxygen_variation.csv", "infrared_to_red_signal_ratio", "mean", []),
]


def _stream_profile_one(data_dir: str, fname: str, value_col: str, agg: str, extra_cols: list) -> tuple[dict, pd.DataFrame]:
    path = f"{data_dir}/{fname}"
    n_rows, n_null = 0, {}
    v_sum = v_sumsq = 0.0
    v_n = 0
    v_min, v_max = np.inf, -np.inf
    interval_counts = {}
    day_agg = {}  # (id, day_in_study) -> [sum, count], for the daily-aggregate join
    subj_days, subj_minmax = {}, {}  # (id, study_interval) -> coverage bookkeeping
    reservoir = []  # small per-chunk random subsamples, for approximate percentiles

    usecols = ["id", "study_interval", "day_in_study", value_col] + extra_cols
    for chunk in pd.read_csv(path, usecols=usecols, chunksize=CHUNKSIZE):
        n_rows += len(chunk)
        for col in [value_col] + extra_cols:
            n_null[col] = n_null.get(col, 0) + chunk[col].isna().sum()
        for k, v in chunk["study_interval"].value_counts().items():
            interval_counts[str(k)] = interval_counts.get(str(k), 0) + int(v)

        vals = chunk[value_col].dropna().values.astype(float)
        if len(vals):
            v_sum += vals.sum(); v_sumsq += (vals ** 2).sum(); v_n += len(vals)
            v_min = min(v_min, vals.min()); v_max = max(v_max, vals.max())
            k = min(PER_CHUNK_SAMPLE, len(vals))
            idx = np.random.choice(len(vals), size=k, replace=False)
            reservoir.append(vals[idx])

        g = chunk.dropna(subset=[value_col]).groupby(["id", "day_in_study"])[value_col].agg(["sum", "count"])
        for (i, d), row in g.iterrows():
            key = (int(i), int(d))
            day_agg.setdefault(key, [0.0, 0])
            day_agg[key][0] += row["sum"]; day_agg[key][1] += row["count"]

        # coverage bookkeeping is keyed by (id, study_interval), not just id:
        # day_in_study is NOT reset between the 2022 and 2024 waves for
        # repeat participants (~900+ day gap between them), so a plain
        # per-id span would make coverage look artificially terrible for
        # anyone who did both waves.
        for (i, interval), sub in chunk.groupby(["id", "study_interval"]):
            key = (int(i), str(interval))
            dmin, dmax, cnt = sub.day_in_study.min(), sub.day_in_study.max(), len(sub)
            subj_minmax.setdefault(key, [dmin, dmax, 0])
            subj_minmax[key][0] = min(subj_minmax[key][0], dmin)
            subj_minmax[key][1] = max(subj_minmax[key][1], dmax)
            subj_minmax[key][2] += cnt
            subj_days.setdefault(key, set()).update(sub.day_in_study.unique().tolist())

    mean = v_sum / v_n if v_n else None
    var = (v_sumsq / v_n - mean ** 2) if v_n else None
    std = var ** 0.5 if (var is not None and var > 0) else (0.0 if var == 0 else None)

    reservoir_arr = np.concatenate(reservoir) if reservoir else np.array([])
    if len(reservoir_arr) > RESERVOIR_CAP:
        reservoir_arr = np.random.choice(reservoir_arr, size=RESERVOIR_CAP, replace=False)
    pct = {f"p{p}": round(float(np.percentile(reservoir_arr, p)), 4) for p in [1, 5, 25, 50, 75, 95, 99]} if len(reservoir_arr) else {}

    adherence = {}
    for key, (dmin, dmax, cnt) in subj_minmax.items():
        i, interval = key
        span = dmax - dmin + 1
        nd = len(subj_days.get(key, []))
        adherence[f"{i}_{interval}"] = {"span_days": int(span), "n_rows": int(cnt),
                                         "distinct_days_with_data": nd,
                                         "day_coverage_frac": round(nd / span, 3) if span > 0 else None}

    daily_rows = [(i, d, (s / c if agg == "mean" else s)) for (i, d), (s, c) in day_agg.items()]
    daily_df = pd.DataFrame(daily_rows, columns=["id", "day_in_study", fname.replace(".csv", "")])

    result = {
        "file": fname, "n_rows": n_rows,
        "n_subjects": len(set(i for i, _ in subj_minmax.keys())),
        "study_interval_counts": interval_counts,
        "missingness_frac": {c: round(n_null.get(c, 0) / n_rows, 4) for c in [value_col] + extra_cols},
        "value_stats": {"n": v_n, "mean": round(mean, 4) if mean is not None else None,
                        "std": round(std, 4) if std is not None else None,
                        "min": round(float(v_min), 4) if np.isfinite(v_min) else None,
                        "max": round(float(v_max), 4) if np.isfinite(v_max) else None,
                        "percentiles_approx": pct},
        "subject_adherence": adherence,
    }
    return result, daily_df


def profile_large_wearable_files(data_dir: str, out_dir: str) -> dict:
    all_results = {}
    for fname, vcol, agg, extra in BIG_FILES:
        res, daily_df = _stream_profile_one(data_dir, fname, vcol, agg, extra)
        all_results[fname] = res
        daily_df.to_parquet(f"{out_dir}/_cache_daily_{fname.replace('.csv', '')}.parquet")
        print(f"    {fname}: {res['n_rows']:,} rows, {res['n_subjects']} subjects")
    with open(f"{out_dir}/stage2_large_wearables_profile.json", "w") as f:
        json.dump(all_results, f, indent=2, default=str)
    print("[2/10] streamed 6 large Fitbit files (memory-flat chunked read)")
    return all_results
