#!/usr/bin/env python3
"""
mcPHASES + ki-endolist deep-analysis pipeline (single deliverable).

Ten stages, run in order (see stages/ for one module per stage): profile
every raw CSV -- streaming/chunked for the multi-GB Fitbit timestamp files
so memory stays flat regardless of file size -- join everything into one
daily table, run paired repeated-measures stats across menstrual-cycle
phases, cluster subjects into physiological phenotypes, pull in the
ki-endolist diagnosed-patient cohort for diagnostic-delay stats, and render
the figure set + a markdown summary.

Usage:
    python3 run.py [--data-dir PATH] [--ki-dir PATH] [--out-dir PATH]

Env vars (used if flags omitted):
    MCPHASES_DIR      path to the mcPHASES CSV folder
    KI_ENDOLIST_DIR   path to the ki-endolist CSV folder
    ANALYSIS_OUT      output directory (default: ./output next to this file)

Requires: pandas, numpy, scipy, matplotlib. On some HPC conda distributions
matplotlib needs a newer libstdc++ than the one on the default loader path:
    export LD_LIBRARY_PATH=$(python3 -c "import sys;print(sys.prefix)")/lib:$LD_LIBRARY_PATH
Set OPENBLAS_NUM_THREADS=1 / OMP_NUM_THREADS=1 beforehand on shared/quota-limited
systems -- scipy's BLAS backend otherwise tries to spawn one thread per core,
which can exceed a cgroup's process-count limit.
"""
import argparse
import os
import warnings

from stages.config import DEFAULT_DATA_DIR, DEFAULT_KI_DIR, DEFAULT_OUT_DIR, PLOTS_DIRNAME
from stages.cycle_phase import core_phase_analysis, extended_phase_analysis
from stages.cycle_trajectory import plot_cycle_trajectory_with_hormones
from stages.diagnostic_delay import plot_diagnostic_delay
from stages.join import build_master_daily_table
from stages.lagged_exercise import analyze_lagged_exercise_effect
from stages.metadata import profile_metadata
from stages.phenotypes import plot_phenotype_clusters
from stages.summary import write_summary
from stages.wearables_daily import profile_daily_wearable_files
from stages.wearables_streaming import profile_large_wearable_files

warnings.filterwarnings("ignore")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", default=os.environ.get("MCPHASES_DIR", DEFAULT_DATA_DIR))
    ap.add_argument("--ki-dir", default=os.environ.get("KI_ENDOLIST_DIR", DEFAULT_KI_DIR))
    ap.add_argument("--out-dir", default=os.environ.get("ANALYSIS_OUT", DEFAULT_OUT_DIR))
    args = ap.parse_args()

    plots_dir = os.path.join(args.out_dir, PLOTS_DIRNAME)
    os.makedirs(plots_dir, exist_ok=True)

    metadata_report = profile_metadata(args.data_dir, args.out_dir)
    profile_large_wearable_files(args.data_dir, args.out_dir)
    profile_daily_wearable_files(args.data_dir, args.out_dir)
    master = build_master_daily_table(args.data_dir, args.out_dir)

    phase_stats = core_phase_analysis(master, args.out_dir, plots_dir)
    plot_cycle_trajectory_with_hormones(master, plots_dir)
    extended_phase_stats = extended_phase_analysis(master, args.out_dir, plots_dir)
    phenotype_report = plot_phenotype_clusters(master, args.out_dir, plots_dir)
    dx_delay_report = plot_diagnostic_delay(args.ki_dir, args.out_dir, plots_dir)
    lagged_exercise_report = analyze_lagged_exercise_effect(master, args.out_dir)

    write_summary(args.out_dir, metadata_report, phase_stats, extended_phase_stats,
                  phenotype_report, dx_delay_report, lagged_exercise_report)
    print("\nDone. Output in:", args.out_dir)


if __name__ == "__main__":
    main()
