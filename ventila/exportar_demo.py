"""Vuelve a crear web/demo.json: python -m ventila.exportar_demo"""

import json
from datetime import datetime, timedelta
from pathlib import Path

from .base import Base
from .simular import simular

CADA = 12  # minutos

if __name__ == "__main__":
    base = Base(":memory:")
    simular(base)
    casa = []
    for h in base.habitaciones():
        tramos: dict[int, list[dict]] = {}
        for p in base.historia(h["nodos"][0]["id"], 24, puntos=720):
            local = datetime.fromisoformat(p["momento"]) - timedelta(hours=4)
            tramos.setdefault((local.hour * 60 + local.minute) // CADA, []).append(p)
        puntos = [[round(sum(p[c] for p in tramos[t]) / len(tramos[t]), d) for c, d in
                   (("temperatura", 1), ("humedad", 0), ("co", 0), ("ventilador", 1))] for t in sorted(tramos)]
        casa.append({k: h[k] for k in ("id", "nombre", "temp_umbral", "co_umbral")} | {"cada": CADA, "puntos": puntos})
    destino = Path(__file__).parent.parent / "web" / "demo.json"
    destino.write_text(json.dumps(casa, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
