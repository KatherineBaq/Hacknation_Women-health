"""Stage 1: profile the small metadata/self-report tables and encode symptom
Likert scales to a shared 0-4 ordinal. Cheap enough to load fully in memory."""
import json

import numpy as np
import pandas as pd

from .config import FLOW_MAP, LIKERT_COLS, encode_likert

# demographic_vo2_max.csv contains a repeated placeholder value (Fitbit's
# "no estimate available" sentinel, never NaN-coded) affecting ~35% of rows
# across about half the cohort -- must be filtered before use.
VO2_SENTINEL = 21474.83647


def profile_metadata(data_dir: str, out_dir: str) -> dict:
    si = pd.read_csv(f"{data_dir}/subject-info.csv")
    hw = pd.read_csv(f"{data_dir}/height_and_weight.csv")
    vo2 = pd.read_csv(f"{data_dir}/demographic_vo2_max.csv")
    hs = pd.read_csv(f"{data_dir}/hormones_and_selfreport.csv")

    def bmi(h, w):
        return w / ((h / 100.0) ** 2)
    hw["bmi_2022"] = bmi(hw.height_2022, hw.weight_2022)
    hw["bmi_2024"] = bmi(hw.height_2024, hw.weight_2024)

    vo2_valid = vo2[(vo2.demographic_vo2_max - VO2_SENTINEL).abs() > 1e-3]

    mixed_type_report = {}
    for c in LIKERT_COLS:
        raw_vals = hs[c].dropna().unique().tolist()
        numeric_like = [v for v in raw_vals if str(v).strip().replace(".", "", 1).isdigit()]
        if numeric_like:
            mixed_type_report[c] = {"numeric_like": numeric_like, "text": [v for v in raw_vals if v not in numeric_like]}
        hs[c + "_ord"] = encode_likert(hs[c])
    hs["flow_volume_ord"] = hs.flow_volume.map(lambda v: FLOW_MAP.get(v, np.nan) if pd.notna(v) else np.nan)

    hs.to_parquet(f"{out_dir}/_cache_hs_encoded.parquet")

    report = {
        "subject_info": {
            "n_subjects": len(si),
            "gender_counts": si.gender.value_counts(dropna=False).to_dict(),
            "ethnicity_counts": si.ethnicity.value_counts(dropna=False).to_dict(),
            "education_counts": si.education.value_counts(dropna=False).to_dict(),
            "sexually_active_counts": si.sexually_active.value_counts(dropna=False).to_dict(),
            "menstrual_literacy_counts": si.self_report_menstrual_health_literacy.value_counts(dropna=False).to_dict(),
            "age_of_menarche_mean_sd": [round(si.age_of_first_menarche.mean(), 2), round(si.age_of_first_menarche.std(), 2)],
        },
        "data_quality_flags": {
            "vo2max_sentinel_value": VO2_SENTINEL,
            "vo2max_rows_affected_frac": round(1 - len(vo2_valid) / len(vo2), 3),
            "vo2max_subjects_affected": int(((vo2.demographic_vo2_max - VO2_SENTINEL).abs() < 1e-3).groupby(vo2.id).any().sum()),
            "mixed_type_likert_columns": list(mixed_type_report.keys()),
            "bmi_n_with_any_reading": int((hw.bmi_2022.notna() | hw.bmi_2024.notna()).sum()),
            "readme_documents_employment_income_but_columns_absent": True,
        },
        "hormones_and_selfreport": {
            "n_rows": len(hs), "n_subjects": hs.id.nunique(),
            "missingness": hs.isna().mean().round(3).to_dict(),
            "phase_counts": hs.phase.value_counts(dropna=False).to_dict(),
        },
    }
    with open(f"{out_dir}/stage1_metadata_profile.json", "w") as f:
        json.dump(report, f, indent=2, default=str)
    print("[1/10] profiled metadata & self-report tables:", report["subject_info"]["n_subjects"], "subjects")
    return report
