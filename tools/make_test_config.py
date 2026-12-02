#!/usr/bin/env python3
"""
Erzeugt eine minimale ESPHome-Test-Config fuer eine Remote-Datei.

Die Remote-Dateien verweisen auf Dinge, die ihre Config bereitstellen muss:
  - device_id: <id>                      -> esphome: devices: (mit relation, ab ESPHome 2026.11 Pflicht)
  - web_server: sorting_group_id: <id>   -> web_server: sorting_groups:
  - web_server: (irgendein Eintrag)      -> Komponente web_server
Das Skript liest die Datei, sammelt diese IDs und deklariert sie in der Test-Config.
Was die Remote-Datei selbst deklariert, wird nicht doppelt eingetragen.

Aufruf:  python3 tools/make_test_config.py <remote.yaml> <ausgabe.yaml>
"""
import json
import sys
from pathlib import Path

import yaml


class Loader(yaml.SafeLoader):
    """Ignoriert ESPHome-Tags wie !secret, !include, !lambda."""


Loader.add_multi_constructor("!", lambda loader, suffix, node: None)


def ids_of(items):
    return {i.get("id") for i in items or [] if isinstance(i, dict)}


def main(remote, out):
    remote = Path(remote)
    data = yaml.load(remote.read_text(encoding="utf-8"), Loader=Loader) or {}

    devices, groups, needs_web = [], [], False
    for b in data.get("button") or []:
        if not isinstance(b, dict):
            continue
        dev = b.get("device_id")
        if isinstance(dev, str) and dev not in devices:
            devices.append(dev)
        ws = b.get("web_server")
        if isinstance(ws, dict):
            needs_web = True
            grp = ws.get("sorting_group_id")
            if isinstance(grp, str) and grp not in groups:
                groups.append(grp)

    # Bereits in der Remote-Datei deklariertes nicht doppelt anlegen
    own_devices = ids_of((data.get("esphome") or {}).get("devices"))
    own_groups = ids_of((data.get("web_server") or {}).get("sorting_groups"))
    devices = [d for d in devices if d not in own_devices]
    groups = [g for g in groups if g not in own_groups]

    esphome = {"name": "ir-test"}
    if devices:
        esphome["devices"] = [{"id": d, "name": d, "relation": "via"} for d in devices]

    cfg = {
        "substitutions": {"ir_prefix": "TEST"},
        "esphome": esphome,
        "esp32": {
            "board": "esp32-c3-devkitm-1",
            "framework": {"type": "esp-idf"},
        },
        "remote_transmitter": {"pin": "GPIO3", "carrier_duty_percent": "50%", "non_blocking": True},
    }
    if needs_web or groups:
        web = {"version": 3}
        if groups:
            web["sorting_groups"] = [{"id": g, "name": g} for g in groups]
        cfg["web_server"] = web
        # web_server braucht eine Netzwerk-Komponente
        cfg["wifi"] = {"ssid": "ci-test", "password": "ci-test-password"}

    text = yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True)
    text += f"packages:\n  remote: !include {json.dumps(str(remote.resolve()))}\n"
    Path(out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])