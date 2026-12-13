import unittest
from unittest.mock import patch

from radar import cumplimiento


def episodio(cn, estado, fin="", previsto=""):
    return {"cn": cn, "inicio": "2026-01-01", "estado": estado, "fin": fin,
            "fin_previsto": previsto, "visto_desde": "2026-01-02"}


def cambio(cn, antes, despues, fecha="2026-02-01"):
    return {"fecha": fecha, "cn": cn, "inicio": "2026-01-01", "campo": "fin_previsto",
            "antes": antes, "despues": despues}


class Medir(unittest.TestCase):
    EPISODIOS = [
        episodio("1", "resuelto", "2026-02-20", "2026-03-01"),  # a tiempo
        episodio("2", "resuelto", "2026-03-20", "2026-03-25"),  # tarde: antes decía 1 de marzo
        episodio("3", "activo", "", "2026-03-01"),              # vencida y sigue abierto
        episodio("4", "activo", "", "2026-12-01"),              # aún no vence
        episodio("5", "resuelto", "2026-02-01", ""),            # nunca hubo fecha
        episodio("6", "retirado", "", "2026-03-01"),            # no se sabe cómo acabó
    ]
    CAMBIOS = [cambio("2", "2026-03-01", "2026-03-25")]

    def test_cuenta_desde_la_primera_fecha_anunciada(self):
        with patch.object(cumplimiento, "MINIMO", 1):
            r = cumplimiento.medir(self.EPISODIOS, self.CAMBIOS, "2026-04-01")
        self.assertEqual((r["vencidas"], r["a_tiempo"], r["retrasos"], r["adelantos"]), (3, 1, 1, 0))

    def test_con_pocos_casos_no_da_porcentaje(self):
        self.assertIsNone(cumplimiento.medir(self.EPISODIOS, self.CAMBIOS, "2026-04-01")["a_tiempo"])


if __name__ == "__main__":
    unittest.main()
