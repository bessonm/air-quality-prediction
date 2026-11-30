
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px

# ==================================================
# CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Air Quality Prediction",
    page_icon="🌍",
    layout="wide"
)

ROOT = Path(__file__).resolve().parent

while not (ROOT / ".git").exists():
    if ROOT == ROOT.parent:
        raise RuntimeError("Racine Git introuvable")
    ROOT = ROOT.parent
ARTIFACTS = ROOT / "artifacts" / "cnn_lstm"
FORECAST_DIR = ARTIFACTS / "forecast"

LABELS = {
    "NO2": "NO₂",
    "PM25": "PM2.5"
}

MODELS = {
    "NO2": "CNN-LSTM Reference",
    "PM25": "CNN-LSTM Optimized"
}

COLORS = {
    "NO2": "#2563eb",
    "PM25": "#059669"
}

# ==================================================
# DATA LOADING
# ==================================================

@st.cache_data
def load_data():

    benchmark = pd.read_csv(
        FORECAST_DIR / "benchmark_multihorizon.csv"
    )

    coverage = pd.read_csv(
        FORECAST_DIR / "prediction_coverage.csv"
    )

    forecasts = {
        name: pd.read_csv(
            FORECAST_DIR / f"{name}_forecast.csv"
        )
        for name in ["NO2", "PM25"]
    }

    return benchmark, coverage, forecasts


try:
    benchmark, coverage, forecasts = load_data()

except FileNotFoundError as error:

    st.error(
        f"Missing forecast artifact: {error.filename}"
    )

    st.info(
        "Run notebook 009 before launching the dashboard."
    )

    st.stop()


# ==================================================
# J+1 MODEL COMPARISON
# ==================================================

comparison = pd.DataFrame([
    ["NO2", "Persistence", 5.7053, 7.704],
    ["NO2", "Prophet", 6.25, 8.34],
    ["NO2", "XGBoost", 5.19, 6.86],
    ["NO2", "Prophet + XGBoost", 4.86, 6.57],
    ["NO2", "CNN-LSTM Reference", 5.0999, 6.773],
    ["NO2", "CNN-LSTM Optimized", 5.1303, 6.818],

    ["PM25", "Persistence", 3.133, 4.680],
    ["PM25", "Prophet", 4.68, 6.76],
    ["PM25", "XGBoost", 3.08, 4.43],
    ["PM25", "Prophet + XGBoost", 3.06, 4.45],
    ["PM25", "CNN-LSTM Reference", 3.103, 4.433],
    ["PM25", "CNN-LSTM Optimized", 3.0266, 4.329]

], columns=["Pollutant", "Model", "MAE", "RMSE"])

comparison["MSE"] = comparison["RMSE"] ** 2


# ==================================================
# SIDEBAR
# ==================================================

with st.sidebar:

    st.title("Air Quality")

    st.caption("Paris — France")

    st.divider()

    pollutant = st.selectbox(
        "Pollutant",
        ["NO2", "PM25"],
        format_func=lambda x: LABELS[x]
    )

    horizon = st.slider(
        "Forecast horizon",
        min_value=1,
        max_value=7,
        value=7
    )

    confidence = st.selectbox(
        "Prediction interval",
        [80, 95],
        index=1,
        format_func=lambda x: f"{x}%"
    )

    st.divider()

    st.markdown("### Selected model")
    st.write(MODELS[pollutant])

    st.markdown("### Data source")
    st.write("Geod'air — Paris")
    st.write("Historical data: 2015–2026")

    st.divider()

    st.caption(
        "Jedha — AI Fullstack Capstone Project"
    )


# ==================================================
# HEADER
# ==================================================

st.title("🌍 Air Quality Prediction")

st.markdown(
    "Daily pollutant concentration forecasting "
    "using hybrid machine learning and deep learning."
)

st.caption(
    "Historical-data demonstrator · "
    "Recursive forecasting · No weather inputs"
)

st.divider()

forecast = forecasts[pollutant].copy()

forecast = forecast[
    forecast["Horizon"] <= horizon
]

metrics = benchmark[
    benchmark["Pollutant"] == pollutant
].copy()

coverage_selected = coverage[
    coverage["Pollutant"] == pollutant
].copy()

model_metrics = metrics[
    metrics["Model"] == "CNN-LSTM"
]

color = COLORS[pollutant]

tabs = st.tabs([
    "📈 Forecast",
    "🏆 Model comparison",
    "📊 Multi-horizon evaluation",
    "🎯 Uncertainty",
    "🧠 Architecture & optimization"
])


# ==================================================
# TAB 1 — FORECAST
# ==================================================

with tabs[0]:

    st.subheader(
        f"{LABELS[pollutant]} concentration forecast"
    )

    first = forecast.iloc[0]
    last = forecast.iloc[-1]

    selected_metrics = model_metrics[
        model_metrics["Horizon"] == horizon
    ].iloc[0]

    selected_coverage = coverage_selected[
        (coverage_selected["Horizon"] == horizon)
        & (
            coverage_selected["Nominal_coverage"]
            == confidence
        )
    ].iloc[0]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Forecast D+1",
        f"{first['Prediction']:.2f} µg/m³"
    )

    c2.metric(
        f"Forecast D+{horizon}",
        f"{last['Prediction']:.2f} µg/m³"
    )

    c3.metric(
        f"RMSE D+{horizon}",
        f"{selected_metrics['RMSE']:.2f} µg/m³"
    )

    c4.metric(
        "Observed interval coverage",
        f"{selected_coverage['Observed_coverage']:.1f}%"
    )

    fig = go.Figure()

    for level, opacity in [
        (95, 0.12),
        (80, 0.25)
    ]:

        if level > confidence:
            continue

        fig.add_trace(go.Scatter(
            x=forecast["Horizon"],
            y=forecast[f"Upper_{level}"],
            mode="lines",
            line=dict(width=0),
            showlegend=False,
            hoverinfo="skip"
        ))

        fig.add_trace(go.Scatter(
            x=forecast["Horizon"],
            y=forecast[f"Lower_{level}"],
            mode="lines",
            line=dict(width=0),
            fill="tonexty",
            fillcolor=f"rgba(59,130,246,{opacity})",
            name=f"{level}% prediction interval"
        ))

    fig.add_trace(go.Scatter(
        x=forecast["Horizon"],
        y=forecast["Prediction"],
        mode="lines+markers",
        line=dict(color=color, width=3),
        marker=dict(size=9),
        name=MODELS[pollutant]
    ))

    fig.update_layout(
        height=480,
        xaxis_title="Forecast horizon",
        yaxis_title="Concentration (µg/m³)",
        hovermode="x unified",
        legend=dict(orientation="h"),
        margin=dict(t=30)
    )

    fig.update_xaxes(
        tickmode="array",
        tickvals=list(range(1, horizon + 1)),
        ticktext=[
            f"D+{h}"
            for h in range(1, horizon + 1)
        ]
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Daily forecast")

    table = forecast[[
        "Horizon",
        "Prediction",
        f"Lower_{confidence}",
        f"Upper_{confidence}"
    ]].copy()

    table.columns = [
        "Day",
        "Prediction (µg/m³)",
        "Lower bound",
        "Upper bound"
    ]

    st.dataframe(
        table.round(2),
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "Download forecast CSV",
        forecast.to_csv(index=False),
        file_name=f"{pollutant}_forecast.csv",
        mime="text/csv"
    )

    st.info(
        "Forecasts start after the last available "
        "historical observation, not necessarily today. "
        "Prediction intervals are empirically calibrated."
    )


# ==================================================
# TAB 2 — MODEL COMPARISON
# ==================================================

with tabs[1]:

    st.subheader("One-day-ahead model benchmark")

    metric = st.radio(
        "Evaluation metric",
        ["MAE", "RMSE", "MSE"],
        horizontal=True,
        key="comparison_metric"
    )

    data = comparison[
        comparison["Pollutant"] == pollutant
    ].sort_values(metric).copy()

    baseline = data.loc[
        data["Model"] == "Persistence", metric
    ].iloc[0]

    data["Gain (%)"] = (
        1 - data[metric] / baseline
    ) * 100

    best = data.iloc[0]

    c1, c2, c3 = st.columns(3)

    c1.metric("Best model", best["Model"])

    c2.metric(
        f"Best {metric}",
        f"{best[metric]:.2f}"
    )

    c3.metric(
        "Improvement vs persistence",
        f"{best['Gain (%)']:.1f}%"
    )

    fig = px.bar(
        data,
        x=metric,
        y="Model",
        orientation="h",
        color="Model",
        text_auto=".2f"
    )

    fig.update_layout(
        height=420,
        showlegend=False,
        yaxis=dict(autorange="reversed")
    )

    st.plotly_chart(fig, use_container_width=True)

    st.dataframe(
        data.round(3),
        use_container_width=True,
        hide_index=True
    )

    st.markdown(
        "[Prophet / XGBoost source notebook]"
        "(https://github.com/bessonm/"
        "air-quality-prediction/blob/main/"
        "notebooks/eda/"
        "003-prophet_xgboost_no2_pm25.ipynb)"
    )

    st.warning(
        "Training protocols differ between model families. "
        "Prophet and XGBoost metrics come from the team "
        "notebook. Their MSE values are estimated from "
        "rounded RMSE values."
    )


# ==================================================
# TAB 3 — MULTI-HORIZON EVALUATION
# ==================================================

with tabs[2]:

    st.subheader("Recursive forecasting performance")

    selected_metric = st.radio(
        "Evaluation metric",
        ["MAE", "RMSE", "MSE", "R2"],
        horizontal=True,
        key="horizon_metric"
    )

    fig = px.line(
        metrics,
        x="Horizon",
        y=selected_metric,
        color="Model",
        markers=True,
        color_discrete_map={
            "CNN-LSTM": color,
            "Persistence": "#94a3b8"
        }
    )

    fig.update_layout(
        height=450,
        hovermode="x unified"
    )

    fig.update_xaxes(dtick=1)

    if selected_metric == "R2":
        fig.add_hline(
            y=0,
            line_dash="dash"
        )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("MSE improvement over persistence")

    fig_gain = px.bar(
        model_metrics,
        x="Horizon",
        y="Gain (%)",
        text_auto=".1f",
        color_discrete_sequence=[color]
    )

    fig_gain.update_layout(height=350)
    fig_gain.update_xaxes(dtick=1)

    st.plotly_chart(
        fig_gain,
        use_container_width=True
    )

    st.dataframe(
        metrics.round(4),
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Multi-horizon evaluation uses recursive "
        "predictions without future observed values."
    )


# ==================================================
# TAB 4 — UNCERTAINTY
# ==================================================

with tabs[3]:

    st.subheader("Prediction interval reliability")

    fig = go.Figure()

    for level, interval_color in [
        (80, "#2563eb"),
        (95, "#16a34a")
    ]:

        data = coverage_selected[
            coverage_selected["Nominal_coverage"]
            == level
        ]

        fig.add_trace(go.Scatter(
            x=data["Horizon"],
            y=data["Observed_coverage"],
            mode="lines+markers",
            name=f"Observed coverage — {level}%",
            line=dict(
                color=interval_color,
                width=3
            )
        ))

        fig.add_hline(
            y=level,
            line_dash="dash",
            line_color=interval_color,
            opacity=0.5
        )

    fig.update_layout(
        height=450,
        xaxis_title="Forecast horizon",
        yaxis_title="Coverage (%)",
        yaxis_range=[0, 105],
        hovermode="x unified"
    )

    fig.update_xaxes(dtick=1)

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Prediction interval width")

    width_fig = px.line(
        coverage_selected,
        x="Horizon",
        y="Mean_width",
        color=coverage_selected[
            "Nominal_coverage"
        ].astype(str),
        markers=True,
        labels={
            "color": "Nominal coverage (%)",
            "Mean_width": "Mean width (µg/m³)"
        }
    )

    st.plotly_chart(
        width_fig,
        use_container_width=True
    )

    st.dataframe(
        coverage_selected.round(2),
        use_container_width=True,
        hide_index=True
    )

    st.markdown("""
    ### Methodology

    - Recursive forecasts from D+1 to D+7.
    - Residual quantiles estimated on validation data.
    - Independent intervals for each forecast horizon.
    - Empirical coverage measured on test data.
    - Nominal coverage does not guarantee future coverage.
    """)


# ==================================================
# TAB 5 — ARCHITECTURE & OPTIMIZATION
# ==================================================

with tabs[4]:

    st.subheader("CNN-LSTM architecture")

    st.graphviz_chart("""
    digraph {
        rankdir=LR;
        node [shape=box, style=rounded];

        Input [label="Historical concentrations"];
        CNN1 [label="Conv1D + ReLU"];
        CNN2 [label="Conv1D + ReLU"];
        LSTM [label="LSTM"];
        Dropout [label="Dropout"];
        Linear [label="Linear layer"];
        Output [label="D+1 prediction"];

        Input -> CNN1 -> CNN2 -> LSTM;
        LSTM -> Dropout -> Linear -> Output;
    }
    """)

    st.markdown("### Selected configurations")

    configurations = pd.DataFrame({
        "Parameter": [
            "Model",
            "Input window",
            "CNN channels",
            "Kernel size",
            "LSTM hidden size",
            "LSTM layers",
            "Dropout"
        ],
        "NO2": [
            "Reference",
            "30 days",
            "16 / 32",
            "3",
            "32",
            "1",
            "0.20"
        ],
        "PM25": [
            "Optimized",
            "3 days",
            "16 / 16",
            "3",
            "32",
            "2",
            "0.364"
        ]
    })

    st.dataframe(
        configurations,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Optuna hyperparameter optimization")

    c1, c2, c3 = st.columns(3)

    c1.metric("Trials per pollutant", "30")
    c2.metric("NO₂ validation MSE gain", "1.66%")
    c3.metric("PM2.5 validation MSE gain", "4.45%")

    optimization = pd.DataFrame({
        "Pollutant": ["NO2", "PM25"],
        "Reference": [0.2611297, 0.2345562],
        "Optimized": [0.2567986, 0.2241271]
    })

    optimization = optimization.melt(
        id_vars="Pollutant",
        var_name="Model",
        value_name="Validation MSE"
    )

    fig = px.bar(
        optimization,
        x="Pollutant",
        y="Validation MSE",
        color="Model",
        barmode="group",
        text_auto=".4f"
    )

    st.plotly_chart(fig, use_container_width=True)

    st.markdown("""
    ### Technical stack

    - Python, NumPy and Pandas
    - PyTorch and CUDA
    - Optuna hyperparameter optimization
    - MLflow experiment tracking
    - Scikit-learn evaluation
    - Streamlit and Plotly visualization

    ### Current limitations

    - Univariate forecasting without weather variables.
    - Recursive error propagation.
    - Limited anticipation of pollution peaks.
    - Empirical prediction intervals.
    - Static historical forecast artifacts.

    ### Future improvements

    - Weather-based multivariate forecasting.
    - Direct multi-horizon neural networks.
    - Automated data ingestion.
    - Cloud deployment and production monitoring.
    """)


# ==================================================
# FOOTER
# ==================================================

st.divider()

st.caption(
    "Air Quality Prediction — Jedha Capstone Project "
    "| CNN-LSTM · Prophet · XGBoost · Optuna · MLflow"
)
