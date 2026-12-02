"""Télécharge les nouvelles mesures NO₂ et publie les données sans entraîner."""
import argparse
import fcntl
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from air_quality_prediction.geodair import GeodairClient
from air_quality_prediction.pipeline_prophet import active_data_dir, run


def refresh(root: Path, *, client, today=None, overlap_days=7) -> dict:
    previous_dir = active_data_dir(root)
    daily = pd.read_csv(previous_dir / "daily.csv", parse_dates=["date"])
    report = json.loads((previous_dir / "etl.json").read_text())
    start = max(daily["date"].min(), daily["date"].max() - pd.Timedelta(days=overlap_days - 1))
    end = pd.Timestamp(today if today is not None else datetime.now(timezone.utc)).tz_localize(None).normalize()
    if start >= end:
        raise ValueError("La période à récupérer est vide ou future")
    attempt = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    download_dir = root / "raw" / attempt
    download_dir.mkdir(parents=True)
    request_info = {"start": start.isoformat(), "end": end.isoformat(), "pollutant": "03", "department": "75"}
    (download_dir / "request.json").write_text(json.dumps(request_info, indent=2))
    # Découpage pour rattraper aussi une interruption de plusieurs semaines.
    path = client.download_measurements_chunked_csv(
        date_debut=start.strftime("%d/%m/%Y %H:%M"),
        date_fin=end.strftime("%d/%m/%Y %H:%M"), type_donnee="a1",
        polluant="03", departement="75", chunk_days=7,
        directory=download_dir, filename="no2.csv",
    )
    if path.stat().st_size == 0:
        raise ValueError("Geod'air a renvoyé un export vide ; données précédentes conservées")
    incoming = pd.read_csv(path, sep=";", usecols=["Date de début", "Polluant"])
    if incoming.empty:
        raise ValueError("Aucune mesure reçue ; données précédentes conservées")
    if not incoming["Polluant"].eq("NO2").all():
        raise ValueError("L'export reçu contient un autre polluant que NO₂")
    dates = pd.to_datetime(incoming["Date de début"], errors="coerce")
    if dates.isna().any() or (dates < start).any() or (dates > end).any():
        raise ValueError("L'export reçu contient des dates invalides ou hors période")
    sources = [Path(p) for p in report["sources"]] + [path]
    published = run(sources, root, train_model=False)
    result = {"status": "updated" if published != previous_dir else "unchanged",
              "checked_at": datetime.now(timezone.utc).isoformat(), "data_version": published.name,
              "last_observation": str(pd.read_csv(published / "daily.csv")["date"].iloc[-1]),
              "raw_export": str(path)}
    temp = root / f".refresh-{attempt}.json"
    temp.write_text(json.dumps(result, indent=2))
    temp.replace(root / "refresh_latest.json")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts/prophet_no2/pipeline"))
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    args = parser.parse_args()
    try:
        if not (args.output / "latest.json").exists():
            raise ValueError("Initialiser le modèle avec python -m air_quality_prediction.pipeline_prophet")
        # Verrou non bloquant : deux exécutions planifiées ne se chevauchent pas.
        with (args.output / ".refresh.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with GeodairClient(env_path=args.env_file, min_request_interval=15, poll_interval=15) as client:
                print(json.dumps(refresh(args.output, client=client), indent=2))
    except (ValueError, OSError, requests.RequestException) as exc:
        parser.exit(1, f"Actualisation interrompue ; dernière version conservée : {exc}\n")


if __name__ == "__main__":
    main()
