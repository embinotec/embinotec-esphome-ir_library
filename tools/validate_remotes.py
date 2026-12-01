#!/usr/bin/env python3
"""
Prueft die Struktur der IR-Bibliothek unter esphome/remote/.

Regeln:
  1. Layout:   esphome/remote/<HERSTELLER>/<HERSTELLER>-<remote>-<anzahl>btn.yaml
  2. Ordnername == HERSTELLER (Grossbuchstaben/Ziffern)
  3. Zu jeder YAML gibt es ein gleichnamiges Bild  <name>.webp  (WebP, 600x800 px)
  4. Kein .webp ohne passende YAML
  5. YAML ist lesbar und enthaelt eine `button:`-Liste
  6. Anzahl der Buttons == <anzahl> im Dateinamen
  7. Jeder Button hat platform, name und on_press; Namen sind je Datei eindeutig
  8. Doppelte IR-Codes innerhalb einer Datei erzeugen eine Warnung

Aufruf:  python3 tools/validate_remotes.py [esphome/remote]
Ausgabe als GitHub-Annotations (::error / ::warning), Exit-Code 1 bei Fehlern.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml
from PIL import Image

IMG_SIZE = (600, 800)  # Breite x Hoehe
NAME_RE = re.compile(r"^(?P<mfr>[A-Z0-9]+)-(?P<remote>[A-Za-z0-9_]+)-(?P<n>\d+)btn$")

errors = 0


def error(path, msg):
    global errors
    errors += 1
    print(f"::error file={path}::{msg}")


def warning(path, msg):
    print(f"::warning file={path}::{msg}")


class Loader(yaml.SafeLoader):
    """Ignoriert ESPHome-Tags wie !secret, !include, !lambda."""


Loader.add_multi_constructor("!", lambda loader, suffix, node: None)


def check_yaml(path, expected_count):
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=Loader)
    except yaml.YAMLError as e:
        error(path, f"YAML nicht lesbar: {str(e).splitlines()[0]}")
        return
    if not isinstance(data, dict) or not isinstance(data.get("button"), list):
        error(path, "Top-Level-Schluessel `button:` (Liste) fehlt")
        return

    buttons = data["button"]
    if len(buttons) != expected_count:
        error(path, f"Dateiname nennt {expected_count} Buttons, in der Datei stehen {len(buttons)}")

    names, codes = Counter(), {}
    for i, b in enumerate(buttons, 1):
        if not isinstance(b, dict):
            error(path, f"Button {i}: kein Mapping")
            continue
        for key in ("platform", "name", "on_press"):
            if key not in b:
                error(path, f"Button {i}: Schluessel `{key}` fehlt")
        name = str(b.get("name", f"#{i}"))
        names[name] += 1
        sig = json.dumps(b.get("on_press"), sort_keys=True, default=str)
        codes.setdefault(sig, []).append(name)

    for name, n in names.items():
        if n > 1:
            error(path, f"Button-Name `{name}` kommt {n}x vor (ESPHome verbietet doppelte Namen)")
    for sig, used in codes.items():
        if len(used) > 1:
            warning(path, f"Gleicher IR-Code bei mehreren Buttons: {', '.join(used)}")


def check_image(path):
    if not path.exists():
        error(path, "Zugehoeriges Bild fehlt (gleicher Name, Endung .webp)")
        return
    try:
        with Image.open(path) as img:
            fmt, size = img.format, img.size
    except Exception as e:  # noqa: BLE001
        error(path, f"Bild nicht lesbar: {e}")
        return
    if fmt != "WEBP":
        error(path, f"Bildformat ist {fmt}, erwartet WEBP")
    if size >= IMG_SIZE:
        error(path, f"Bildgroesse ist {size[0]}x{size[1]}, erwartet {IMG_SIZE[0]}x{IMG_SIZE[1]}")


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "esphome/remote")
    if not root.is_dir():
        print(f"::error::Ordner {root} existiert nicht")
        return 1

    yaml_files = sorted(p for p in root.rglob("*") if p.suffix.lower() in (".yaml", ".yml"))
    image_files = {p for p in root.rglob("*") if p.suffix.lower() == ".webp"}
    expected_images = set()

    for path in yaml_files:
        rel = path.relative_to(root)
        if path.suffix != ".yaml":
            error(path, "Endung muss .yaml sein (nicht .yml)")
            continue
        if len(rel.parts) != 2:
            error(path, "Erwartet esphome/remote/<HERSTELLER>/<datei>.yaml (genau ein Unterordner)")
            continue
        m = NAME_RE.match(path.stem)
        if not m:
            error(path, "Dateiname muss <HERSTELLER>-<remote>-<anzahl>btn.yaml lauten "
                        "(Hersteller GROSS, z. B. OSRAM-LIGHT-24btn.yaml)")
            continue
        if rel.parts[0] != m["mfr"]:
            error(path, f"Ordner `{rel.parts[0]}` passt nicht zum Hersteller `{m['mfr']}` im Dateinamen")

        img = path.with_suffix(".webp")
        expected_images.add(img)
        check_image(img)
        check_yaml(path, int(m["n"]))

    for orphan in sorted(image_files - expected_images):
        error(orphan, "Bild ohne passende YAML-Datei")

    print(f"{len(yaml_files)} Remote-Dateien geprueft, {errors} Fehler.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
