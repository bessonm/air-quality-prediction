"""Convertit les blocs Mermaid en SVG sans modifier la source slides/index.md."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "index.md"
OUTPUT = ROOT / "assets/generated"
# Ne pas consommer les lignes vides qui séparent les diapositives Marp.
BLOCK = re.compile(r"^```mermaid[^\S\n]*\n(.*?)^```[^\S\n]*$", re.M | re.S)


def main():
    import os
    cli = ROOT.parent / "node_modules/.bin/mmdc"
    if not cli.exists():
        raise SystemExit("Mermaid CLI absent : lancer npm ci à la racine du dépôt.")
    browser = subprocess.check_output(["node", str(ROOT / "browser.mjs")], text=True).strip()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    count = 0
    with tempfile.TemporaryDirectory(prefix="slides-mermaid-") as temporary:
        config = Path(temporary) / "puppeteer.json"
        options = {"executablePath": browser}
        if os.getenv("CHROME_NO_SANDBOX") == "1":
            options["args"] = ["--no-sandbox"]
        config.write_text(json.dumps(options), encoding="utf-8")

        def render(match):
            nonlocal count
            count += 1
            stem = f"diagram-{count:02d}"
            source = OUTPUT / f"{stem}.mmd"
            svg = OUTPUT / f"{stem}.svg"
            source.write_text(match.group(1).strip() + "\n", encoding="utf-8")
            subprocess.run([
                str(cli), "-i", str(source), "-o", str(svg), "-b", "transparent",
                "-p", str(config), "-c", str(ROOT / "mermaid.json"), "-w", "1600",
            ], check=True, cwd=ROOT.parent)
            _, _, width, height = map(float, ET.parse(svg).getroot().attrib["viewBox"].split())
            scale = min(1100 / width, 280 / height)
            return f"![Diagramme {count} w:{int(width * scale)} h:{int(height * scale)}](assets/generated/{svg.name})"

        result = BLOCK.sub(render, SOURCE.read_text(encoding="utf-8"))
    (ROOT / "index.rendered.md").write_text(result, encoding="utf-8")
    print(f"{count} diagrammes générés ; index.rendered.md prêt pour Marp.")


if __name__ == "__main__":
    main()
