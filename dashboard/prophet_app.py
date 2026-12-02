"""Deux pages du MVP Prophet ; modèles figés et journées UTC."""
import os

import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="Prévision NO₂ — Prophet", page_icon="🌍")
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")


def call_api(path, method="GET"):
    response = requests.request(method, f"{API_URL}{path}", timeout=30)
    response.raise_for_status()
    return response.json()


def page(weather=False):
    st.title("Prévision NO₂ à Paris")
    st.caption("Prophet avec météo" if weather else "Prophet sans météo")
    try:
        health = call_api("/health")
        payload = call_api("/history")
    except (requests.RequestException, ValueError):
        st.error("API indisponible. Vérifiez le service FastAPI et rechargez cette page.")
        return
    name = "weather" if weather else "baseline"
    config = payload.get("models", {}).get(name)
    if weather and not config:
        st.warning("Le modèle météo n'est pas encore configuré.")
        return
    metadata = config["metadata"] if config else payload["metadata"]
    version = config["version"] if config else health["model_version"]
    st.caption(f"Modèle : {version} · Entraîné jusqu’au {metadata['train_end']}")
    st.caption(f"Dernière observation : {health['last_observation']} · Données : {health['data_version']}")
    st.info("Modèle figé : les nouvelles concentrations actualisent l'historique, sans réentraîner Prophet. Les journées sont définies en UTC.")
    tomorrow = True if weather else st.checkbox("Prévoir demain (même date que la page météo)", value=True)
    if health["data_age_days"] > 1:
        st.warning(f"Observations anciennes de {health['data_age_days']} jours : demain dépasse J+1 après la dernière observation.")
    history = pd.DataFrame(payload["observations"])
    st.subheader("Historique récent (µg/m³)")
    st.line_chart(history.set_index("date")[["concentration"]])
    if weather:
        st.caption("Variables utilisées : " + ", ".join(metadata["regressors"]))
    if st.button("Calculer la prévision J+1", type="primary"):
        try:
            path = "/predict/weather" if weather else f"/predict?tomorrow={str(tomorrow).lower()}"
            with st.spinner("Calcul de la prévision…"):
                prediction = call_api(path, "POST")
            st.metric(f"NO₂ prévu le {prediction['target_date']}", f"{prediction['prediction']:.2f} µg/m³")
            st.caption(f"Origine : {prediction['forecast_origin']} UTC · Délai depuis la dernière observation : {prediction['horizon_from_last_observation_days']} jours · Calcul : {prediction['latency_ms']} ms")
            if weather:
                st.caption(f"Prévisions météo récupérées le {prediction['weather_retrieved_at']}")
                st.dataframe(pd.DataFrame([{"Variable": k, "Valeur": v, "Unité": prediction['weather_units'][k]}
                                           for k, v in prediction['weather_variables'].items()]))
            st.download_button("Télécharger la prévision", pd.DataFrame([prediction]).to_csv(index=False), "forecast_no2.csv", "text/csv")
        except (requests.RequestException, ValueError) as exc:
            detail = "La prédiction a échoué. Vérifiez le service et les données."
            if isinstance(exc, requests.HTTPError) and exc.response is not None:
                try:
                    detail = exc.response.json().get("detail", detail)
                except ValueError:
                    pass
            st.error(detail)
    with st.expander("Évaluation et données"):
        evaluation = metadata["evaluation"]
        st.write(f"Évaluation du {evaluation['start']} au {evaluation['end']} ({evaluation['days']} observations communes).")
        st.dataframe(pd.DataFrame(evaluation["scores"]).T.rename(columns={"mae": "MAE (µg/m³)", "rmse": "RMSE (µg/m³)"}))
        st.caption(evaluation.get("limitations", "Évaluation initiale avec réentraînement quotidien, distincte du modèle figé servi ici."))
        st.write(f"ETL : {payload['etl']['daily_rows']} jours, {payload['etl']['rejected_rows']} lignes rejetées.")


st.navigation([
    st.Page(lambda: page(False), title="NO₂ sans météo", url_path="baseline", default=True),
    st.Page(lambda: page(True), title="NO₂ avec météo", url_path="weather"),
]).run()
