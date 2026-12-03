
import sys
import io
import hashlib
from pathlib import Path

import pandas as pd
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

import mlflow
import mlflow.pytorch
import cloudpickle
from mlflow.models import infer_signature

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from air_quality_prediction.storage import get_store
from air_quality_prediction.weather import REGRESSORS
from air_quality_prediction.models.prophet_weather import prepare_dataset, temporal_split


epochs = 30
batch_size = 32
lr = 0.001

device = "cuda" if torch.cuda.is_available() else "cpu"

store = get_store()
body = store.read_bytes("curated/daily/air_quality.csv")
df = pd.read_csv(io.BytesIO(body))

print("Dataset :", hashlib.sha256(body).hexdigest())
print("Device :", device)


class CNNLSTM(nn.Module):

    def __init__(self, nb_meteo):
        super().__init__()

        self.conv1 = nn.Conv1d(1, 16, 3, padding=1)
        self.conv2 = nn.Conv1d(16, 32, 3, padding=1)
        self.relu = nn.ReLU()
        self.lstm = nn.LSTM(32, 32, batch_first=True)
        self.dropout = nn.Dropout(0.2)
        self.fc = nn.Linear(32 + nb_meteo, 1)

    def forward(self, x):
        meteo = x[:, -1, 1:]
        x = x[:, :, :1].permute(0, 2, 1)

        x = self.relu(self.conv1(x))
        x = self.relu(self.conv2(x))
        x = x.permute(0, 2, 1)

        x, _ = self.lstm(x)
        x = self.dropout(x[:, -1, :])
        x = torch.cat((x, meteo), dim=1)

        return self.fc(x)


def create_sequences(data, rows, columns, window):

    X = []
    y = []

    pollution = data.set_index("ds")["y"].asfreq("D").ffill()

    for _, row in rows.iterrows():

        dates = pd.date_range(
            end=row.ds - pd.Timedelta(days=1),
            periods=window
        )

        values = pollution.reindex(dates).values

        if np.isnan(values).any():
            continue

        values = values.reshape(window, 1)

        if len(columns) > 0:
            meteo = row[columns].values.astype(float)
            meteo = np.tile(meteo, (window, 1))
            values = np.concatenate((values, meteo), axis=1)

        X.append(values)
        y.append(row.y)

    return np.array(X, dtype=np.float32), np.array(y, dtype=np.float32).reshape(-1, 1)


Path("artifacts/prophet_mlflow").mkdir(parents=True, exist_ok=True)

mlflow.set_tracking_uri(
    "sqlite:///" + Path("artifacts/prophet_mlflow/mlflow.db").resolve().as_posix()
)

for polluant, window in [("no2", 30), ("pm25", 3)]:

    print("\nEntrainement :", polluant)

    data, quality = prepare_dataset(df, REGRESSORS, polluant + "_value")

    test_end = data.ds.max()
    test_start = test_end - pd.Timedelta(days=364)
    train_end = test_start - pd.Timedelta(days=1)
    train_start = data.ds.min()

    train, test = temporal_split(
        data, train_start, train_end, test_start, test_end
    )

    print("Train :", train_start, train_end)
    print("Test :", test_start, test_end)
    print("Observations test :", len(test))
    print("Window :", window)

    output = Path("artifacts/cnn_mlflow") / polluant
    output.mkdir(parents=True, exist_ok=True)

    mlflow.set_experiment("air-quality-" + polluant + "-j1")

    results = test[["ds", "y", "persistence"]].copy()

    for name, columns in [("baseline", []), ("weather", REGRESSORS)]:

        torch.manual_seed(42)

        X_train, y_train = create_sequences(train, train, columns, window)
        X_test, y_test = create_sequences(data, test, columns, window)

        assert len(X_test) == len(test)

        n_features = X_train.shape[2]

        scaler_X = StandardScaler()
        scaler_y = StandardScaler()

        X_train = scaler_X.fit_transform(
            X_train.reshape(-1, n_features)
        ).reshape(X_train.shape)

        X_test = scaler_X.transform(
            X_test.reshape(-1, n_features)
        ).reshape(X_test.shape)

        y_train = scaler_y.fit_transform(y_train)

        X_train = torch.tensor(X_train, dtype=torch.float32)
        y_train = torch.tensor(y_train, dtype=torch.float32)
        X_test = torch.tensor(X_test, dtype=torch.float32)

        train_loader = DataLoader(
            TensorDataset(X_train, y_train),
            batch_size=batch_size,
            shuffle=True
        )

        model = CNNLSTM(len(columns)).to(device)
        optimizer = torch.optim.Adam(model.parameters(), lr=lr)
        criterion = nn.MSELoss()

        model_name = "cnn-" + polluant + "-" + name

        with mlflow.start_run(run_name=model_name):

            mlflow.log_params({
                "window": window,
                "epochs": epochs,
                "batch_size": batch_size,
                "lr": lr,
                "meteo": name == "weather",
                "train_start": str(train_start.date()),
                "train_end": str(train_end.date()),
                "test_start": str(test_start.date()),
                "test_end": str(test_end.date())
            })

            mlflow.set_tag("data_sha256", hashlib.sha256(body).hexdigest())

            for epoch in range(epochs):

                model.train()
                losses = []

                for X, y in train_loader:

                    X = X.to(device)
                    y = y.to(device)

                    optimizer.zero_grad()

                    y_pred = model(X)
                    loss = criterion(y_pred, y)

                    loss.backward()
                    optimizer.step()

                    losses.append(loss.item())

                loss_epoch = np.mean(losses)

                mlflow.log_metric("train_loss", loss_epoch, step=epoch)

                print(polluant, name, "Epoch", epoch + 1,
                      "Loss", round(loss_epoch, 4))

            model = model.cpu()
            model.eval()

            with torch.no_grad():
                pred = model(X_test).numpy()

            pred = scaler_y.inverse_transform(pred)

            mae = mean_absolute_error(y_test, pred)
            rmse = np.sqrt(mean_squared_error(y_test, pred))
            r2 = r2_score(y_test, pred)

            mlflow.log_metrics({
                "mae": mae,
                "rmse": rmse,
                "r2": r2,
                "n_observations": len(y_test)
            })

            np.savez(
                output / (name + "_scalers.npz"),
                X_mean=scaler_X.mean_,
                X_scale=scaler_X.scale_,
                y_mean=scaler_y.mean_,
                y_scale=scaler_y.scale_
            )

            mlflow.log_artifact(
                str(output / (name + "_scalers.npz"))
            )

            example = X_test[:2].numpy()

            with torch.no_grad():
                example_pred = model(X_test[:2]).numpy()

            mlflow.pytorch.log_model(
                model,
                name="model",
                registered_model_name=model_name,
                serialization_format="pickle",
                signature=infer_signature(example, example_pred),
                input_example=example,
                pip_requirements=[
                    "torch==2.7.1",
                    "mlflow==" + mlflow.__version__,
                    "numpy==" + np.__version__,
                    "pandas==" + pd.__version__,
                    "cloudpickle==" + cloudpickle.__version__
                ]
            )

            results[model_name] = pred.ravel()

            print(model_name)
            print("MAE :", mae)
            print("RMSE :", rmse)
            print("R2 :", r2)

    results.to_csv(output / "evaluation.csv", index=False)

    scores = []

    for column in results.columns[2:]:

        scores.append({
            "model": column,
            "mae": mean_absolute_error(results.y, results[column]),
            "rmse": np.sqrt(mean_squared_error(results.y, results[column])),
            "r2": r2_score(results.y, results[column])
        })

    scores = pd.DataFrame(scores)
    scores.to_csv(output / "comparison.csv", index=False)

    print("\nResultats :", polluant)
    print(scores)
