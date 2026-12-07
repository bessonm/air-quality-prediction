"""Reproduit le graphique du manifeste MLflow (branche test)."""
from pathlib import Path
import matplotlib.pyplot as plt
root = Path(__file__).resolve().parent
labels = ['Persistance', 'Prophet sans météo', 'Prophet avec météo']
values = [5.891929012345679, 6.407841453832098, 4.531799744382819]
fig, ax = plt.subplots(figsize=(11, 3.2), layout='constrained')
fig.patch.set_facecolor('#f8fafc')
ax.set_facecolor('#f8fafc')
bars = ax.barh(labels, values, color=['#64748b', '#2563eb', '#16803d'], height=.52)
ax.invert_yaxis(); ax.set_xlim(0, 7.6)
ax.bar_label(bars, labels=[f'{v:.2f}'.replace('.', ',') for v in values], padding=9, fontsize=19, fontweight='bold', color='#10243a')
ax.set_xlabel('MAE (µg/m³) — plus faible = meilleur', fontsize=13)
ax.tick_params(axis='y', labelsize=16, length=0)
ax.tick_params(axis='x', labelsize=11, length=0)
ax.spines[['top','right','left']].set_visible(False)
ax.grid(axis='x', alpha=.15); ax.set_axisbelow(True)
out = root/'assets/generated/mae-mvp.png'; out.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(out, dpi=160); plt.close(fig)

# Carte existante : recadrage de la carte administrative pour le panneau droit.
# Les contours géographiques ne sont pas un diagramme Mermaid.
import cairosvg
import xml.etree.ElementTree as ET
svg = ET.parse(root/'assets/paris-stations.svg')
svgroot = svg.getroot()
svgroot.set('viewBox', '12 2 500 278')
svgroot.set('width', '1000'); svgroot.set('height', '556')
# Les quatre arrondissements sont colorés et numérotés sur la carte.
for child in list(svgroot):
    if child.get('class') == 'legend':
        svgroot.remove(child)
cairosvg.svg2png(bytestring=ET.tostring(svgroot), write_to=str(root/'assets/generated/paris-stations.png'))
