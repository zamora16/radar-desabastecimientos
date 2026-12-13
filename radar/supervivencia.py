"""Cuánto duran los problemas de suministro: Kaplan-Meier con entrada tardía.

CIMA solo enseña los problemas activos y los resueltos en los últimos seis meses. Eso
crea dos sesgos si se hace una media a secas:

- Los activos aún no han terminado (censura por la derecha).
- Un problema antiguo solo se ve si duró lo bastante para llegar a la ventana de seis
  meses (truncamiento por la izquierda). Los cortos de hace un año no aparecen.

Para corregirlo, cada problema cuenta como «en riesgo» solo desde la edad que tenía al
empezar la ventana de observación.
"""

from __future__ import annotations

import random
from collections import Counter
from datetime import date

from .historico import ACTIVO, RESUELTO


def _dia(texto: str) -> date:
    return date.fromisoformat(texto)


def tramos(episodios: list[dict], hoy: str, ventana: str | None = None) -> list[tuple[int, int, bool]]:
    """Convierte episodios en (edad al entrar, edad al salir, ha terminado)."""
    if ventana is None:
        ventana = min((e["fin"] for e in episodios if e["estado"] == RESUELTO), default=hoy)
    resultado = []
    for e in episodios:
        if e["estado"] == RESUELTO:
            salida, terminado = e["fin"], True
        elif e["estado"] == ACTIVO:
            salida, terminado = hoy, False
        else:  # retirado: se sabe que seguía abierto la última vez que se vio
            salida, terminado = e["visto_hasta"], False
        inicio = _dia(e["inicio"])
        edad_salida = (_dia(salida) - inicio).days
        edad_entrada = max(0, (_dia(ventana) - inicio).days)
        # Si acaba el mismo día que empieza la ventana, entra justo antes.
        if terminado and edad_entrada == edad_salida and edad_entrada > 0:
            edad_entrada -= 1
        if edad_salida > edad_entrada:
            resultado.append((edad_entrada, edad_salida, terminado))
    return resultado


def curva(datos: list[tuple[int, int, bool]]) -> list[tuple[int, float, int]]:
    """Kaplan-Meier. Devuelve (día, proporción que sigue abierta, casos en riesgo)."""
    entradas = Counter(entrada for entrada, _, _ in datos)
    salidas = Counter(salida for _, salida, _ in datos)
    finales = Counter(salida for _, salida, terminado in datos if terminado)
    puntos = [(0, 1.0, entradas[0])]
    en_riesgo, abierta = entradas[0], 1.0
    for dia in range(1, max(salidas, default=0) + 1):
        # En riesgo el día t: entraron antes de t y no han salido antes de t.
        if finales[dia]:
            abierta *= 1 - finales[dia] / en_riesgo
            puntos.append((dia, abierta, en_riesgo))
        en_riesgo += entradas[dia] - salidas[dia]
    return puntos


def abierta_en(puntos, dia: int) -> float:
    valor = 1.0
    for t, s, _ in puntos:
        if t > dia:
            break
        valor = s
    return valor


def cuantil(puntos, proporcion: float, desde: int = 0) -> int | None:
    """Día en el que ya se ha resuelto `proporcion` de los que seguían abiertos en `desde`."""
    limite = abierta_en(puntos, desde) * (1 - proporcion)
    for t, s, _ in puntos:
        if t > desde and s <= limite:
            return t
    return None


def margen_mediana(grupos: list[list[tuple[int, int, bool]]], repeticiones: int = 500) -> tuple[int, int]:
    """Intervalo del 95 % de la mediana por remuestreo (bootstrap).

    Se remuestrean grupos enteros (un principio activo) y no problemas sueltos: varios
    envases del mismo medicamento suelen faltar a la vez y no son casos independientes.
    """
    azar = random.Random(2026)
    medianas = []
    for _ in range(repeticiones):
        muestra = [t for grupo in azar.choices(grupos, k=len(grupos)) for t in grupo]
        mediana = cuantil(curva(muestra), 0.5)
        if mediana is not None:
            medianas.append(mediana)
    medianas.sort()
    return medianas[int(len(medianas) * 0.025)], medianas[int(len(medianas) * 0.975)]
