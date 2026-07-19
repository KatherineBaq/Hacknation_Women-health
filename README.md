# Hacknation_Women-health

This is the repository for the Hacknation Hackathon focused on women's health.

## Datasets

Both datasets are downloaded from PhysioNet into `data/` (see `.gitignore` — the
raw dataset folders are not committed to this repository):

- [**EDaST — Endometriosis Daily Symptom Tracking Dataset**](https://physionet.org/content/ki-endolist/1.0.0/) ("Endolist"): longitudinal, individualized daily symptom tracking from participants already diagnosed with endometriosis, plus onboarding data (demographics, family history, comorbidities, medications) and a symptom-to-MedDRA mapping.
- [**mcPHASES — a dataset of physiological, hormonal, and self-reported events and symptoms for menstrual health tracking with wearables**](https://physionet.org/content/mcphases/1.0.0/): a general menstrual-health cohort (not screened for endometriosis) combining Fitbit/wearable sensor data, Mira fertility-monitor hormone readings, and daily self-reported symptom surveys.

`endiometriosis.ipynb` uses Endolist as the endometriosis "case" group and
mcPHASES as the unscreened "control" group, since Endolist alone has no
non-endometriosis participants to compare against.

## Loading the data

The repository contains a typed, memory-conscious loader in `data_loader.py`.
Install the Python dependency with `pip install -r requirements.txt`, then use:

```python
from data_loader import load_endolist, load_mcphases_table

# The participant-specific symptom columns are returned as one tidy long table.
endolist = load_endolist()
tracking = endolist["tracking"]

# Load only the mcPHASES table(s) needed for the analysis.
hormones = load_mcphases_table("hormones_and_selfreport")

# Stream multi-gigabyte files instead of loading them all into memory.
heart_rate_chunks = load_mcphases_table(
    "heart_rate",
    columns=["id", "study_interval", "day_in_study", "bpm"],
    chunksize=500_000,
)
```

See `endiometriosis.ipynb` for a guided example. Timestamp fields in mcPHASES
contain a time of day rather than a calendar date, so the loader represents them
as pandas timedeltas. IDs and study-day fields use nullable integers, and boolean
fields use pandas' nullable boolean dtype.

## Deep-analysis pipeline (`endo-stat-analysis/`)

A separate, reproducible 10-stage pipeline (`run.py` + `stages/`) that profiles
both datasets independently — mcPHASES's wearable/hormone/self-report signals
against menstrual cycle phase, and ki-endolist's confirmed-diagnosis patient
histories:

```bash
cd endo-stat-analysis
pip install -r requirements.txt
python3 run.py
```

This regenerates `output/` from the raw CSVs: 8 figures, per-stage `stage*.json`
stats, and `output/SUMMARY.md` (every number traceable to its JSON). See
`endo-stat-analysis/README.md` for the full stage-by-stage breakdown and method
notes (paired Friedman tests by cycle phase, a device/firmware confound the
pipeline had to correct for, unit-mixing bugs found in `glucose.csv`, etc.), and
`endo-stat-analysis/WEBSITE_COPY.md` for a plain-language write-up.

**Headline findings:**

- Temperature, heart-rate variability, cramps, bloating, and mood swings all
  show statistically significant, paired-tested variation across menstrual
  cycle phase — confirmed with real tracked wearable/self-report data.
- Real measured hormones (LH, estrogen, progesterone metabolite) trace the
  expected textbook cycle curve.
- Lower heart-rate variability co-occurs with more bloating and breast
  tenderness on the same days.
- No consistent evidence that today's exercise predicts tomorrow's symptoms
  (phase-controlled lagged check) — a reassuring null result.
- From the ki-endolist cohort: a **median 10.5-year delay** between first
  endometriosis symptoms and diagnosis (N=27) — the single most urgent number
  in this analysis. None of the tested predictors of that delay (family
  history, comorbidity count, age at menarche, BMI, surgery count) reached
  significance at this sample size.
