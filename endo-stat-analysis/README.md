# mcPHASES + ki-endolist deep-analysis pipeline

A reproducible analysis of two datasets under `../model/`: mcPHASES (42
undiagnosed subjects, wearables + hormones + daily symptom self-report) and
ki-endolist (34 confirmed-endometriosis patients, onboarding + daily
symptom diaries). One command runs everything end to end and regenerates
every figure, stats file, and the summary write-up from the raw CSVs.

## Layout

```
endo-stat-analysis/
  run.py            <- entrypoint: run this
  stages/           <- one module per pipeline stage (read top-to-bottom in run.py)
  WEBSITE_COPY.md   <- hand-authored, public-facing narrative (not pipeline output --
                       see the note below before editing)
  output/           <- generated; not committed except via the .gitignore exception below
    SUMMARY.md      <- the technical write-up, every number traceable to a stage*.json next to it
    stage*.json     <- full stats detail behind the summary
    plots/fig1..8.png
```

`SUMMARY.md` (technical, generated) and `WEBSITE_COPY.md` (narrative, hand-authored)
are deliberately separate documents for two different audiences -- don't merge them.
If you rerun the pipeline and numbers in `SUMMARY.md` change, diff `WEBSITE_COPY.md`
against the new numbers before publishing it anywhere; it won't update itself.

## Run it

```bash
pip install -r requirements.txt   # pandas, numpy, scipy, matplotlib

# on shared HPC systems: keep BLAS single-threaded (avoids hitting a
# cgroup's process-count limit) and point at a newer libstdc++ if the
# default one on the loader path is too old for matplotlib:
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$(python3 -c 'import sys;print(sys.prefix)')/lib:$LD_LIBRARY_PATH"

python3 run.py
```

By default it looks for the mcPHASES CSVs at
`../model/mcphases-a-dataset-of-...-1.0.0` and the ki-endolist CSVs at
`../model/ki-endolist-...-1.0.0` (both relative to this file), and writes
everything to `./output`. Override with `--data-dir` / `--ki-dir` / `--out-dir`,
or the `MCPHASES_DIR` / `KI_ENDOLIST_DIR` / `ANALYSIS_OUT` env vars.

Runtime is ~1-2 minutes, dominated by one streaming pass over the ~2GB
`heart_rate.csv` (63M rows) -- `stages/wearables_streaming.py` holds only
small per-subject/per-day aggregate dicts in memory, not the raw file, so
memory stays flat regardless of file size.

## The 10 stages (`stages/`, called in order by `run.py`)

| # | Module | What it does |
|---|---|---|
| 1 | `metadata.py` | Profiles subject-info/height-weight/VO2max/hormones+selfreport; encodes symptom Likert scales to 0-4 ordinals |
| 2 | `wearables_streaming.py` | Streams the 6 large (96MB-2GB) per-timestamp Fitbit files in chunks |
| 3 | `wearables_daily.py` | Loads the 11 mid-size (<55MB) daily-summary files fully |
| 4 | `join.py` | Joins every daily cache into one master table keyed on (id, day_in_study) |
| 5 | `cycle_phase.py` (`core_phase_analysis`) | Paired Friedman tests: temperature/autonomic/symptom/hormone signals by cycle phase -- figs 1-4 |
| 6 | `cycle_trajectory.py` | Population cycle-day trajectory with real measured hormones overlaid -- fig 5 |
| 7 | `cycle_phase.py` (`extended_phase_analysis`) | Glucose/activity-pacing/sleep-architecture by phase -- fig 6 |
| 8 | `phenotypes.py` | Unsupervised 2-cluster split on subject-level autonomic features -- fig 7 |
| 9 | `diagnostic_delay.py` | Endometriosis diagnostic delay from ki-endolist -- fig 8 |
| 10 | `lagged_exercise.py` | Does today's activity predict tomorrow's symptoms? (phase-controlled) |

`summary.py` then writes `output/SUMMARY.md` from the reports the stages above returned.

## Method notes worth knowing before reusing this

- **Cycle-phase comparisons use a paired design** (Friedman test, subject as
  the repeated unit) rather than pooling all days independently -- pooling
  would pseudo-replicate within-subject observations and inflate apparent
  significance. Each subject's phase-mean is itself computed from hundreds
  to thousands of raw wearable samples, so per-cell noise is low despite
  N=41-42. See `stages/cycle_phase.py`.
- **`study_interval` is a confound, not a covariate you can ignore.** The 20
  subjects who did both 2022 and 2024 waves show a 4-8x jump in steps, a
  10-50x jump in cardio-zone minutes, and resting HR converging to a narrow
  band regardless of their 2022 value -- almost certainly a device/firmware
  change between waves, not real physiology. `stages/phenotypes.py`
  discovered this the hard way (an early clustering attempt just
  rediscovered wave membership) and now restricts to 2022-only data.
- `demographic_vo2_max.csv` has a sentinel placeholder value (21474.83647)
  in ~35% of rows -- filtered out in stage 1.
- `glucose.csv` mixes units: ~4% of readings are in mg/dL, the rest in
  mmol/L -- converted (not dropped) in stage 3, see `stages/wearables_daily.py`.
- Figure 5's hormone overlay is directly comparable to the *idealized*
  textbook hormone curve the web app's `HormoneChart.tsx` shows
  (`src/lib/cyclePhase.ts`'s `hormoneCurve()`) -- this is real cohort data
  confirming that idealized shape, not a replacement for it. Still an N=42
  wearable cohort, not a validated clinical reference range.
- The ki-endolist diagnostic-delay predictors (family history, comorbidity
  count, age at menarche, BMI, surgery count) all came back non-significant
  at N=27 -- that's an underpowered-sample result, not evidence of no
  effect. The delay number itself (median 10.5 years) is the finding.
