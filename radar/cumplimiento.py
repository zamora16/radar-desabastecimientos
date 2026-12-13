"""¿Se cumplen las fechas de fin que se anuncian?

Mirar solo los problemas ya cerrados engaña: los primeros en cerrarse son los que van bien.
Por eso se parte de los que tienen la fecha anunciada ya vencida, cerrados o no, y se cuenta
cuántos estaban resueltos ese día. Se usa la primera fecha vista, no la última, porque la
última se puede haber corregido justo antes del cierre.
"""

from __future__ import annotations

from .historico import RESUELTO, RETIRADO

MINIMO = 50  # con menos fechas vencidas el porcentaje no se publica


def primera_fecha(episodio: dict, cambios: list[dict]) -> str:
    """Primera fecha de fin que se vio anunciada para ese problema."""
    for c in cambios:  # cambios.csv está en orden cronológico
        if c["cn"] == episodio["cn"] and c["campo"] == "fin_previsto" and c["antes"] \
                and c["fecha"] >= episodio["visto_desde"]:
            return c["antes"]
    return episodio["fin_previsto"]


def medir(episodios: list[dict], cambios: list[dict], hoy: str) -> dict:
    de_fechas = [c for c in cambios if c["campo"] == "fin_previsto"]
    vencidas = a_tiempo = 0
    for e in episodios:
        anunciada = primera_fecha(e, de_fechas)
        if not anunciada or anunciada >= hoy or e["estado"] == RETIRADO:
            continue
        vencidas += 1
        a_tiempo += e["estado"] == RESUELTO and e["fin"] <= anunciada
    movidas = [c for c in de_fechas if c["antes"] and c["despues"]]
    return {
        "vencidas": vencidas,
        "a_tiempo": a_tiempo if vencidas >= MINIMO else None,
        "retrasos": sum(c["despues"] > c["antes"] for c in movidas),
        "adelantos": sum(c["despues"] < c["antes"] for c in movidas),
        "con_fecha": sum(e["estado"] == "activo" and bool(e["fin_previsto"]) for e in episodios),
        "minimo": MINIMO,
    }
