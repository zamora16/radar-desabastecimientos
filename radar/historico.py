"""Histórico de episodios: une cada captura con lo que ya se sabía.

Un episodio es un problema de suministro de una presentación (código nacional) con una
fecha de inicio. `episodios.csv` guarda su último estado y `cambios.csv`, que solo crece,
cada novedad: así se puede saber qué se anunciaba en cada momento.
"""

from __future__ import annotations

import csv
from pathlib import Path

ACTIVO, RESUELTO, RETIRADO = "activo", "resuelto", "retirado"

CAMPOS = [
    "cn", "inicio", "estado", "fin", "fin_previsto", "tipo",
    "nombre", "observaciones", "visto_desde", "visto_hasta",
]
CAMPOS_CAMBIOS = ["fecha", "cn", "inicio", "campo", "antes", "despues"]
SEGUIDOS = ["estado", "fin", "fin_previsto", "tipo", "observaciones"]


class CapturaSospechosa(RuntimeError):
    """La captura trae muchos menos problemas que la anterior: no se guarda."""


def _episodio(fila: dict, fecha: str) -> dict:
    activo = fila["activo"]
    return {
        "cn": fila["cn"],
        "inicio": fila["inicio"],
        "estado": ACTIVO if activo else RESUELTO,
        "fin": "" if activo else fila["fin"],
        # En un problema activo, la fecha de fin es la que anuncia el laboratorio.
        "fin_previsto": fila["fin"] if activo else "",
        "tipo": fila["tipo"],
        "nombre": fila["nombre"],
        "observaciones": fila["observaciones"],
        "visto_desde": fecha,
        "visto_hasta": fecha,
    }


def unir(previos: list[dict], captura: list[dict], fecha: str) -> tuple[list[dict], list[dict]]:
    """Devuelve (episodios, cambios) tras aplicar la captura del día `fecha`."""
    episodios = {(e["cn"], e["inicio"]): dict(e) for e in previos}
    activos_antes = [e for e in previos if e["estado"] == ACTIVO]
    activos_ahora = sum(f["activo"] for f in captura)
    if activos_ahora < len(activos_antes) * 0.5:
        raise CapturaSospechosa(
            f"Solo llegan {activos_ahora} problemas activos y antes había {len(activos_antes)}"
        )

    # Si el mismo problema apareciera como activo y resuelto, manda el resuelto.
    nuevos = {}
    for fila in sorted(captura, key=lambda f: not f["activo"]):
        nuevos[(fila["cn"], fila["inicio"])] = _episodio(fila, fecha)

    cambios: list[dict] = []

    def anotar(clave, campo, antes, despues):
        cambios.append({"fecha": fecha, "cn": clave[0], "inicio": clave[1],
                        "campo": campo, "antes": antes, "despues": despues})

    desaparecidos = {
        (e["cn"], e["inicio"]) for e in activos_antes if (e["cn"], e["inicio"]) not in nuevos
    }

    # La AEMPS corrige a veces la fecha de inicio: es el mismo episodio, no otro nuevo.
    for clave in sorted(desaparecidos):
        candidatos = [k for k in nuevos if k[0] == clave[0] and k not in episodios]
        if len(candidatos) == 1:
            corregida = candidatos[0]
            episodio = episodios.pop(clave)
            episodio["inicio"] = corregida[1]
            episodios[corregida] = episodio
            desaparecidos.discard(clave)
            anotar(corregida, "inicio", clave[1], corregida[1])

    for clave, nuevo in nuevos.items():
        previo = episodios.get(clave)
        if previo is None:
            episodios[clave] = nuevo
            # La primera captura es el punto de partida, no una lista de novedades.
            if previos:
                anotar(clave, "estado", "", nuevo["estado"])
            continue
        # Al resolverse se conserva la última fecha anunciada, para poder compararlas.
        if nuevo["estado"] == RESUELTO:
            nuevo["fin_previsto"] = previo["fin_previsto"]
        for campo in SEGUIDOS:
            if previo[campo] != nuevo[campo]:
                anotar(clave, campo, previo[campo], nuevo[campo])
        nuevo["visto_desde"] = previo["visto_desde"]
        episodios[clave] = nuevo

    # Ya no sale ni como activo ni como resuelto: no se sabe cuándo acabó.
    for clave in sorted(desaparecidos):
        episodios[clave]["estado"] = RETIRADO
        anotar(clave, "estado", ACTIVO, RETIRADO)

    return sorted(episodios.values(), key=lambda e: (e["inicio"], e["cn"])), cambios


def leer(ruta: Path) -> list[dict]:
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def escribir(ruta: Path, filas: list[dict], campos: list[str]) -> None:
    """Escribe en un fichero temporal y lo cambia de golpe, para no dejarlo a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    with temporal.open("w", encoding="utf-8", newline="") as f:
        salida = csv.DictWriter(f, fieldnames=campos, lineterminator="\n")
        salida.writeheader()
        salida.writerows(filas)
    temporal.replace(ruta)
