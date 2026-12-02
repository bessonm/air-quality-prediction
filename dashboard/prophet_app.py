"""Interface MVP indépendante du dashboard d'expérimentations."""
import os

import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="Prévision NO₂ — Prophet", page_icon="🌍")
st.title("Prévision NO₂ à Paris")
st.caption("MVP · Prophet figé sans météo · Moyenne des stations retenues")
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")


def call_api(path, method="GET"):
    response = requests.request(method, f"{API_URL}{path}", timeout=30)
    response.raise_for_status()
    return response.json()


try:
    health = call_api("/health")
    payload = call_api("/history")
except (requests.RequestException, ValueError):
    st.error("API indisponible. Démarrez FastAPI et vérifiez API_URL, puis rechargez cette page.")
    st.stop()

st.caption(f"Modèle : {health['model_version']} · Entraîné jusqu’au {health['training_end']}")
st.caption(f"Données : {health['data_version']} · Dernière observation : {health['last_observation']}")
st.info("Le modèle reste figé : il prédit la date suivant la dernière observation. Les nouvelles concentrations actualisent le graphique, mais ne modifient pas la prévision pour une date donnée.")
if health["data_age_days"] > 1:
    st.warning(f"Données anciennes ({health['data_age_days']} jours). La prévision concerne le lendemain de la dernière observation, pas demain.")

history = pd.DataFrame(payload["observations"])
st.subheader("Historique récent (µg/m³)")
st.line_chart(history.set_index("date")[["concentration"]])

if st.button("Calculer la prévision J+1", type="primary"):
    try:
        with st.spinner("Calcul de la prévision…"):
            prediction = call_api("/predict", "POST")
        st.metric(f"NO₂ prévu le {prediction['target_date']}", f"{prediction['prediction']:.2f} µg/m³")
        st.caption(f"Calcul API : {prediction['latency_ms']} ms")
        st.download_button("Télécharger la prévision", pd.DataFrame([prediction]).to_csv(index=False), "forecast_no2.csv", "text/csv")
    except (requests.RequestException, ValueError):
        st.error("La prédiction a échoué. Vérifiez les logs de l'API puis réessayez.")

with st.expander("Évaluation et données"):
    evaluation = payload["metadata"]["evaluation"]
    st.write(f"Évaluation J+1 du {evaluation['start']} au {evaluation['end']} ({evaluation['days']} jours).")
    st.dataframe(pd.DataFrame(evaluation["scores"]).T.rename(columns={"mae": "MAE (µg/m³)", "rmse": "RMSE (µg/m³)"}))
    st.caption("Évaluation initiale avec réentraînement quotidien, distincte du modèle figé servi ici. Ce court contrôle ne mesure pas sa qualité actuelle. Prophet peut être moins bon que la persistance.")
    st.write(f"ETL : {payload['etl']['daily_rows']} jours, {payload['etl']['rejected_rows']} lignes rejetées.")
    st.caption("Moyenne des stations par heure, puis moyenne quotidienne. Journées partiellement couvertes conservées ; aucune imputation.")
