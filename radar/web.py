"""Genera los datos que usa la web estática a partir del histórico y del catálogo."""

from __future__ import annotations

import json
import shutil
import statistics
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from . import cumplimiento
from .cima import limpiar
from .historico import ACTIVO, RESUELTO
from .supervivencia import cuantil, curva, margen_mediana, tramos

MINIMO_EN_RIESGO = 20  # con menos casos la estimación no se enseña


def compactar(presentacion: dict) -> dict:
    """Se queda con lo que necesita la web (el catálogo completo pesa mucho más)."""
    def ident(campo):
        return (presentacion.get(campo) or {}).get("id")

    vtm = (presentacion.get("vtm") or {}).get("nombre") or presentacion.get("pactivos") or ""
    return {
        "cn": presentacion["cn"],
        "nregistro": presentacion.get("nregistro", ""),
        "nombre": limpiar(presentacion["nombre"]),
        "principio": vtm.strip(),
        "vtm": ident("vtm"),
        "dcp": ident("dcp"),    # mismo principio, dosis y forma
        "dcpf": ident("dcpf"),  # lo mismo y además el mismo tamaño de envase
        "nosustituible": bool(ident("nosustituible")),
        "comercializado": bool(presentacion.get("comerc")),
    }


def _dias(e: dict) -> int:
    return (date.fromisoformat(e["fin"]) - date.fromisoformat(e["inicio"])).days


def datos_web(episodios: list[dict], cambios: list[dict], catalogo: list[dict], hoy: str) -> dict:
    ventana = min((e["fin"] for e in episodios if e["estado"] == RESUELTO), default=hoy)
    puntos = curva(tramos(episodios, hoy, ventana))
    principios = {m["cn"]: m["vtm"] or m["cn"] for m in catalogo}
    grupos = defaultdict(list)
    for e in episodios:
        grupos[principios.get(e["cn"], e["cn"])].extend(tramos([e], hoy, ventana))
    resueltos = [e for e in episodios if e["estado"] == RESUELTO]
    fiables = [p for p in puntos if p[2] >= MINIMO_EN_RIESGO]
    dia_hoy = date.fromisoformat(hoy)
    hace_30 = (dia_hoy - timedelta(days=30)).isoformat()

    por_cn = defaultdict(list)
    for e in sorted(episodios, key=lambda e: e["inicio"], reverse=True):
        ficha = {k: e[k] for k in ("inicio", "estado", "fin", "fin_previsto", "observaciones") if e[k]}
        if e["estado"] == ACTIVO:
            edad = max(0, (dia_hoy - date.fromisoformat(e["inicio"])).days)
            mitad = cuantil(fiables, 0.5, desde=edad)
            if mitad is not None:
                ficha["mitad_en"] = mitad - edad
        por_cn[e["cn"]].append(ficha)

    conocidos = {m["cn"] for m in catalogo}
    nombres = {e["cn"]: e["nombre"] for e in episodios}
    sin_ficha = [
        {"cn": cn, "nregistro": "", "nombre": nombres[cn], "principio": "", "vtm": None,
         "dcp": None, "dcpf": None, "nosustituible": False, "comercializado": False}
        for cn in por_cn if cn not in conocidos
    ]
    medicamentos = sorted(catalogo + sin_ficha, key=lambda m: m["nombre"])
    campos = ["cn", "nregistro", "nombre", "principio", "vtm", "dcp", "dcpf",
              "nosustituible", "comercializado"]
    activos = [e for e in episodios if e["estado"] == ACTIVO]
    return {
        "fecha": hoy,
        "desde": min(e["visto_desde"] for e in episodios),
        "resumen": {
            "activos": len(activos),
            "nuevos_30": sum(e["inicio"] > hace_30 for e in episodios),
            "resueltos_30": sum(e["estado"] == RESUELTO and e["fin"] > hace_30 for e in episodios),
            "mediana": cuantil(fiables, 0.5),
            "margen": margen_mediana([g for g in grupos.values() if g]),
            "mediana_resueltos": round(statistics.median(map(_dias, resueltos))),
            "resueltos": len(resueltos),
            "episodios": len(episodios),
        },
        "fechas": cumplimiento.medir(episodios, cambios, hoy),
        "curva": [[dia, round(s, 4)] for dia, s, _ in fiables],
        "campos": campos,
        "medicamentos": [[m[c] for c in campos] for m in medicamentos],
        "episodios": dict(por_cn),
    }


def generar(
    raiz: Path, episodios: list[dict], cambios: list[dict], catalogo: list[dict], hoy: str
) -> Path:
    salida = raiz / "salida"
    shutil.copytree(raiz / "web", salida, dirs_exist_ok=True)
    (salida / "datos.json").write_text(
        json.dumps(datos_web(episodios, cambios, catalogo, hoy), ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    for nombre in ("episodios.csv", "cambios.csv"):
        shutil.copy(raiz / "datos" / nombre, salida / nombre)
    return salida
