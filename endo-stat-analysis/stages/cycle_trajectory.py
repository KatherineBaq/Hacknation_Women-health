"""Stage 6: the population-average trajectory across the cycle, aligned to
period onset -- overlaying REAL measured LH/estrogen/PDG next to physiology
and symptoms (fig 5), rather than only the idealized textbook hormone shape
the web app currently shows (`src/lib/cyclePhase.ts`'s `hormoneCurve()` in
the root Vite app's HormoneChart.tsx)."""
import numpy as np
import pandas as pd

MAX_CYCLE_DAY = 32
MIN_DAY_SAMPLE_SIZE = 10  # skip cycle-days with too few pooled person-days to be stable

TRAJECTORY_PANELS = [
    ("lh", "LH (mIU/mL)", "#e67e22"),
    ("estrogen", "Estrogen / E3G (ng/mL)", "#2980b9"),
    ("pdg", "PDG / progesterone metabolite (µg/mL)", "#8e44ad"),
    ("wrist_temperature", "Wrist temp deviation (°C)", "#c0392b"),
    ("hrv_rmssd", "HRV (RMSSD, ms)", "#16a085"),
    ("cramps_ord", "Cramps severity (0-4)", "#7f1d1d"),
]


def _assign_cycle_day(group: pd.DataFrame) -> pd.DataFrame:
    """Day 1 = the first day of each contiguous 'Menstrual' phase run within
    one (id, study_interval) series; every other day gets its offset from
    the most recent onset."""
    group = group.sort_values("day_in_study").reset_index(drop=True)
    is_onset = (group.phase == "Menstrual") & (group.phase.shift(1) != "Menstrual")
    group["cycle_num"] = is_onset.cumsum()
    offsets = []
    for cycle_num, sub in group.groupby("cycle_num"):
        if cycle_num == 0:  # days before the first detected period onset -- no cycle_day defined
            offsets.append(pd.Series(np.nan, index=sub.index))
            continue
        offsets.append(sub.day_in_study - sub.day_in_study.min() + 1)
    group["cycle_day"] = pd.concat(offsets).sort_index()
    return group


def plot_cycle_trajectory_with_hormones(master: pd.DataFrame, plots_dir: str) -> int:
    """Returns the number of cycles identified (for the caller to log/report)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    m = master.sort_values(["id", "study_interval", "day_in_study"]).copy()
    m = m.groupby(["id", "study_interval"], group_keys=False).apply(_assign_cycle_day)
    m = m[(m.cycle_day >= 1) & (m.cycle_day <= MAX_CYCLE_DAY)]
    n_cycles = int(m.groupby("id").cycle_num.nunique().sum())

    panels = [p for p in TRAJECTORY_PANELS if p[0] in m.columns]
    fig, axes = plt.subplots(len(panels), 1, figsize=(10, 3 * len(panels) + 1), sharex=True)
    for ax, (var, label, color) in zip(axes, panels):
        g = m.groupby("cycle_day")[var].agg(["mean", "sem", "count"]).reset_index()
        g = g[g["count"] >= MIN_DAY_SAMPLE_SIZE]
        ax.plot(g.cycle_day, g["mean"], color=color, linewidth=2)
        ax.fill_between(g.cycle_day, g["mean"] - g["sem"], g["mean"] + g["sem"], color=color, alpha=0.25)
        ax.axvspan(1, 5, color="#c0392b", alpha=0.07)  # typical period-length shading
        ax.set_ylabel(label)
        ax.set_title(f"{label}  (N={int(g['count'].sum())} person-days pooled across {n_cycles} cycles)", fontsize=10, loc="left")
    axes[-1].set_xlabel("Day of cycle (Day 1 = first day of period)")
    plt.suptitle("Real measured hormones + physiology + symptoms across the cycle\n(all subjects' cycles pooled and aligned to period onset)", fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(f"{plots_dir}/fig5_cycle_trajectory_with_hormones.png", dpi=150)
    plt.close()

    print(f"[6/10] cycle trajectory + hormone overlay done ({n_cycles} cycles identified)")
    return n_cycles
