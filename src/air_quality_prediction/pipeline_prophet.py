"""ETL NO₂ local puis entraînement ; publication uniquement après succès."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from air_quality_prediction.models.prophet_baseline import prepare_daily, train

STATIONS = ["FR04004", "FR04014", "FR04037", "FR04060"]
COLUMNS = ["Date de début", "code site", "valeur", "validité"]


def transform(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    frame = raw.loc[raw["code site"].isin(STATIONS)].copy()
    frame["date"] = pd.to_datetime(frame["Date de début"], errors="coerce")
    frame["concentration"] = pd.to_numeric(frame["valeur"], errors="coerce")
    valid = (frame["date"].notna() & pd.to_numeric(frame["validité"], errors="coerce").eq(1)
             & np.isfinite(frame["concentration"]) & frame["concentration"].ge(0))
    rejected = frame.loc[~valid].copy()
    rejected["reason"] = "date, validité ou concentration invalide"
    clean = frame.loc[valid].drop_duplicates(["date", "code site", "concentration"])
    # Même agrégation que l'ETL existant : station/heure, moyenne des stations,
    # puis moyenne journalière. Les dates conservent la convention de l'export.
    station_hour = clean.groupby(["date", "code site"])["concentration"].mean()
    hourly = station_hour.groupby(level="date").mean().sort_index()
    daily = hourly.resample("D").agg(["mean", "count"]).rename(columns={"mean": "concentration", "count": "valid_hours"})
    daily = daily.reset_index()
    # Ne pas entraîner sur une journée encore en cours.
    daily = daily.loc[daily["date"] < pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()]
    prepare_daily(daily)
    report = {"raw_rows": len(raw), "selected_rows": len(frame), "rejected_rows": len(rejected),
              "daily_rows": len(daily), "stations": STATIONS,
              "minimum_hours_per_day": int(daily["valid_hours"].min()),
              "aggregation": "mean station/hour then daily mean; partial days retained, no imputation"}
    return daily, rejected, report


def active_data_dir(root: Path) -> Path:
    pointer = root / "data_latest.json"
    if not pointer.exists():
        pointer = root / "latest.json"  # Compatibilité avec le premier entraînement.
    return root / json.loads(pointer.read_text())["run_dir"]


def run(raw_paths: list[Path], root: Path, test_days: int = 7, *, train_model: bool = True) -> Path:
    # Plusieurs exports possibles, par ordre chronologique de révision.
    frames = []
    for rank, path in enumerate(raw_paths):
        frame = pd.read_csv(path, sep=";", usecols=COLUMNS)
        frame["source_rank"] = rank
        frames.append(frame)
    raw = pd.concat(frames, ignore_index=True)
    # Une révision invalide doit aussi remplacer l'ancienne mesure valide.
    latest = raw.groupby(["Date de début", "code site"], dropna=False)["source_rank"].transform("max")
    raw = raw.loc[raw["source_rank"].eq(latest)]
    version = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = root / version
    daily, rejected, report = transform(raw)
    if not train_model:
        previous_dir = active_data_dir(root)
        previous = pd.read_csv(previous_dir / "daily.csv", parse_dates=["date"])
        if daily["date"].max() < previous["date"].max():
            raise ValueError("La mise à jour ferait reculer la dernière observation")
        try:
            pd.testing.assert_frame_equal(daily.reset_index(drop=True), previous.reset_index(drop=True), check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)
        except AssertionError:
            pass
        else:
            return previous_dir
    run_dir.mkdir(parents=True)
    daily.to_csv(run_dir / "daily.csv", index=False)
    rejected.to_csv(run_dir / "rejected.csv", index=False)
    report.update({"sources": [str(p.resolve()) for p in raw_paths], "run_id": version})
    (run_dir / "etl.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if train_model:
        train(run_dir / "daily.csv", run_dir / "model", "concentration", test_days)
    # Le dernier modèle valide reste actif si transformation/entraînement échoue.
    pointer = root / f".latest-{version}.json"
    pointer.write_text(json.dumps({"run_dir": version}), encoding="utf-8")
    pointer.replace(root / ("latest.json" if train_model else "data_latest.json"))
    if train_model:
        # Un bootstrap explicite publie également ses données.
        pointer.write_text(json.dumps({"run_dir": version}), encoding="utf-8")
        pointer.replace(root / "data_latest.json")
    return run_dir


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", nargs="+", type=Path, default=[Path("data/raw/geodair/no2_paris_a1_01_2015_11_2026.csv")], help="Exports NO₂ Geod'air ; les derniers remplacent les précédents")
    parser.add_argument("--output", type=Path, default=Path("artifacts/prophet_no2/pipeline"))
    parser.add_argument("--test-days", type=int, default=7)
    args = parser.parse_args()
    try:
        print(f"Version prête : {run(args.raw, args.output, args.test_days)}")
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Pipeline interrompu : {exc}\n")


if __name__ == "__main__":
    main()
