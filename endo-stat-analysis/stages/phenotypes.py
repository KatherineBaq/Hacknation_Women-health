"""Stage 8: unsupervised 2-cluster split on subject-level autonomic/thermal/
activity features (fig 7).

Deliberately restricted to study_interval == 2022 only: a first pass using
both waves rediscovered the device/firmware artifact from stage 2 (cluster
membership matched 2024-wave participation almost perfectly, not
physiology) instead of anything biological. Restricting to one wave removes
that confound at the cost of using less data -- worth knowing if you extend
this: don't just add the 2024 rows back in without re-checking that.
"""
import json

import numpy as np
import pandas as pd
from scipy import stats as sstats

FEATURE_COLS = ["hrv_rmssd", "resting_hr", "temp_amplitude", "steps"]
SYMPTOM_COLS = ["cramps_ord", "bloating_ord", "fatigue_ord", "moodswing_ord", "indigestion_ord", "sorebreasts_ord"]
N_CLUSTERS = 2
KMEANS_RESTARTS = 20
RANDOM_SEED = 0  # fixed for reproducibility across reruns


def _build_subject_features(m2022: pd.DataFrame) -> pd.DataFrame:
    feat = m2022.groupby("id").agg(
        hrv_rmssd=("hrv_rmssd", "mean"), resting_hr=("resting_hr", "mean"), steps=("steps", "mean"),
    ).reset_index()

    # temperature amplitude: luteal mean minus follicular mean, per subject --
    # captures the size of each person's biphasic thermal shift.
    temp_by_phase = m2022[m2022.phase.isin(["Luteal", "Follicular"])].groupby(["id", "phase"])["wrist_temperature"].mean().unstack()
    if {"Luteal", "Follicular"}.issubset(temp_by_phase.columns):
        temp_by_phase["temp_amplitude"] = temp_by_phase["Luteal"] - temp_by_phase["Follicular"]
        feat = feat.merge(temp_by_phase[["temp_amplitude"]].reset_index(), on="id", how="left")

    symptom_burden = m2022.groupby("id")[SYMPTOM_COLS].mean().mean(axis=1).rename("symptom_burden")
    return feat.merge(symptom_burden.reset_index(), on="id", how="left")


def _kmeans_2(Xz: np.ndarray, rng: np.random.RandomState) -> np.ndarray:
    """Minimal from-scratch k-means (k=2), multiple random restarts, no
    sklearn dependency needed for a two-cluster split on 4 features."""
    best_inertia, best_labels = None, None
    for _ in range(KMEANS_RESTARTS):
        centers = Xz[rng.choice(len(Xz), N_CLUSTERS, replace=False)].copy()
        for _ in range(100):
            dists = np.linalg.norm(Xz[:, None, :] - centers[None, :, :], axis=2)
            labels = dists.argmin(axis=1)
            new_centers = np.array([Xz[labels == k].mean(axis=0) if (labels == k).any() else centers[k]
                                     for k in range(N_CLUSTERS)])
            if np.allclose(new_centers, centers):
                break
            centers = new_centers
        inertia = ((Xz - centers[labels]) ** 2).sum()
        if best_inertia is None or inertia < best_inertia:
            best_inertia, best_labels = inertia, labels
    return best_labels


def plot_phenotype_clusters(master: pd.DataFrame, out_dir: str, plots_dir: str) -> dict:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    m2022 = master[master.study_interval == 2022]
    feat = _build_subject_features(m2022).dropna(subset=[*FEATURE_COLS, "symptom_burden"])

    X = feat[FEATURE_COLS].values
    Xz = (X - X.mean(axis=0)) / X.std(axis=0)
    rng = np.random.RandomState(RANDOM_SEED)
    feat = feat.copy()
    feat["cluster"] = _kmeans_2(Xz, rng)

    burden_a = feat[feat.cluster == 0].symptom_burden
    burden_b = feat[feat.cluster == 1].symptom_burden
    _, p_value = sstats.mannwhitneyu(burden_a, burden_b)

    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    ax = axes[0]
    colors = ["#c0392b" if c == 0 else "#2980b9" for c in feat.cluster]
    ax.scatter(feat.resting_hr, feat.hrv_rmssd, c=colors, s=60, alpha=0.8)
    ax.set_xlabel("Resting heart rate (bpm)"); ax.set_ylabel("HRV RMSSD (ms)")
    ax.set_title("Two subject phenotypes\n(2022 data only -- no cross-wave device confound)", fontsize=10)
    ax.legend(handles=[Patch(color="#c0392b", label=f"Cluster A (n={(feat.cluster == 0).sum()})"),
                       Patch(color="#2980b9", label=f"Cluster B (n={(feat.cluster == 1).sum()})")])

    ax = axes[1]
    bp = ax.boxplot([burden_a, burden_b], positions=[0, 1], widths=0.5, patch_artist=True, showfliers=False)
    for patch, color in zip(bp["boxes"], ["#c0392b", "#2980b9"]):
        patch.set_facecolor(color); patch.set_alpha(0.6)
    for i, burden in enumerate([burden_a, burden_b]):
        ax.scatter(rng.normal(i, 0.05, len(burden)), burden, color="gray", alpha=0.6, zorder=3, s=20)
    ax.set_xticks([0, 1]); ax.set_xticklabels([f"Cluster A\n(n={len(burden_a)})", f"Cluster B\n(n={len(burden_b)})"])
    ax.set_ylabel("Symptom burden composite (0-4 scale)")
    ax.set_title(f"Mann-Whitney p={p_value:.3f}", fontsize=10)
    plt.suptitle("Autonomic phenotype vs. symptom burden -- suggestive, not conclusive at this N", fontsize=12, fontweight="bold")
    plt.tight_layout(); plt.savefig(f"{plots_dir}/fig7_phenotype_clusters.png", dpi=150); plt.close()

    report = {
        "n_subjects": len(feat), "mannwhitney_p": round(float(p_value), 4),
        "cluster_means": feat.groupby("cluster")[[*FEATURE_COLS, "symptom_burden"]].mean().round(2).to_dict(orient="index"),
        "cluster_sizes": feat.groupby("cluster").size().to_dict(),
    }
    with open(f"{out_dir}/stage8_phenotype_clusters.json", "w") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"[8/10] phenotype clustering done (N={len(feat)}, Mann-Whitney p={p_value:.3f})")
    return report
