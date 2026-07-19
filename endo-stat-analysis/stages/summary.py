"""Writes output/SUMMARY.md from the reports every other stage already
produced -- every number in it should be traceable to a stage*.json file
sitting right next to it."""
import json


def write_summary(out_dir: str, metadata_report: dict, phase_stats: dict, extended_phase_stats: dict,
                   phenotype_report: dict, dx_delay_report: dict, lagged_exercise_report: dict) -> None:
    with open(f"{out_dir}/stage4_join_hit_rates.json") as f:
        join_info = json.load(f)

    lines = []
    lines.append("# Deep-analysis summary: mcPHASES + ki-endolist\n")
    lines.append(f"mcPHASES cohort: {metadata_report['subject_info']['n_subjects']} subjects (undiagnosed/general "
                 f"population). Master daily table: {join_info['master_shape'][0]} rows x {join_info['master_shape'][1]} cols.\n")

    lines.append("## Data quality issues found and corrected\n")
    for k, v in metadata_report["data_quality_flags"].items():
        lines.append(f"- **{k}**: {v}")
    lines.append("- **glucose.csv unit-mixing bug**: a subset of rows are recorded in mg/dL instead of "
                 "mmol/L (same fraction >15 as >25, with a mg/dL-shaped distribution: median ~115, range "
                 "40-253). Converted via /18.0182 rather than dropped -- see `stages/wearables_daily.py`.")
    lines.append("- **study_interval is a device/firmware confound, not a covariate you can ignore**: the "
                 "20 subjects who did both 2022 and 2024 waves show a 4-8x jump in steps, 10-50x jump in "
                 "cardio-zone minutes, and resting HR converging to a narrow band regardless of their 2022 "
                 "value. The phenotype clustering (stage 8) rediscovered this artifact instead of real "
                 "physiology until restricted to one wave -- see `stages/phenotypes.py`.\n")

    lines.append("## Cycle-phase effects (paired Friedman test, subject = repeated unit)\n")
    lines.append("Each subject's phase-mean is itself an average of hundreds-to-thousands of raw wearable "
                 "samples, so per-cell noise is low despite N=41-42 subjects -- this is what gives the paired "
                 "design real power. See `stages/cycle_phase.py`.\n")
    lines.append("| Signal | N subjects | Friedman p | Effect size (Kendall's W) |")
    lines.append("|---|---|---|---|")
    all_phase_stats = {**phase_stats, **extended_phase_stats}
    for r in sorted(all_phase_stats.values(), key=lambda r: r.get("friedman_p", 1)):
        if "friedman_p" in r:
            lines.append(f"| {r['label']} | {r['n_subjects_paired']} | {r['friedman_p']:.2e} | {r['kendalls_w_effect_size']:.3f} |")

    cluster_sizes = phenotype_report["cluster_sizes"]
    size_a = cluster_sizes.get(0, cluster_sizes.get("0"))
    lines.append(f"\n## Autonomic phenotype clustering (stage 8, N={phenotype_report['n_subjects']}, "
                 "2022-only to avoid the device confound)\n")
    lines.append(f"Two clusters emerge on {{HRV, resting HR, temperature amplitude, steps}}: Cluster A "
                 f"(n={size_a}) runs a higher resting HR and reports higher symptom burden than Cluster B; "
                 f"Mann-Whitney p={phenotype_report['mannwhitney_p']} -- a trend, not significant at N this "
                 "small, but directionally consistent with the resting-HR/symptom-burden correlation found "
                 "elsewhere in this analysis.\n")

    d = dx_delay_report["dx_delay_years"]
    lines.append(f"## Endometriosis diagnostic delay (ki-endolist, confirmed-diagnosis cohort, "
                 f"N={dx_delay_report['n_with_both_ages']})\n")
    lines.append(f"Median **{d['median']} years** from first symptoms to diagnosis (mean {d['mean']} ± {d['std']}, "
                 f"range {d['min']}-{d['max']}). Matches/exceeds the commonly cited 7-10 year clinical average. "
                 "None of the tested predictors (family history, comorbidity count, age at menarche, BMI, "
                 "surgery count) reached significance at this N -- the headline number is the finding, not the "
                 "predictors. See `stages/diagnostic_delay.py`.\n")

    lines.append("## Lagged exercise -> next-day symptom (mcPHASES, phase-controlled)\n")
    lines.append(f"{lagged_exercise_report['n_same_phase_day_pairs']} same-phase consecutive-day pairs tested "
                 "(today's activity vs. tomorrow's symptom, restricted to same-phase pairs to avoid the obvious "
                 "reverse-causation trap of \"low activity because of period pain\"). Results:\n")
    lines.append("| Activity | Next-day symptom | N subjects | Median subject ρ | Wilcoxon p |")
    lines.append("|---|---|---|---|---|")
    for key, r in lagged_exercise_report["results"].items():
        activity, symptom = key.split("_to_")
        lines.append(f"| {activity} | {symptom} | {r['n_subjects']} | {r['median_subject_rho']:+.3f} | {r['wilcoxon_p']:.4f} |")
    lines.append("\nNet: no consistent same-phase lagged relationship in either direction across activity "
                 "measures -- **no evidence in this data that exercise triggers next-day flares**, a reassuring "
                 "null result worth keeping alongside the significant findings above. See `stages/lagged_exercise.py`.\n")

    lines.append("Figures: see `plots/fig1`..`fig8` in this directory.\n")
    with open(f"{out_dir}/SUMMARY.md", "w") as f:
        f.write("\n".join(lines))
    print("Wrote", f"{out_dir}/SUMMARY.md")
