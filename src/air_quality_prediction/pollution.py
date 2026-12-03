"""Transformation commune des exports Geod'air, indépendante du stockage."""
import numpy as np
import pandas as pd

STATIONS = {
    "no2": ["FR04004", "FR04014", "FR04037", "FR04060"],
    "pm25": ["FR04004", "FR04055", "FR04143"],
}
COLUMNS = ["Date de début", "code site", "valeur", "validité"]


def transform_pollution(frames, pollutant):
    ranked = [frame.assign(source_rank=rank) for rank, frame in enumerate(frames)]
    raw = pd.concat(ranked, ignore_index=True).rename(columns={
        "Date de début": "date", "code site": "station_id", "valeur": "value", "validité": "validity"})
    raw_rows = len(raw)
    raw["date"] = pd.to_datetime(raw["date"], errors="coerce")
    raw["value"] = pd.to_numeric(raw["value"], errors="coerce")
    raw["validity"] = pd.to_numeric(raw["validity"], errors="coerce")
    selected = raw.loc[raw["station_id"].isin(STATIONS[pollutant])].copy()
    bad_dates = selected.loc[selected["date"].isna()].copy()
    selected = selected.dropna(subset=["date"])
    latest = selected.groupby(["date", "station_id"])["source_rank"].transform("max")
    revisions = int((selected["source_rank"] != latest).sum())
    selected = selected.loc[selected["source_rank"].eq(latest)]
    valid = selected["validity"].eq(1) & selected["value"].ge(0) & np.isfinite(selected["value"])
    rejected = pd.concat([bad_dates, selected.loc[~valid]]).assign(reason="invalid date, validity or concentration")
    clean = selected.loc[valid]
    before = len(clean)
    clean = clean.drop_duplicates(["date", "station_id", "value"])
    duplicates = before - len(clean)
    clean = clean.groupby(["date", "station_id"], as_index=False)["value"].mean().sort_values(["date", "station_id"])
    if clean.empty:
        raise ValueError(f"No valid measurements for {pollutant}")
    clean["pollutant"] = pollutant.upper()
    clean["unit"] = "ug/m3"
    hourly = clean.groupby("date").agg(value=("value", "mean"), station_count=("station_id", "nunique")).sort_index().asfreq("h")
    daily = hourly.resample("D").agg({"value": "mean", "station_count": "mean"})
    daily["valid_hours"] = hourly["value"].resample("D").count()
    daily["coverage"] = daily["valid_hours"] / 24
    report = {"raw_rows": raw_rows, "clean_rows": len(clean), "revisions_removed": revisions,
              "duplicates_removed": duplicates, "rejected_rows": len(rejected),
              "invalid_rows_removed": len(rejected), "stations": STATIONS[pollutant],
              "observed_stations": sorted(clean["station_id"].unique().tolist()),
              "daily_rows": len(daily), "hourly_rows": len(hourly),
              "start_date": str(hourly.index.min()), "end_date": str(hourly.index.max()),
              "missing_days": int(daily["value"].isna().sum()),
              "missing_hours": int(hourly["value"].isna().sum())}
    return clean, hourly.add_prefix(f"{pollutant}_"), daily.add_prefix(f"{pollutant}_"), rejected, report
