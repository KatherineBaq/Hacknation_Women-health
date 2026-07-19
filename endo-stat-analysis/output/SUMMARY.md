# Deep-analysis summary: mcPHASES + ki-endolist

mcPHASES cohort: 42 subjects (undiagnosed/general population). Master daily table: 5659 rows x 68 cols.

## Data quality issues found and corrected

- **vo2max_sentinel_value**: 21474.83647
- **vo2max_rows_affected_frac**: 0.355
- **vo2max_subjects_affected**: 20
- **mixed_type_likert_columns**: ['headaches', 'stress']
- **bmi_n_with_any_reading**: 24
- **readme_documents_employment_income_but_columns_absent**: True
- **glucose.csv unit-mixing bug**: a subset of rows are recorded in mg/dL instead of mmol/L (same fraction >15 as >25, with a mg/dL-shaped distribution: median ~115, range 40-253). Converted via /18.0182 rather than dropped -- see `stages/wearables_daily.py`.
- **study_interval is a device/firmware confound, not a covariate you can ignore**: the 20 subjects who did both 2022 and 2024 waves show a 4-8x jump in steps, 10-50x jump in cardio-zone minutes, and resting HR converging to a narrow band regardless of their 2022 value. The phenotype clustering (stage 8) rediscovered this artifact instead of real physiology until restricted to one wave -- see `stages/phenotypes.py`.

## Cycle-phase effects (paired Friedman test, subject = repeated unit)

Each subject's phase-mean is itself an average of hundreds-to-thousands of raw wearable samples, so per-cell noise is low despite N=41-42 subjects -- this is what gives the paired design real power. See `stages/cycle_phase.py`.

| Signal | N subjects | Friedman p | Effect size (Kendall's W) |
|---|---|---|---|
| Flow volume | 42 | 1.06e-22 | 0.837 |
| Estrogen (E3G, ng/mL) | 42 | 2.13e-20 | 0.752 |
| Cramps | 42 | 8.79e-17 | 0.618 |
| LH (mIU/mL) | 42 | 3.62e-16 | 0.595 |
| PDG / progesterone metabolite (µg/mL) | 19 | 2.49e-09 | 0.754 |
| Breast tenderness | 42 | 1.51e-08 | 0.312 |
| Nightly skin temp (°C) | 42 | 1.20e-06 | 0.240 |
| Respiratory rate (breaths/min) | 39 | 1.66e-06 | 0.253 |
| HRV (RMSSD, ms) | 39 | 1.99e-06 | 0.250 |
| Heart rate (bpm) | 42 | 3.89e-06 | 0.221 |
| Bloating | 42 | 7.72e-06 | 0.210 |
| Indigestion | 42 | 3.61e-03 | 0.107 |
| Wrist temp deviation (°C from baseline) | 42 | 7.10e-03 | 0.096 |
| Fatigue | 42 | 1.14e-02 | 0.088 |
| Active Zone Minutes (total/day) | 42 | 1.55e-02 | 0.083 |
| Glucose mean (mmol/L) | 41 | 1.69e-02 | 0.083 |
| Mood swings | 42 | 7.19e-02 | 0.056 |
| Sleep efficiency (%) | 42 | 1.03e-01 | 0.049 |
| Deep sleep (min) | 42 | 2.84e-01 | 0.030 |
| Resting heart rate (bpm) | 42 | 6.66e-01 | 0.012 |

## Autonomic phenotype clustering (stage 8, N=40, 2022-only to avoid the device confound)

Two clusters emerge on {HRV, resting HR, temperature amplitude, steps}: Cluster A (n=22) runs a higher resting HR and reports higher symptom burden than Cluster B; Mann-Whitney p=0.057 -- a trend, not significant at N this small, but directionally consistent with the resting-HR/symptom-burden correlation found elsewhere in this analysis.

## Endometriosis diagnostic delay (ki-endolist, confirmed-diagnosis cohort, N=27)

Median **10.5 years** from first symptoms to diagnosis (mean 11.56 ± 7.38, range 0.0-29.0). Matches/exceeds the commonly cited 7-10 year clinical average. None of the tested predictors (family history, comorbidity count, age at menarche, BMI, surgery count) reached significance at this N -- the headline number is the finding, not the predictors. See `stages/diagnostic_delay.py`.

## Lagged exercise -> next-day symptom (mcPHASES, phase-controlled)

4868 same-phase consecutive-day pairs tested (today's activity vs. tomorrow's symptom, restricted to same-phase pairs to avoid the obvious reverse-causation trap of "low activity because of period pain"). Results:

| Activity | Next-day symptom | N subjects | Median subject ρ | Wilcoxon p |
|---|---|---|---|---|
| active_min_very | cramps_ord | 42 | +0.013 | 0.8918 |
| active_min_very | fatigue_ord | 42 | -0.051 | 0.0520 |
| active_min_very | moodswing_ord | 39 | -0.024 | 0.0224 |
| steps | cramps_ord | 42 | +0.012 | 0.8918 |
| steps | fatigue_ord | 42 | -0.010 | 0.9901 |
| steps | moodswing_ord | 39 | -0.002 | 0.6537 |
| calories | cramps_ord | 42 | -0.027 | 0.4800 |
| calories | fatigue_ord | 42 | -0.013 | 0.4496 |
| calories | moodswing_ord | 39 | -0.037 | 0.3502 |

Net: no consistent same-phase lagged relationship in either direction across activity measures -- **no evidence in this data that exercise triggers next-day flares**, a reassuring null result worth keeping alongside the significant findings above. See `stages/lagged_exercise.py`.

Figures: see `plots/fig1`..`fig8` in this directory.
