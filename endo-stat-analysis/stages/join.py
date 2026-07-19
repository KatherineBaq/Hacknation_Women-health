"""Stage 4: join every per-(id, day_in_study) cache produced by stages 1-3
into one master daily table, keyed off hormones_and_selfreport (the table
that carries cycle phase, hormones, and symptom severity)."""
import json
import os

import pandas as pd

DAILY_CACHE_NAMES = [
    "heart_rate", "calories", "distance", "steps", "wrist_temperature", "estimated_oxygen_variation",
    "sleep", "sleep_score", "resting_heart_rate", "respiratory_rate", "stress_score",
    "hrv", "computed_temperature", "active_minutes", "glucose",
    "hr_zones", "azm", "deep_sleep",
]


def build_master_daily_table(data_dir: str, out_dir: str) -> pd.DataFrame:
    hs = pd.read_parquet(f"{out_dir}/_cache_hs_encoded.parquet")
    master = hs.copy()

    hit_rates = {}
    for name in DAILY_CACHE_NAMES:
        path = f"{out_dir}/_cache_daily_{name}.parquet"
        if not os.path.exists(path):
            continue
        df = pd.read_parquet(path)
        before = set(master.columns)
        master = master.merge(df, on=["id", "day_in_study"], how="left")
        new_cols = [c for c in master.columns if c not in before]
        hit_rates[name] = round(float(master[new_cols[0]].notna().mean()), 3) if new_cols else None

    si = pd.read_csv(f"{data_dir}/subject-info.csv")
    si["age_2024"] = 2024 - si["birth_year"]
    master = master.merge(
        si[["id", "age_2024", "age_of_first_menarche", "ethnicity", "education",
            "sexually_active", "self_report_menstrual_health_literacy"]],
        on="id", how="left",
    )

    master.to_parquet(f"{out_dir}/_cache_master_daily.parquet")
    with open(f"{out_dir}/stage4_join_hit_rates.json", "w") as f:
        json.dump({"master_shape": list(master.shape), "join_hit_rates": hit_rates}, f, indent=2)
    print(f"[4/10] joined master daily table: {master.shape[0]} rows x {master.shape[1]} cols")
    return master
