"""Загрузка тестовых задач CVRPLIB (наборы E, F, M, P) из официального источника.

Официальный репозиторий данных CVRPLIB: https://github.com/vidalt/CVRPLIB
Структура: {SET}/Instances/*.vrp  и  {SET}/Solutions/*.sol
Данные идентичны тем, что публикуются на vrp.atd-lab.inf.puc-rio.br.

Экземпляры сохраняются в data/instances/<SET>/.
"""

from __future__ import annotations

import urllib.request
from pathlib import Path

# Все экземпляры наборов E, F, M, P (Augerat / Christofides).
SETS = {
    "E": [
        "E-n101-k14.vrp", "E-n101-k8.vrp", "E-n22-k4.vrp", "E-n23-k3.vrp",
        "E-n30-k3.vrp", "E-n31-k7.vrp", "E-n33-k4.vrp", "E-n51-k5.vrp",
        "E-n76-k10.vrp", "E-n76-k14.vrp", "E-n76-k7.vrp", "E-n76-k8.vrp",
    ],
    "F": [
        "F-n135-k7.vrp", "F-n45-k4.vrp", "F-n72-k4.vrp",
    ],
    "M": [
        "M-n101-k10.vrp", "M-n121-k7.vrp", "M-n151-k12.vrp",
        "M-n200-k17.vrp", "M-n200-k16.vrp",
    ],
    "P": [
        "P-n101-k4.vrp", "P-n16-k8.vrp", "P-n19-k2.vrp", "P-n20-k2.vrp",
        "P-n21-k2.vrp", "P-n22-k2.vrp", "P-n22-k8.vrp", "P-n23-k8.vrp",
        "P-n40-k5.vrp", "P-n45-k5.vrp", "P-n50-k10.vrp", "P-n50-k7.vrp",
        "P-n50-k8.vrp", "P-n51-k10.vrp", "P-n55-k10.vrp", "P-n55-k15.vrp",
        "P-n55-k7.vrp", "P-n55-k8.vrp", "P-n60-k10.vrp", "P-n60-k15.vrp",
        "P-n65-k10.vrp", "P-n70-k10.vrp", "P-n76-k4.vrp", "P-n76-k5.vrp",
    ],
}

RAW = "https://raw.githubusercontent.com/vidalt/CVRPLIB/main"
URL_VRP = f"{RAW}/{{set}}/Instances/{{fname}}"
URL_SOL = f"{RAW}/{{set}}/Solutions/{{fname}}"


def _fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def download(set_name: str, filename: str, out_dir: Path, url_template: str) -> Path | None:
    dest = out_dir / filename
    if dest.exists():
        return dest
    url = url_template.format(set=set_name, fname=filename)
    print(f"  download {filename} ...")
    try:
        dest.write_bytes(_fetch(url))
        return dest
    except Exception as e:  # noqa: BLE001
        print(f"  FAILED {filename}: {e}")
        return None


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    out_root = root / "data" / "instances"
    out_root.mkdir(parents=True, exist_ok=True)
    total_ok = 0
    for set_name, files in SETS.items():
        out_dir = out_root / set_name
        out_dir.mkdir(parents=True, exist_ok=True)
        print(f"== Set {set_name} ({len(files)} instances) ==")
        for fname in files:
            if download(set_name, fname, out_dir, URL_VRP):
                total_ok += 1
                sol = fname.replace(".vrp", ".sol")
                download(set_name, sol, out_dir, URL_SOL)
    print(f"\nDone. Downloaded {total_ok} instances into {out_root}")


if __name__ == "__main__":
    main()


if __name__ == "__main__":
    main()