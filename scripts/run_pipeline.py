
import sys
import time
import subprocess
import argparse

from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


import boto3

# ==========================================
# 1. CONFIGURATION
# ==========================================

parser = argparse.ArgumentParser()

parser.add_argument(
    "--skip-ingestion",
    action="store_true",
    help="Run transformations without downloading data",
)

parser.add_argument("--no2-only", action="store_true", help="Geod'air NO₂ -> dataset S3 du MVP, sans météo ni entraînement")
parser.add_argument("--daily", action="store_true", help="NO₂ incrémental puis prévisions Open-Meteo, sans historique météo")
args = parser.parse_args()
if args.daily:
    args.no2_only = True
    if args.skip_ingestion:
        parser.error("--daily exige l'ingestion ; initialiser avec --no2-only --skip-ingestion")

from air_quality_prediction.storage import write_json, BUCKET_NAME, REGION

STEPS = [
    ("Geodair ingestion", "ingest_geodair.py"),
    ("Meteo-France ingestion", "ingest_meteofrance.py"),
    ("Open-Meteo ingestion", "ingest_openmeteo.py"),
    ("Pollution transformation", "transform_pollution.py"),
    ("Weather transformation", "transform_weather.py"),
    ("Dataset merge", "merge_datasets.py"),
    ("Data quality validation", "validate_data.py"),
]

if args.no2_only:
    STEPS = [("Geodair ingestion", "ingest_geodair.py"), ("Pollution transformation", "transform_pollution.py")]
    if args.skip_ingestion:
        STEPS = STEPS[1:]
elif args.skip_ingestion:
    STEPS = STEPS[3:]
if args.daily:
    STEPS.append(("Open-Meteo ingestion", "ingest_openmeteo.py"))

started_at = datetime.now(timezone.utc)

run_id = started_at.strftime(
    "%Y%m%dT%H%M%S%fZ"
)

pipeline_start = time.perf_counter()

s3 = boto3.client(
    "s3",
    region_name=REGION,
)

LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

log_path = LOG_DIR / f"pipeline_{run_id}.log"

report = {
    "run_id": run_id,
    "started_at": started_at.isoformat(),
    "skip_ingestion": args.skip_ingestion,
    "status": "RUNNING",
    "steps": [],
}

# ==========================================
# 2. LOGGING
# ==========================================

def log(message):

    timestamp = datetime.now(
        timezone.utc
    ).isoformat()

    line = f"[{timestamp}] {message}"

    print(line, flush=True)

    with log_path.open(
        "a",
        encoding="utf-8",
    ) as file:

        file.write(line + "\n")


# ==========================================
# 3. EXECUTE ONE STEP
# ==========================================

def run_step(name, script):

    step_start = time.perf_counter()

    step_report = {
        "name": name,
        "script": script,
        "started_at": datetime.now(
            timezone.utc
        ).isoformat(),
    }

    log("=" * 60)
    log(f"START: {name}")

    try:

        process = subprocess.Popen(
            [
                sys.executable,
                "-u",
                str(ROOT / "scripts" / script),
                *(["--no2-only"] if args.no2_only and script != "ingest_openmeteo.py" else []),
                *(["--incremental"] if args.daily and script == "transform_pollution.py" else []),
            ],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )

        for line in process.stdout:
            log(line.rstrip())

        return_code = process.wait()

        step_report["return_code"] = return_code

        step_report["status"] = (
            "SUCCESS"
            if return_code == 0
            else "FAILED"
        )

    except Exception as exc:

        step_report["status"] = "FAILED"
        step_report["error"] = str(exc)

        log(f"ERROR: {exc}")

    step_report["duration_seconds"] = round(
        time.perf_counter() - step_start,
        2,
    )

    step_report["finished_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    report["steps"].append(step_report)

    log(
        f"END: {name} | "
        f"{step_report['status']} | "
        f"{step_report['duration_seconds']} seconds"
    )

    return step_report["status"] == "SUCCESS"


# ==========================================
# 4. PIPELINE EXECUTION
# ==========================================

log("AIR QUALITY DATA ENGINEERING PIPELINE")
log(f"Run ID: {run_id}")
log(f"Python: {sys.executable}")

report["status"] = "SUCCESS"

for index, (name, script) in enumerate(STEPS):

    log(f"STEP {index + 1}/{len(STEPS)}")

    success = run_step(name, script)

    if not success:

        report["status"] = "FAILED"
        report["failed_step"] = name

        log("Pipeline stopped after failure")

        for skipped_name, skipped_script in STEPS[index + 1:]:

            report["steps"].append({
                "name": skipped_name,
                "script": skipped_script,
                "status": "SKIPPED",
            })

        break

# ==========================================
# 5. EXECUTION SUMMARY
# ==========================================

report["finished_at"] = (
    datetime.now(timezone.utc).isoformat()
)

report["duration_seconds"] = round(
    time.perf_counter() - pipeline_start,
    2,
)

report["summary"] = {
    "success": sum(
        step["status"] == "SUCCESS"
        for step in report["steps"]
    ),
    "failed": sum(
        step["status"] == "FAILED"
        for step in report["steps"]
    ),
    "skipped": sum(
        step["status"] == "SKIPPED"
        for step in report["steps"]
    ),
}

log("=" * 60)
log("PIPELINE SUMMARY")

for step in report["steps"]:

    log(
        f"{step['name']}: "
        f"{step['status']}"
    )

log(f"Global status: {report['status']}")

log(
    f"Total duration: "
    f"{report['duration_seconds']} seconds"
)

# ==========================================
# 6. SAVE LOGS AND REPORTS TO S3
# ==========================================

log_key = f"logs/pipeline/{run_id}.log"

report["log_key"] = log_key

try:

    s3.upload_file(
        str(log_path),
        BUCKET_NAME,
        log_key,
    )

    write_json(
        report,
        f"metadata/pipeline/{run_id}.json",
    )

    write_json(
        report,
        "metadata/pipeline_no2_latest.json" if args.no2_only else "metadata/pipeline_latest.json",
    )

    print("[OK] Pipeline logs and reports saved to S3")

except Exception as exc:

    log(f"Failed to publish execution report: {exc}")

    sys.exit(1)

sys.exit(
    0 if report["status"] == "SUCCESS"
    else 1
)
