"""Stage 10: does today's activity predict tomorrow's symptom severity?

Restricted to consecutive-day pairs that stay within the same cycle phase,
to avoid the obvious reverse-causation trap: activity naturally drops during
the menstrual phase *because* of cramps, which would otherwise look like
"low activity causes high pain" in a same-phase-blind lag analysis.

One Spearman correlation per subject (not one over all pooled days), then a
one-sample Wilcoxon test on that distribution of per-subject correlations
across subjects -- the repeated-measures-safe way to ask "is there a
consistent effect across people," as opposed to pooling all day-pairs
independently and pseudo-replicating within-subject observations.
"""
import json

import numpy as np
import pandas as pd
from scipy import stats as sstats

ACTIVITY_COLS = ["active_min_very", "steps", "calories"]
NEXT_DAY_SYMPTOM_COLS = ["cramps_ord", "fatigue_ord", "moodswing_ord"]
MIN_PAIRS_PER_SUBJECT = 8
MIN_SUBJECTS_FOR_TEST = 10


def _same_phase_next_day_pairs(master: pd.DataFrame) -> pd.DataFrame:
    m = master.sort_values(["id", "study_interval", "day_in_study"]).copy()
    grouped = m.groupby(["id", "study_interval"])
    for col in NEXT_DAY_SYMPTOM_COLS:
        m[f"next_{col}"] = grouped[col].shift(-1)
    m["next_phase"] = grouped["phase"].shift(-1)
    m["next_day"] = grouped["day_in_study"].shift(-1)
    return m[(m.next_day == m.day_in_study + 1) & (m.phase == m.next_phase)]


def analyze_lagged_exercise_effect(master: pd.DataFrame, out_dir: str) -> dict:
    pairs = _same_phase_next_day_pairs(master)
    report = {"n_same_phase_day_pairs": int(len(pairs)), "results": {}}

    for activity_col in ACTIVITY_COLS:
        for symptom_col in NEXT_DAY_SYMPTOM_COLS:
            next_col = f"next_{symptom_col}"
            per_subject_rho = []
            for _, subject_days in pairs.groupby("id"):
                sub = subject_days[[activity_col, next_col]].dropna()
                if len(sub) < MIN_PAIRS_PER_SUBJECT or sub[activity_col].nunique() < 2:
                    continue
                r, _ = sstats.spearmanr(sub[activity_col], sub[next_col])
                if not np.isnan(r):
                    per_subject_rho.append(r)
            if len(per_subject_rho) < MIN_SUBJECTS_FOR_TEST:
                continue
            _, p_value = sstats.wilcoxon(per_subject_rho)
            report["results"][f"{activity_col}_to_{symptom_col}"] = {
                "n_subjects": len(per_subject_rho),
                "median_subject_rho": round(float(np.median(per_subject_rho)), 3),
                "wilcoxon_p": round(float(p_value), 4),
            }

    with open(f"{out_dir}/stage10_lagged_exercise.json", "w") as f:
        json.dump(report, f, indent=2, default=str)
    n_significant = sum(1 for r in report["results"].values() if r["wilcoxon_p"] < 0.05)
    print(f"[10/10] lagged exercise -> next-day symptom done ({n_significant}/{len(report['results'])} pairs nominally significant)")
    return report
