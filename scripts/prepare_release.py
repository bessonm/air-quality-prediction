"""Download and validate one immutable release before switching Streamlit."""
import argparse
import json
import os
import sys
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', required=True)
    parser.add_argument('--image', required=True, help='Exact training/runtime image digest')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch('[a-f0-9]{32}', args.release):
        parser.error('release must be the ID produced by train_models.py')
    import boto3
    import mlflow
    import pandas as pd
    bucket = os.environ['AIR_QUALITY_BUCKET']
    s3 = boto3.client('s3')
    release = json.loads(s3.get_object(Bucket=bucket, Key=f'artifacts/releases/{args.release}.json')['Body'].read())
    if release['release_id'] != args.release or set(release['models']) != {'NO2', 'PM25'}:
        raise ValueError('Invalid release manifest')
    if release['image'] != args.image:
        raise ValueError('Deploy the image digest recorded in the model release')
    args.output.mkdir(parents=True, exist_ok=True)
    for pollutant, spec in release['models'].items():
        if not spec['source'].startswith(f's3://{bucket}/artifacts/mlflow/'):
            raise ValueError('Model source must be in the configured MLflow artifact prefix')
        target = args.output / pollutant
        target.mkdir()
        downloaded = mlflow.artifacts.download_artifacts(artifact_uri=spec['source'], dst_path=str(target))
        spec['local_path'] = str(Path(downloaded).relative_to(args.output))
        # Exercise the actual MLflow model, not just the Streamlit health endpoint.
        result = mlflow.pyfunc.load_model(downloaded).predict(pd.DataFrame(spec['history']))
        if len(result) != 1 or not 0 <= float(result['prediction'].iloc[0]) < float('inf'):
            raise ValueError('Inference smoke test failed')
    (args.output / 'manifest.json').write_text(json.dumps(release, indent=2))
    print(f'Release {args.release}: both model versions loaded and predicted successfully')


if __name__ == '__main__':
    main()
