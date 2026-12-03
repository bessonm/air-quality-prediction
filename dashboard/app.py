
import sys
import io
from pathlib import Path

import requests
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px

from sklearn.metrics import mean_absolute_error, mean_squared_error

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src"))

from air_quality_prediction.storage import get_store
from air_quality_prediction.weather import REGRESSORS, forecast_input
from air_quality_prediction.models.prophet_weather import prepare_dataset


st.set_page_config(
    page_title="Air Quality Prediction",
    page_icon="🌍",
    layout="wide"
)

artifacts = ROOT / "artifacts"

store = get_store()


@st.cache_data(ttl=600)
def load_data():
    body = store.read_bytes("curated/daily/air_quality.csv")
    return pd.read_csv(io.BytesIO(body))


@st.cache_data(ttl=600)
def load_weather():
    body = store.read_bytes("staging/weather_forecast/latest_daily.csv")
    return pd.read_csv(io.BytesIO(body))


def predict_cnn(values, meteo, polluant, window):

    X = values.reshape(window, 1)

    meteo = np.tile(meteo, (window, 1))

    X = np.concatenate((X, meteo), axis=1)

    scalers = np.load(
        artifacts / "cnn_mlflow" / polluant / "weather_scalers.npz"
    )

    X = (X - scalers["X_mean"]) / scalers["X_scale"]

    X = X.astype(np.float32).reshape(1, window, -1)

    port = 5002 if polluant == "no2" else 5003

    response = requests.post(
        f"http://127.0.0.1:{port}/invocations",
        json={"inputs": X.tolist()},
        timeout=30
    )
    response.raise_for_status()

    pred = np.array(response.json()["predictions"])

    pred = pred * scalers["y_scale"] + scalers["y_mean"]

    return pred.item()

def predict_prophet(date, meteo):

    row = {"ds": date.strftime("%Y-%m-%d")}

    for column, value in zip(REGRESSORS, meteo):
        row[column] = float(value)

    response = requests.post(
        "http://127.0.0.1:5001/invocations",
        json={"dataframe_records": [row]},
        timeout=30
    )

    response.raise_for_status()

    return response.json()["predictions"][0]["yhat"]

def show_results(evaluation, comparison):

    evaluation["ds"] = pd.to_datetime(evaluation["ds"])

    st.caption(
        f"Test : {evaluation.ds.min().date()} au "
        f"{evaluation.ds.max().date()} — {len(evaluation)} observations"
    )

    st.dataframe(
        comparison.round(3),
        hide_index=True,
        use_container_width=True
    )

    metric = st.radio(
        "Métrique",
        ["mae", "rmse"],
        horizontal=True
    )

    fig = px.bar(
        comparison,
        x="model",
        y=metric,
        color="model",
        text_auto=".3f"
    )

    fig.update_layout(
        showlegend=False,
        xaxis_title="Modèle",
        yaxis_title=metric.upper() + " (µg/m³)"
    )

    st.plotly_chart(fig, use_container_width=True)

    days = st.slider(
        "Nombre de jours affichés",
        30, 365, 90
    )

    fig = px.line(
        evaluation.tail(days),
        x="ds",
        y=evaluation.columns[1:].tolist()
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Concentration (µg/m³)",
        legend_title="Modèles"
    )

    st.plotly_chart(fig, use_container_width=True)


st.sidebar.title("Air Quality Prediction")
st.sidebar.caption("Paris — France")

page = st.sidebar.radio(
    "Navigation",
    ["Prévisions", "Machine Learning", "Deep Learning"]
)

polluant = st.sidebar.selectbox(
    "Polluant",
    ["no2", "pm25"],
    format_func=lambda x: "NO₂" if x == "no2" else "PM2.5"
)

label = "NO₂" if polluant == "no2" else "PM2.5"
window = 30 if polluant == "no2" else 3

st.sidebar.divider()
st.sidebar.write("Horizon : J+1")
st.sidebar.write("Sources : Geod'air, Météo-France, Open-Meteo")
st.sidebar.caption("Jedha — AI Fullstack")


if page == "Prévisions":

    st.title("Prévisions de qualité de l'air")
    st.subheader(label + " — J+1")

    df = load_data()

    data, quality = prepare_dataset(
        df, REGRESSORS, polluant + "_value"
    )

    pollution = data.set_index("ds")["y"].asfreq("D").ffill()

    latest = pollution.index.max()

    c1, c2 = st.columns(2)

    c1.metric(
        "Dernière concentration disponible",
        f"{pollution.iloc[-1]:.2f} µg/m³"
    )

    c2.metric(
        "Dernière observation",
        latest.strftime("%d/%m/%Y")
    )

    fig = px.line(
        data.tail(30),
        x="ds",
        y="y",
        markers=True
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Concentration (µg/m³)"
    )

    st.plotly_chart(fig, use_container_width=True)

    mode = st.radio(
        "Mode de prédiction",
        ["Test historique", "Prévision de demain"]
    )

    if mode == "Test historique":  

        date = pd.Timestamp(
            st.date_input(
                "Date cible",
                value=pd.Timestamp("2025-11-29").date(),
                min_value=(data.ds.min() + pd.Timedelta(days=window)).date(),
                max_value=data.ds.max().date()
            )
        )

        if st.button("Lancer la prédiction"):

            selected = data.loc[data.ds == date]

            if selected.empty:

                st.warning("Données indisponibles pour cette date.")

            else:

                row = selected.iloc[0]

                dates = pd.date_range(
                    end=date - pd.Timedelta(days=1),
                    periods=window
                )

                values = pollution.reindex(dates).values
                meteo = row[REGRESSORS].values.astype(float)

                if np.isfinite(values).all():

                    try:

                        pred = predict_cnn(
                            values, meteo, polluant, window
                        )

                        c1, c2, c3 = st.columns(3)

                        c1.metric("Prédiction", f"{pred:.2f} µg/m³")
                        c2.metric("Valeur réelle", f"{row.y:.2f} µg/m³")
                        c3.metric("Erreur absolue", f"{abs(pred - row.y):.2f} µg/m³")

                        st.success("Prédiction réalisée via MLflow Serving.")
                        
                        if polluant == "no2":

                            pred_prophet = predict_prophet(date, meteo)

                            st.metric(
                                "Prédiction Prophet + météo",
                                f"{pred_prophet:.2f} µg/m³"
                        ) 

                    except requests.RequestException as error:

                        st.error(str(error))

                else:

                    st.warning("Historique de pollution incomplet.")

        st.caption("Ce test utilise la météo réellement observée.")

    else:

        now = pd.Timestamp.now(tz="UTC")
        today = now.tz_localize(None).normalize()
        target = today + pd.Timedelta(days=1)

        st.write("Date cible :", target.strftime("%d/%m/%Y"))

        if st.button("Prévoir demain"):

            if latest != today:

                st.warning(
                    "La concentration de pollution du jour "
                    "n'est pas encore disponible. "
                    "Une prévision stricte à J+1 est impossible."
                )

            else:

                try:

                    weather = load_weather()

                    meteo, retrieved = forecast_input(
                        weather, target, now
                    )

                    meteo = np.array(
                        [meteo[column] for column in REGRESSORS]
                    )

                    dates = pd.date_range(
                        end=today,
                        periods=window
                    )

                    values = pollution.reindex(dates).values

                    if np.isfinite(values).all():

                        pred = predict_cnn(
                            values, meteo, polluant, window
                        )

                        st.metric(
                            "Prévision J+1",
                            f"{pred:.2f} µg/m³"
                        )

                        st.caption("Météo récupérée le " + retrieved)

                    else:

                        st.warning("Historique incomplet.")

                except (ValueError, requests.RequestException) as error:

                    st.error(str(error))


elif page == "Machine Learning":

    st.title("Machine Learning — Prophet")
    st.subheader(label)

    if polluant == "no2":

        folder = artifacts / "prophet_mlflow"

        evaluation = pd.read_csv(folder / "evaluation.csv")
        comparison = pd.read_csv(folder / "comparison.csv")

        comparison["model"] = comparison["model"].replace({
            "baseline": "Prophet",
            "weather": "Prophet + météo"
        })

        show_results(evaluation, comparison)

        st.subheader("Comparaison Machine Learning / Deep Learning")

        cnn = pd.read_csv(
            artifacts / "cnn_mlflow" / "no2" / "comparison.csv"
        )

        cnn = cnn[cnn.model != "persistence"]

        benchmark = pd.concat(
            [comparison, cnn],
            ignore_index=True
        )

        benchmark["model"] = benchmark["model"].replace({
            "persistence": "Persistance",
            "cnn-no2-baseline": "CNN-LSTM",
            "cnn-no2-weather": "CNN-LSTM + météo"
        })

        st.dataframe(
            benchmark[["model", "mae", "rmse"]].round(3),
            hide_index=True
        )

        fig = px.bar(
            benchmark,
            x="model",
            y="mae",
            color="model",
            text_auto=".3f"
        )

        fig.update_layout(
            showlegend=False,
            xaxis_title="Modèle",
            yaxis_title="MAE (µg/m³)"
        )

        st.plotly_chart(fig, use_container_width=True)

        st.caption("Évaluation à J+1 avec météo observée.")

    else:

        st.info("Benchmark Prophet PM2.5 non disponible.")


elif page == "Deep Learning":

    st.title("Deep Learning — CNN-LSTM")
    st.subheader(label)

    folder = artifacts / "cnn_mlflow" / polluant

    evaluation = pd.read_csv(folder / "evaluation.csv")
    comparison = pd.read_csv(folder / "comparison.csv")

    baseline = comparison.loc[
        comparison.model == "cnn-" + polluant + "-baseline"
    ].iloc[0]

    weather = comparison.loc[
        comparison.model == "cnn-" + polluant + "-weather"
    ].iloc[0]

    gain = (1 - weather.mae / baseline.mae) * 100

    c1, c2, c3 = st.columns(3)

    c1.metric("MAE avec météo", f"{weather.mae:.3f}")
    c2.metric("R² avec météo", f"{weather.r2:.3f}")
    c3.metric("Gain grâce à la météo", f"{gain:.1f} %")

    show_results(evaluation, comparison)

    st.subheader("Architecture CNN-LSTM")

    st.graphviz_chart("""
    digraph {
        rankdir=LR;
        node [shape=box];

        Pollution -> CNN1 -> CNN2 -> LSTM -> Dropout;
        Dropout -> Concatenation;
        Meteo -> Concatenation;
        Concatenation -> Linear -> Prediction;
    }
    """)

    parameters = pd.DataFrame({
        "Paramètre": [
            "Fenêtre temporelle",
            "Filtres CNN",
            "Kernel size",
            "Unités LSTM",
            "Dropout",
            "Epochs",
            "Batch size",
            "Learning rate"
        ],
        "Valeur": [
            str(window) + " jours",
            "16 / 32",
            "3",
            "32",
            "0.2",
            "30",
            "32",
            "0.001"
        ]
    })

    st.dataframe(parameters, hide_index=True)

    st.caption(
        "Évaluation avec météo observée. "
        "Les performances avec météo prévisionnelle "
        "restent à mesurer."
    )

st.divider()
st.caption("Air Quality Prediction — Jedha AI Fullstack")
