"""Stages 5 & 7: paired repeated-measures tests across the 4 cycle phases.

Design note: each subject's phase-mean is itself computed from hundreds to
thousands of raw wearable samples, so per-cell noise is low despite N=41-42
subjects -- comparing subjects against themselves across phases (Friedman
test) is what gives this design real statistical power, as opposed to
pooling all days as if they were independent (which would pseudo-replicate
within-subject observations and inflate significance).
"""
import json

import numpy as np
import pandas as pd
from scipy import stats as sstats

from .config import PHASE_COLORS, PHASE_ORDER

CORE_PHYSIO_VARS = {
    "wrist_temperature": "Wrist temp deviation (°C from baseline)",
    "nightly_temp": "Nightly skin temp (°C)",
    "resting_hr": "Resting heart rate (bpm)",
    "hrv_rmssd": "HRV (RMSSD, ms)",
    "resp_rate": "Respiratory rate (breaths/min)",
    "sleep_efficiency": "Sleep efficiency (%)",
    "heart_rate": "Heart rate (bpm)",
}
SYMPTOM_VARS = {
    "cramps_ord": "Cramps", "bloating_ord": "Bloating", "moodswing_ord": "Mood swings",
    "fatigue_ord": "Fatigue", "flow_volume_ord": "Flow volume",
    "sorebreasts_ord": "Breast tenderness", "indigestion_ord": "Indigestion",
}
HORMONE_VARS = {"lh": "LH (mIU/mL)", "estrogen": "Estrogen (E3G, ng/mL)", "pdg": "PDG / progesterone metabolite (µg/mL)"}

# stage 7's extended set: metabolic/sleep-architecture/activity-pacing
# signals not part of the core set above.
EXTENDED_VARS = {
    "glucose_mean": "Glucose mean (mmol/L)",
    "azm_total_minutes": "Active Zone Minutes (total/day)",
    "deep_sleep_min": "Deep sleep (min)",
}

MIN_PAIRED_SUBJECTS = 8
POSTHOC_PAIRS = [("Menstrual", "Follicular"), ("Menstrual", "Luteal"), ("Menstrual", "Fertility"),
                 ("Follicular", "Luteal"), ("Follicular", "Fertility"), ("Luteal", "Fertility")]


def _friedman_by_phase(subj_phase: pd.DataFrame, var: str, label: str, with_posthoc: bool = False) -> tuple[dict, pd.DataFrame | None]:
    """One variable's paired Friedman test across the 4 phases, subject = repeated unit.
    Always returns (result, wide) -- wide is None when there weren't enough
    paired subjects to run the test, so callers don't need two code paths."""
    wide = subj_phase.pivot(index="id", columns="phase", values=var).dropna(subset=PHASE_ORDER)
    n = len(wide)
    if n < MIN_PAIRED_SUBJECTS:
        return {"label": label, "n_subjects_paired": n, "note": "too few paired subjects"}, None

    chi2, p = sstats.friedmanchisquare(*[wide[ph].values for ph in PHASE_ORDER])
    result = {
        "label": label, "n_subjects_paired": n,
        "friedman_chi2": round(float(chi2), 2), "friedman_p": float(p),
        "kendalls_w_effect_size": round(float(chi2 / (n * (len(PHASE_ORDER) - 1))), 3),
        "phase_means": {ph: round(float(wide[ph].mean()), 3) for ph in PHASE_ORDER},
        "phase_sems": {ph: round(float(wide[ph].std(ddof=1) / np.sqrt(n)), 4) for ph in PHASE_ORDER},
    }
    if with_posthoc:
        posthoc = {}
        for a, b in POSTHOC_PAIRS:
            try:
                _, pw = sstats.wilcoxon(wide[a], wide[b])
                posthoc[f"{a}_vs_{b}"] = {"p_raw": round(pw, 5), "p_bonf": round(min(pw * 6, 1.0), 5)}
            except ValueError:
                posthoc[f"{a}_vs_{b}"] = None  # e.g. all-identical differences
        result["posthoc_wilcoxon"] = posthoc
    return result, wide


def _paired_panel(ax, wide: pd.DataFrame, stats_result: dict):
    """One subplot: gray subject trajectories + phase boxplots on top."""
    for _, row in wide.iterrows():
        ax.plot(range(4), [row[ph] for ph in PHASE_ORDER], color="gray", alpha=0.25, linewidth=1, zorder=1)
    bp = ax.boxplot([wide[ph] for ph in PHASE_ORDER], positions=range(4), widths=0.5,
                     patch_artist=True, showfliers=False, zorder=2)
    for patch, ph in zip(bp["boxes"], PHASE_ORDER):
        patch.set_facecolor(PHASE_COLORS[ph]); patch.set_alpha(0.6)
    ax.set_xticks(range(4)); ax.set_xticklabels(PHASE_ORDER, rotation=15)
    ax.set_title(f"{stats_result['label']}\nFriedman p={stats_result['friedman_p']:.1e}, N={stats_result['n_subjects_paired']} subjects", fontsize=10)
    ax.set_ylabel(stats_result["label"])


def core_phase_analysis(master: pd.DataFrame, out_dir: str, plots_dir: str) -> dict:
    """Stage 5: temperature, autonomic, symptom, and hormone variables by
    phase -- figs 1-4."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    m = master[master.phase.isin(PHASE_ORDER)]
    all_vars = {**CORE_PHYSIO_VARS, **SYMPTOM_VARS, **HORMONE_VARS}
    all_vars = {k: v for k, v in all_vars.items() if k in m.columns}
    subj_phase = m.groupby(["id", "phase"])[list(all_vars.keys())].mean().reset_index()

    stats_report, wide_by_var = {}, {}
    for var, label in all_vars.items():
        stats_report[var], wide_by_var[var] = _friedman_by_phase(subj_phase, var, label, with_posthoc=True)
    with open(f"{out_dir}/stage5_cycle_phase_stats.json", "w") as f:
        json.dump(stats_report, f, indent=2, default=str)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for ax, var in zip(axes, ["wrist_temperature", "nightly_temp"]):
        _paired_panel(ax, wide_by_var[var], stats_report[var])
    plt.suptitle("Skin temperature rises across the menstrual cycle (progesterone thermogenic effect)", fontsize=12, fontweight="bold")
    plt.tight_layout(); plt.savefig(f"{plots_dir}/fig1_temperature_by_phase.png", dpi=150); plt.close()

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for ax, var in zip(axes, ["resting_hr", "hrv_rmssd"]):
        _paired_panel(ax, wide_by_var[var], stats_report[var])
    plt.suptitle("Autonomic nervous system shifts across the cycle: HR flat / HRV down in luteal phase", fontsize=12, fontweight="bold")
    plt.tight_layout(); plt.savefig(f"{plots_dir}/fig2_autonomic_by_phase.png", dpi=150); plt.close()

    fig, axes = plt.subplots(2, 3, figsize=(15, 9)); axes = axes.flatten()
    for ax, var in zip(axes, ["cramps_ord", "bloating_ord", "moodswing_ord", "fatigue_ord", "flow_volume_ord", "sorebreasts_ord"]):
        r = stats_report[var]
        means = [r["phase_means"][ph] for ph in PHASE_ORDER]
        sems = [r["phase_sems"][ph] for ph in PHASE_ORDER]
        ax.bar(range(4), means, yerr=sems, color=[PHASE_COLORS[ph] for ph in PHASE_ORDER], alpha=0.75, capsize=4)
        ax.set_xticks(range(4)); ax.set_xticklabels(PHASE_ORDER, rotation=15)
        ax.set_title(f"{r['label']}\np={r['friedman_p']:.1e}, N={r['n_subjects_paired']}", fontsize=10)
    plt.suptitle("Self-reported symptom severity peaks in the menstrual phase", fontsize=13, fontweight="bold")
    plt.tight_layout(); plt.savefig(f"{plots_dir}/fig3_symptoms_by_phase.png", dpi=150); plt.close()

    _correlation_heatmap(m, plots_dir)

    print("[5/10] cycle-phase Friedman stats + figs 1-4 done")
    return stats_report


def _correlation_heatmap(m: pd.DataFrame, plots_dir: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    phys_cols = [c for c in CORE_PHYSIO_VARS if c in m.columns]
    symp_cols = [c for c in SYMPTOM_VARS if c in m.columns]
    corr_mat = pd.DataFrame(index=phys_cols, columns=symp_cols, dtype=float)
    for pc in phys_cols:
        for sc in symp_cols:
            sub = m[[pc, sc]].dropna()
            if len(sub) > 50:
                r, _ = sstats.spearmanr(sub[pc], sub[sc])
                corr_mat.loc[pc, sc] = r

    fig, ax = plt.subplots(figsize=(9, 7))
    im = ax.imshow(corr_mat.values.astype(float), cmap="RdBu_r", vmin=-0.3, vmax=0.3, aspect="auto")
    ax.set_xticks(range(len(symp_cols))); ax.set_xticklabels([SYMPTOM_VARS[c] for c in symp_cols], rotation=45, ha="right")
    ax.set_yticks(range(len(phys_cols))); ax.set_yticklabels([CORE_PHYSIO_VARS[c] for c in phys_cols])
    for i in range(len(phys_cols)):
        for j in range(len(symp_cols)):
            v = corr_mat.values[i, j]
            if not np.isnan(v):
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8, color="white" if abs(v) > 0.18 else "black")
    plt.colorbar(im, label="Spearman r (day-level)")
    ax.set_title("Physiological signal vs. self-reported symptom severity\n(day-level, N≈2,600–3,300 paired days per cell)", fontsize=11, fontweight="bold")
    plt.tight_layout(); plt.savefig(f"{plots_dir}/fig4_correlation_heatmap.png", dpi=150); plt.close()


def extended_phase_analysis(master: pd.DataFrame, out_dir: str, plots_dir: str) -> dict:
    """Stage 7: glucose/sleep-architecture/activity-pacing variables -- fig 6."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    m = master[master.phase.isin(PHASE_ORDER)]
    extended_vars = {k: v for k, v in EXTENDED_VARS.items() if k in m.columns}
    subj_phase = m.groupby(["id", "phase"])[list(extended_vars.keys())].mean().reset_index()

    stats_report = {}
    fig, axes = plt.subplots(1, len(extended_vars), figsize=(5 * len(extended_vars), 5))
    axes = np.atleast_1d(axes)
    for ax, (var, label) in zip(axes, extended_vars.items()):
        result, wide = _friedman_by_phase(subj_phase, var, label)
        stats_report[var] = result
        _paired_panel(ax, wide, result)
    plt.suptitle("Metabolic & activity signals across the cycle", fontsize=12, fontweight="bold")
    plt.tight_layout(); plt.savefig(f"{plots_dir}/fig6_glucose_activity_sleep_by_phase.png", dpi=150); plt.close()

    with open(f"{out_dir}/stage7_extended_phase_stats.json", "w") as f:
        json.dump(stats_report, f, indent=2, default=str)
    print("[7/10] extended (glucose/activity/sleep) phase analysis done")
    return stats_report
