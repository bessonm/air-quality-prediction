"""Public dashboard: predictions from an explicitly deployed MLflow release."""
import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title='AirRoute — prévisions', page_icon='🌍', layout='wide')
st.title('AirRoute — qualité de l’air à Paris')
st.caption('Prophet + XGBoost · Prévision journalière J+1 · NO₂ et PM2.5')
release_dir = Path(os.getenv('AIRROUTE_RELEASE_DIR', '/models'))
manifest_path = release_dir / 'manifest.json'
if not manifest_path.is_file():
    st.info('Aucun modèle déployé. Lancez le pipeline de données et d’entraînement, puis déployez sa release.')
    st.stop()


@st.cache_resource(max_entries=2)
def load_model(path, release_id):
    import mlflow
    return mlflow.pyfunc.load_model(path)


try:
    release = json.loads(manifest_path.read_text())
    pollutant = st.sidebar.selectbox('Polluant', ['NO2', 'PM25'],
                                    format_func=lambda value: {'NO2': 'NO₂', 'PM25': 'PM2.5'}[value])
    spec = release['models'][pollutant]
    history = pd.DataFrame(spec['history'])
    st.subheader(f"{'NO₂' if pollutant == 'NO2' else 'PM2.5'} — moyenne des stations parisiennes")
    last_date = pd.Timestamp(history['date'].iloc[-1])
    st.write(f"Dernière observation : {last_date.date()} · Version du modèle : {spec['version']}")
    if (pd.Timestamp.now().normalize() - last_date).days > 2:
        st.warning('Les données sont anciennes : la prévision concerne le lendemain de la dernière observation, pas demain.')
    st.line_chart(history.set_index('date')['value'], y_label='µg/m³')
    if st.button('Calculer la prévision J+1', type='primary'):
        with st.spinner('Exécution du modèle…'):
            model = load_model(str(release_dir / spec['local_path']), release['release_id'])
            forecast = model.predict(history)
        st.metric(f"Prévision pour le {forecast['date'].iloc[0]}", f"{forecast['prediction'].iloc[0]:.2f} µg/m³")
        st.dataframe(forecast, hide_index=True)
        st.download_button('Télécharger la prévision', forecast.to_csv(index=False),
                           file_name=f'{pollutant}-prediction.csv', mime='text/csv')
    with st.expander('Évaluation et provenance'):
        st.write('Évaluation J+1 sur une période chronologique réservée ; le modèle final est ensuite réentraîné sur l’historique disponible.')
        st.json(spec['metrics'])
        st.caption(f"Run MLflow : {spec['run_id']} · Release : {release['release_id']} · Code : {release['git_revision']}")
        st.caption('Ces mesures sont recalculées à chaque entraînement. Elles ne reproduisent pas nécessairement les scores du notebook.')
except Exception as error:
    st.error('Impossible de charger le modèle ou de calculer la prévision. Vérifiez la release déployée.')
    # Details stay in operational logs instead of exposing host paths to the public UI.
    import logging
    logging.exception('Dashboard inference failed: %s', type(error).__name__)
