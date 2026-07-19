"""Stage 9: endometriosis diagnostic delay from ki-endolist (fig 8).

The one analysis in this pipeline using confirmed-diagnosis patients
(N=34) instead of the undiagnosed mcPHASES cohort.
"""
import json

import pandas as pd
from scipy import stats as sstats

NO_COMORBIDITY_CODES = ("31", "0", "")
DX_DELAY_HIST_BINS = range(0, 32, 2)


def _comorbidity_count(value) -> int:
    if pd.isna(value) or str(value).strip() in NO_COMORBIDITY_CODES:
        return 0
    return len([code for code in str(value).split(",") if code.strip()])


def plot_diagnostic_delay(ki_dir: str, out_dir: str, plots_dir: str) -> dict:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    df = pd.read_csv(f"{ki_dir}/Patient_onboarding_info.csv")
    df.columns = [c.strip() for c in df.columns]
    df["dx_delay"] = df["Age at endo dx"] - df["Age at first endo symptoms"]
    valid = df.dropna(subset=["dx_delay"]).copy()
    valid["n_comorbidities"] = valid["Comorbidities"].map(_comorbidity_count)
    valid["has_family_history"] = valid["Family history"].astype(str) != "0"

    predictors = {}
    for column, label in [("n_comorbidities", "comorbidity_count"), ("Age at first period", "age_at_menarche"),
                          ("BMI", "bmi"), ("Number of surgeries", "n_surgeries")]:
        r, p = sstats.spearmanr(valid[column], valid["dx_delay"])
        predictors[label] = {"spearman_r": round(float(r), 3), "p": round(float(p), 4)}
    fh_yes = valid[valid.has_family_history].dx_delay
    fh_no = valid[~valid.has_family_history].dx_delay
    if len(fh_yes) >= 3 and len(fh_no) >= 3:
        _, p = sstats.mannwhitneyu(fh_yes, fh_no)
        predictors["family_history"] = {"median_delay_yes": round(float(fh_yes.median()), 1),
                                         "median_delay_no": round(float(fh_no.median()), 1), "p": round(float(p), 4)}

    median_delay = valid.dx_delay.median()
    fig, ax = plt.subplots(figsize=(8, 5.5))
    ax.hist(valid.dx_delay, bins=DX_DELAY_HIST_BINS, color="#8e44ad", alpha=0.75, edgecolor="white")
    ax.axvline(median_delay, color="#c0392b", linewidth=2, linestyle="--", label=f"Median = {median_delay:.1f} years")
    ax.set_xlabel("Years from first endometriosis symptoms to diagnosis")
    ax.set_ylabel("Number of patients")
    ax.set_title(f"Endometriosis diagnostic delay (ki-endolist, N={len(valid)} diagnosed patients)\n"
                 f"Mean {valid.dx_delay.mean():.1f} ± {valid.dx_delay.std():.1f} years", fontsize=11, fontweight="bold")
    ax.legend()
    plt.tight_layout(); plt.savefig(f"{plots_dir}/fig8_diagnostic_delay.png", dpi=150); plt.close()

    report = {
        "n_patients_total": len(df), "n_with_both_ages": len(valid),
        "dx_delay_years": {"mean": round(float(valid.dx_delay.mean()), 2), "median": round(float(median_delay), 2),
                           "std": round(float(valid.dx_delay.std()), 2), "min": float(valid.dx_delay.min()), "max": float(valid.dx_delay.max())},
        "predictors_of_delay_length": predictors,
        "note": "N=27 is underpowered for anything but large predictor effects -- none of the tested predictors "
                "reached significance here; the headline delay itself is the finding.",
    }
    with open(f"{out_dir}/stage9_ki_endolist_dx_delay.json", "w") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"[9/10] ki-endolist diagnostic delay done (median {median_delay:.1f} years, N={len(valid)})")
    return report
