# Hacknation_Women-health

This is the repository for the Hacknation Hackathon focused on women's health.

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
