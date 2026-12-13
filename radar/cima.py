"""Cliente mínimo de la API pública de CIMA (AEMPS). Solo biblioteca estándar."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

BASE = "https://cima.aemps.es/cima/rest/"
MADRID = ZoneInfo("Europe/Madrid")
AGENTE = "radar-desabastecimientos/0.1"


class ErrorCima(RuntimeError):
    """La API no ha devuelto datos completos y fiables."""


def pedir(ruta: str, intentos: int = 4) -> dict:
    """Pide una ruta de la API y reintenta con espera creciente si falla."""
    peticion = urllib.request.Request(BASE + ruta, headers={"User-Agent": AGENTE})
    for intento in range(1, intentos + 1):
        try:
            with urllib.request.urlopen(peticion, timeout=60) as respuesta:
                return json.loads(respuesta.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as error:
            if intento == intentos:
                raise ErrorCima(f"No se ha podido leer {ruta}: {error}") from error
            time.sleep(2**intento)
    raise AssertionError("inalcanzable")


def paginar(recurso: str, filtros: str, clave, pausa: float = 0.3, vueltas: int = 3) -> list[dict]:
    """Recorre todas las páginas y comprueba que no falta ni sobra ninguna fila.

    Si CIMA cambia los datos a mitad del recorrido, las páginas se desplazan y se
    pierden filas sin ningún aviso. Por eso se compara con el total y se repite.
    """
    for _ in range(vueltas):
        filas: dict = {}
        pagina, total = 1, None
        while True:
            datos = pedir(f"{recurso}?{filtros}&pagina={pagina}")
            resultados = datos.get("resultados") or []
            total = datos["totalFilas"]
            filas.update((clave(fila), fila) for fila in resultados)
            if not resultados or pagina * datos["tamanioPagina"] >= total:
                break
            pagina += 1
            time.sleep(pausa)
        if len(filas) == total:
            return list(filas.values())
        time.sleep(pausa * 10)
    raise ErrorCima(f"{recurso}: se esperaban {total} filas y han llegado {len(filas)}")


def a_fecha(milisegundos: int | None) -> str:
    """CIMA da la medianoche de Madrid en milisegundos UTC; devuelve AAAA-MM-DD."""
    if milisegundos is None:
        return ""
    return datetime.fromtimestamp(milisegundos / 1000, MADRID).date().isoformat()


def limpiar(texto: str) -> str:
    """Quita los espacios repetidos y los que CIMA deja antes de las comas."""
    return " ".join(texto.split()).replace(" ,", ",")


def problemas() -> list[dict]:
    """Problemas activos y los resueltos en los últimos seis meses."""
    filas = paginar(
        "psuministro", "activos=1&finalizados=1", clave=lambda f: (f["cn"], f["fini"], f["activo"])
    )
    return [
        {
            "cn": fila["cn"],
            "inicio": a_fecha(fila["fini"]),
            "fin": a_fecha(fila.get("ffin")),
            "activo": bool(fila["activo"]),
            "tipo": str(fila.get("tipoProblemaSuministro", "")),
            "nombre": limpiar(fila["nombre"]),
            "observaciones": limpiar(fila.get("observ") or ""),
        }
        for fila in filas
    ]


def presentaciones() -> list[dict]:
    """Catálogo de presentaciones comercializadas (unas 20.000)."""
    return paginar("presentaciones", "comerc=1", clave=lambda f: f["cn"])
