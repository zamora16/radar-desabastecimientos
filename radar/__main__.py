"""Uso: python -m radar capturar | web | todo"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from . import cima, historico, web

RAIZ = Path(__file__).resolve().parent.parent
EPISODIOS = RAIZ / "datos" / "episodios.csv"
CAMBIOS = RAIZ / "datos" / "cambios.csv"
CATALOGO = RAIZ / "cache" / "catalogo.json"


def capturar() -> None:
    hoy = datetime.now(cima.MADRID).date().isoformat()
    captura = cima.problemas()
    episodios, cambios = historico.unir(historico.leer(EPISODIOS), captura, hoy)
    historico.escribir(EPISODIOS, episodios, historico.CAMPOS)
    historico.escribir(CAMBIOS, historico.leer(CAMBIOS) + cambios, historico.CAMPOS_CAMBIOS)
    print(f"{hoy}: {dict(Counter(e['estado'] for e in episodios))}, {len(cambios)} cambios")


def generar_web(usar_cache: bool) -> None:
    episodios = historico.leer(EPISODIOS)
    if not episodios:
        raise SystemExit("No hay datos: ejecuta antes «python -m radar capturar»")
    if usar_cache and CATALOGO.exists():
        catalogo = json.loads(CATALOGO.read_text(encoding="utf-8"))
    else:
        catalogo = [web.compactar(p) for p in cima.presentaciones()]
        # Algunos medicamentos con problemas ya no constan como comercializados.
        faltan = {e["cn"] for e in episodios} - {m["cn"] for m in catalogo}
        for cn in sorted(faltan):
            ficha = cima.pedir(f"presentacion/{cn}")
            if ficha and ficha.get("cn"):
                catalogo.append(web.compactar(ficha))
        CATALOGO.parent.mkdir(exist_ok=True)
        CATALOGO.write_text(json.dumps(catalogo, ensure_ascii=False), encoding="utf-8")
    hoy = max(e["visto_hasta"] for e in episodios)
    salida = web.generar(RAIZ, episodios, historico.leer(CAMBIOS), catalogo, hoy)
    print(f"Web en {salida} con {len(catalogo)} presentaciones")


def main() -> None:
    analizador = argparse.ArgumentParser(prog="radar", description=__doc__)
    analizador.add_argument("orden", choices=["capturar", "web", "todo"])
    analizador.add_argument("--cache", action="store_true", help="reutiliza el catálogo ya descargado")
    opciones = analizador.parse_args()
    if opciones.orden in ("capturar", "todo"):
        capturar()
    if opciones.orden in ("web", "todo"):
        generar_web(opciones.cache)


if __name__ == "__main__":
    main()
