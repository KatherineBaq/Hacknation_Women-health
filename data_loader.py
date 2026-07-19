"""Typed, memory-conscious loaders for the two datasets in ``data/``.

The Endolist symptom files have different columns for every participant.  They
are therefore converted to a tidy/long table by default instead of being
concatenated into one extremely sparse wide table.

The mcPHASES collection is several gigabytes.  Its tables must be selected
explicitly and large files can be streamed with ``chunksize``.
"""

from __future__ import annotations

import ast
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_ROOT = PROJECT_ROOT / "data"
ENDOLIST_DIR = DATA_ROOT / (
    "ki-endolist-endometriosis-longitudinal-individualized-symptoms-"
    "tracking-dataset-1.0.0"
)
MCPHASES_DIR = DATA_ROOT / (
    "mcphases-a-dataset-of-physiological-hormonal-and-self-reported-events-"
    "and-symptoms-for-menstrual-health-tracking-with-wearables-1.0.0"
)

ENDOLIST_CORE_COLUMNS = {
    "User id": "user_id",
    "Day in study": "day_in_study",
    "Week day": "week_day",
    "Cycle number": "cycle_number",
    "Cycle day": "cycle_day",
    "First day of period": "first_day_of_period",
    "Period (0-no, 1-yes)": "period",
}

INTEGER_COLUMNS = {
    "id",
    "user_id",
    "study_interval",
    "day_in_study",
    "sleep_start_day_in_study",
    "sleep_end_day_in_study",
    "start_day_in_study",
    "end_day_in_study",
    "last_modified_day_in_study",
    "original_start_day_in_study",
}
BOOLEAN_COLUMNS = {
    "is_weekend",
    "first_day_of_period",
    "period",
    "mainsleep",
    "hasgps",
    "shouldfetchdetails",
    "hasactivezoneminutes",
    "calculation_failed",
}
NESTED_COLUMNS = {
    "activitylevel",
    "manualvaluesspecified",
    "heartratezones",
    "activezoneminutes",
    "levels",
}


def _check_directory(path: Path) -> None:
    if not path.is_dir():
        raise FileNotFoundError(f"Dataset folder was not found: {path}")


def _as_boolean(series: pd.Series) -> pd.Series:
    """Convert common CSV boolean representations to nullable booleans."""

    values = series.astype("string").str.strip().str.lower()
    converted = values.map(
        {
            "true": True,
            "false": False,
            "1": True,
            "0": False,
            "yes": True,
            "no": False,
        }
    )
    return converted.astype("boolean")


def _normalise_frame(
    frame: pd.DataFrame,
    *,
    parse_times: bool = True,
    parse_nested: bool = False,
) -> pd.DataFrame:
    """Apply stable nullable dtypes to columns shared across the datasets."""

    frame.columns = frame.columns.str.strip()

    for column in frame.columns.intersection(INTEGER_COLUMNS):
        frame[column] = pd.to_numeric(frame[column], errors="coerce").astype("Int64")

    for column in frame.columns.intersection(BOOLEAN_COLUMNS):
        frame[column] = _as_boolean(frame[column])

    if parse_times:
        time_columns = [
            column
            for column in frame.columns
            if column == "timestamp" or column.endswith("_timestamp")
        ]
        for column in time_columns:
            # These fields contain time-of-day, not calendar dates. Timedelta
            # preserves that meaning and can be added to a study-day date later.
            frame[column] = pd.to_timedelta(frame[column], errors="coerce")

    if parse_nested:
        for column in frame.columns.intersection(NESTED_COLUMNS):
            frame[column] = frame[column].map(_parse_literal)

    return frame.convert_dtypes()


def _parse_literal(value: Any) -> Any:
    """Safely parse the Python-literal structures embedded in some CSV cells."""

    if pd.isna(value) or not isinstance(value, str) or not value.strip():
        return None
    try:
        return ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return value


def available_mcphases_tables() -> list[str]:
    """Return the names accepted by :func:`load_mcphases_table`."""

    _check_directory(MCPHASES_DIR)
    return sorted(path.stem for path in MCPHASES_DIR.glob("*.csv"))


def load_mcphases_table(
    name: str,
    *,
    columns: Iterable[str] | None = None,
    nrows: int | None = None,
    chunksize: int | None = None,
    parse_times: bool = True,
    parse_nested: bool = False,
) -> pd.DataFrame | Iterator[pd.DataFrame]:
    """Load one mcPHASES table, optionally as normalised chunks.

    Parameters
    ----------
    name:
        Table name with or without the ``.csv`` suffix.
    columns:
        Optional subset of columns, useful for the multi-gigabyte tables.
    nrows:
        Optional row limit for exploration.
    chunksize:
        When set, return an iterator of frames with at most this many rows.
    parse_times:
        Convert time-of-day columns to ``timedelta64[ns]``.
    parse_nested:
        Parse dictionary/list-like fields in ``exercise`` and ``sleep``.
        Leave this off for large files unless those fields are needed.
    """

    _check_directory(MCPHASES_DIR)
    table_name = Path(name).stem
    available = available_mcphases_tables()
    if table_name not in available:
        raise ValueError(
            f"Unknown mcPHASES table {name!r}. Available tables: "
            + ", ".join(available)
        )

    path = MCPHASES_DIR / f"{table_name}.csv"
    loaded = pd.read_csv(
        path,
        usecols=list(columns) if columns is not None else None,
        nrows=nrows,
        chunksize=chunksize,
        low_memory=True,
    )

    normalise = lambda frame: _normalise_frame(  # noqa: E731
        frame,
        parse_times=parse_times,
        parse_nested=parse_nested,
    )
    if chunksize is not None:
        return (normalise(chunk) for chunk in loaded)
    return normalise(loaded)


def load_mcphases_tables(
    names: Iterable[str], **kwargs: Any
) -> dict[str, pd.DataFrame | Iterator[pd.DataFrame]]:
    """Load an explicit selection of mcPHASES tables."""

    return {Path(name).stem: load_mcphases_table(name, **kwargs) for name in names}


def load_endolist_onboarding(*, decoded: bool = False) -> pd.DataFrame:
    """Load Endolist participant onboarding data with nullable dtypes.

    When ``decoded`` is true, coded survey answers are replaced by their text
    descriptions. Multi-select values are joined with ``" | "``.
    """

    _check_directory(ENDOLIST_DIR)
    onboarding = pd.read_csv(
        ENDOLIST_DIR / "Patient_onboarding_info.csv",
        na_values=["NA"],
        keep_default_na=True,
        low_memory=False,
    ).convert_dtypes()
    if not decoded:
        return onboarding

    dictionary = pd.read_csv(
        ENDOLIST_DIR / "Onboarding_codes_dictionary.csv",
        dtype="string",
        keep_default_na=True,
    )
    return _decode_onboarding(onboarding, dictionary)


def _decode_onboarding(
    onboarding: pd.DataFrame, dictionary: pd.DataFrame
) -> pd.DataFrame:
    decoded = onboarding.copy()

    for column_name, definitions in dictionary.groupby("Column name", dropna=True):
        if column_name not in decoded.columns:
            continue
        mapping = {
            _normalise_code(code): description
            for code, description in zip(
                definitions["Code"], definitions["Description"], strict=False
            )
            if pd.notna(code)
        }

        def decode_value(value: Any) -> Any:
            if pd.isna(value):
                return pd.NA
            tokens = [_normalise_code(token) for token in str(value).split(",")]
            return " | ".join(str(mapping.get(token, token)) for token in tokens)

        decoded[column_name] = decoded[column_name].map(decode_value).astype("string")

    return decoded


def _normalise_code(value: Any) -> str:
    """Make equivalent dictionary codes such as 1 and 1.0 match."""

    text = str(value).strip()
    if text.endswith(".0"):
        try:
            return str(int(float(text)))
        except ValueError:
            pass
    return text


def load_endolist_symptom_map() -> pd.DataFrame:
    """Load the participant-specific symptom-to-MedDRA mapping."""

    _check_directory(ENDOLIST_DIR)
    frame = pd.read_csv(ENDOLIST_DIR / "Symptom_MedDRA_map.csv", low_memory=False)
    frame = frame.rename(columns={"User id": "user_id"})
    return _normalise_frame(frame, parse_times=False)


def load_endolist_tracking(
    *,
    long: bool = True,
    include_missing: bool = False,
    attach_medra: bool = True,
) -> pd.DataFrame | dict[int, pd.DataFrame]:
    """Load all individualized Endolist daily symptom files.

    The default long result has one observed symptom per row and consistent
    columns across users. Set ``long=False`` to receive the original wide table
    for each participant instead.
    """

    _check_directory(ENDOLIST_DIR)
    user_paths = sorted(
        ENDOLIST_DIR.glob("User*.csv"),
        key=lambda path: int(path.stem.removeprefix("User")),
    )
    if not user_paths:
        raise FileNotFoundError(f"No User*.csv files were found in {ENDOLIST_DIR}")

    wide_frames: dict[int, pd.DataFrame] = {}
    long_frames: list[pd.DataFrame] = []
    for path in user_paths:
        frame = pd.read_csv(path, low_memory=False).rename(
            columns=ENDOLIST_CORE_COLUMNS
        )
        frame = _normalise_frame(frame, parse_times=False)
        user_id = int(path.stem.removeprefix("User"))

        if not long:
            wide_frames[user_id] = frame
            continue

        id_columns = [
            column for column in ENDOLIST_CORE_COLUMNS.values() if column in frame
        ]
        value_columns = [column for column in frame if column not in id_columns]
        tidy = frame.melt(
            id_vars=id_columns,
            value_vars=value_columns,
            var_name="symptom_full_name",
            value_name="value",
        )
        tidy["value"] = pd.to_numeric(tidy["value"], errors="coerce").astype(
            "Float64"
        )
        if not include_missing:
            tidy = tidy.dropna(subset=["value"])
        long_frames.append(tidy)

    if not long:
        return wide_frames

    tracking = pd.concat(long_frames, ignore_index=True)
    if attach_medra:
        symptom_map = load_endolist_symptom_map().rename(
            columns={"Symptom full name": "symptom_full_name"}
        )
        symptom_map = symptom_map.drop_duplicates(["user_id", "symptom_full_name"])
        tracking = tracking.merge(
            symptom_map,
            on=["user_id", "symptom_full_name"],
            how="left",
            validate="many_to_one",
        )
    return tracking


def load_endolist() -> dict[str, pd.DataFrame]:
    """Load the complete, analysis-ready Endolist dataset."""

    return {
        "onboarding": load_endolist_onboarding(),
        "onboarding_decoded": load_endolist_onboarding(decoded=True),
        "symptom_map": load_endolist_symptom_map(),
        "tracking": load_endolist_tracking(),
    }
