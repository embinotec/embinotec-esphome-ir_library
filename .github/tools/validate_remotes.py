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
  9. Jeder Button hat `id`, `device_id` und `web_server: sorting_group_id`
 10. Diese IDs bestehen nur aus Kleinbuchstaben, Ziffern und Unterstrichen (keine Bindestriche),
     beginnen mit einem Buchstaben und sind in der ganzen Bibliothek eindeutig
     (`id` je Button; `device_id` und `sorting_group_id` je Remote-Datei)
 11. `light:` (optional) braucht dieselben IDs wie ein Button; `output`, `script` und `globals`
     brauchen eine gueltige, bibliotheksweit eindeutige `id`
 12. Warnungen: mehrere device_id oder sorting_group_id in einer Datei, device_id weicht vom
     Dateinamen ab (erwartet: Dateiname in Kleinbuchstaben, "-" durch "_" ersetzt),
     sorting_group_id ist nicht <device_id>_sorting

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
ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")

## Wert -> Liste der Fundstellen, fuer die Pruefung auf Eindeutigkeit ueber alle Dateien
REGISTRY = {"id": {}, "device_id": {}, "sorting_group_id": {}}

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


def check_ident(path, where, label, value):
    """Prueft eine ID (nur a-z, 0-9, _; beginnt mit Buchstabe). Gibt True zurueck, wenn gueltig."""
    if value is None or value == "":
        error(path, f"{where}: `{label}` fehlt")
        return False
    if not isinstance(value, str):
        error(path, f"{where}: `{label}` muss ein Text sein, ist aber {value!r}")
        return False
    if "-" in value:
        error(path, f"{where}: `{label}: {value}` enthält Bindestriche, nur Unterstriche erlaubt "
                    f"(Vorschlag: {value.replace('-', '_')})")
        return False
    if not ID_RE.match(value):
        error(path, f"{where}: `{label}: {value}` ungültig, erlaubt sind Kleinbuchstaben, Ziffern "
                    "und Unterstriche, beginnend mit einem Buchstaben")
        return False
    return True


ID_LABELS = {"id": "id", "device_id": "device_id", "sorting_group_id": "web_server: sorting_group_id"}


def check_entity_ids(path, where, item, name, file_ids):
    """id, device_id und web_server.sorting_group_id einer Entity (Button, Light) pruefen und registrieren."""
    ws = item.get("web_server")
    found = {
        "id": item.get("id"),
        "device_id": item.get("device_id"),
        "sorting_group_id": ws.get("sorting_group_id") if isinstance(ws, dict) else None,
    }
    if not isinstance(ws, dict):
        error(path, f"{where}: `web_server:` mit `sorting_group_id` fehlt")
    for key, value in found.items():
        if check_ident(path, where, ID_LABELS[key], value):
            REGISTRY[key].setdefault(value, []).append((path, name))
            file_ids[key].add(value)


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
    file_ids = {"id": set(), "device_id": set(), "sorting_group_id": set()}
    for i, b in enumerate(buttons, 1):
        if not isinstance(b, dict):
            error(path, f"Button {i}: kein Mapping")
            continue
        for key in ("platform", "name", "on_press"):
            if key not in b:
                error(path, f"Button {i}: Schluessel `{key}` fehlt")
        name = str(b.get("name", f"#{i}"))
        names[name] += 1

        check_entity_ids(path, f"Button {i} ({name})", b, name, file_ids)
        sig = json.dumps(b.get("on_press"), sort_keys=True, default=str)
        codes.setdefault(sig, []).append(name)

    ## Weitere Komponenten der Datei: Lights brauchen dieselben IDs wie Buttons (gleiches Sub-Geraet,
    ## gleiche Sortiergruppe). Fuer output, script und globals genuegt eine gueltige, eindeutige id.
    for section in ("light", "output", "script", "globals"):
        for j, item in enumerate(data.get(section) or [], 1):
            if not isinstance(item, dict):
                continue
            label = str(item.get("name", item.get("id", f"#{j}")))
            where = f"{section} {j} ({label})"
            if section == "light":
                check_entity_ids(path, where, item, f"light: {label}", file_ids)
            elif check_ident(path, where, "id", item.get("id")):
                REGISTRY["id"].setdefault(item["id"], []).append((path, f"{section}: {label}"))

    ## Eine Remote-Datei = ein Sub-Geraet mit einer Sortiergruppe
    expected_dev = path.stem.lower().replace("-", "_")
    for key in ("device_id", "sorting_group_id"):
        if len(file_ids[key]) > 1:
            warning(path, f"Mehrere `{key}` in einer Datei: {', '.join(sorted(file_ids[key]))}")
    for dev in file_ids["device_id"]:
        if dev != expected_dev:
            warning(path, f"device_id `{dev}` weicht vom Dateinamen ab (erwartet: `{expected_dev}`)")
    for grp in file_ids["sorting_group_id"]:
        if file_ids["device_id"] and grp not in {d + "_sorting" for d in file_ids["device_id"]}:
            warning(path, f"sorting_group_id `{grp}` sollte `<device_id>_sorting` lauten")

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
    if size != IMG_SIZE:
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

    ## IDs muessen in der ganzen Bibliothek eindeutig sein, sonst kollidieren Packages in einer Config
    for key, label in (("id", "id"), ("device_id", "device_id"), ("sorting_group_id", "sorting_group_id")):
        for value, users in sorted(REGISTRY[key].items()):
            if key == "id":
                clash = len(users) > 1
            else:
                clash = len({u[0] for u in users}) > 1       # gleiche ID in mehreren Dateien
            if clash:
                where = ", ".join(f"{u[0].name} ({u[1]})" for u in users[:4])
                for file in sorted({u[0] for u in users}):
                    error(file, f"`{label}: {value}` ist nicht eindeutig, auch in: {where}")

    for orphan in sorted(image_files - expected_images):
        error(orphan, "Bild ohne passende YAML-Datei")

    print(f"{len(yaml_files)} Remote-Dateien geprueft, {errors} Fehler.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
