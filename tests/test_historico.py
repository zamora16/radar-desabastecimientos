import tempfile
import unittest
from pathlib import Path

from radar.historico import CAMPOS, CapturaSospechosa, escribir, leer, unir


def fila(cn="1", inicio="2026-01-01", activo=True, fin="", tipo="5", obs=""):
    return {"cn": cn, "inicio": inicio, "fin": fin, "activo": activo, "tipo": tipo,
            "nombre": f"MEDICAMENTO {cn}", "observaciones": obs}


class Unir(unittest.TestCase):
    def test_primera_captura_no_genera_novedades(self):
        episodios, cambios = unir([], [fila(fin="2026-03-01")], "2026-02-01")
        self.assertEqual(cambios, [])
        self.assertEqual(episodios[0]["fin_previsto"], "2026-03-01")
        self.assertEqual(episodios[0]["fin"], "")

    def test_repetir_la_captura_no_cambia_nada(self):
        una, _ = unir([], [fila()], "2026-02-01")
        dos, cambios = unir(una, [fila()], "2026-02-01")
        self.assertEqual(una, dos)
        self.assertEqual(cambios, [])

    def test_resolverse_conserva_la_fecha_anunciada(self):
        previos, _ = unir([], [fila(fin="2026-03-01")], "2026-02-01")
        episodios, cambios = unir(previos, [fila(activo=False, fin="2026-04-10"), fila("2")], "2026-04-11")
        e = next(e for e in episodios if e["cn"] == "1")
        self.assertEqual((e["estado"], e["fin"], e["fin_previsto"]), ("resuelto", "2026-04-10", "2026-03-01"))
        self.assertEqual(e["visto_desde"], "2026-02-01")
        self.assertIn(("estado", "activo", "resuelto"), [(c["campo"], c["antes"], c["despues"]) for c in cambios])

    def test_retraso_de_la_fecha_anunciada_queda_anotado(self):
        previos, _ = unir([], [fila(fin="2026-03-01")], "2026-02-01")
        _, cambios = unir(previos, [fila(fin="2026-05-01")], "2026-02-02")
        self.assertEqual([(c["campo"], c["antes"], c["despues"]) for c in cambios],
                         [("fin_previsto", "2026-03-01", "2026-05-01")])

    def test_resueltos_que_salen_de_la_ventana_se_conservan(self):
        previos, _ = unir([], [fila(activo=False, fin="2026-01-20"), fila("2")], "2026-02-01")
        episodios, cambios = unir(previos, [fila("2")], "2026-09-01")
        self.assertEqual(len(episodios), 2)
        self.assertEqual(cambios, [])

    def test_activo_que_desaparece_queda_retirado(self):
        previos, _ = unir([], [fila("1"), fila("2")], "2026-02-01")
        episodios, _ = unir(previos, [fila("2")], "2026-02-02")
        e = next(e for e in episodios if e["cn"] == "1")
        self.assertEqual((e["estado"], e["visto_hasta"]), ("retirado", "2026-02-01"))

    def test_correccion_de_la_fecha_de_inicio_es_el_mismo_episodio(self):
        previos, _ = unir([], [fila(inicio="2026-01-01")], "2026-02-01")
        episodios, cambios = unir(previos, [fila(inicio="2026-01-05")], "2026-02-02")
        self.assertEqual(len(episodios), 1)
        self.assertEqual(episodios[0]["visto_desde"], "2026-02-01")
        self.assertEqual([c["campo"] for c in cambios], ["inicio"])

    def test_recaida_es_un_episodio_nuevo(self):
        previos, _ = unir([], [fila()], "2026-02-01")
        captura = [fila(activo=False, fin="2026-02-05"), fila(inicio="2026-02-20")]
        episodios, _ = unir(previos, captura, "2026-02-21")
        self.assertEqual([e["estado"] for e in episodios], ["resuelto", "activo"])

    def test_captura_a_medias_se_rechaza(self):
        previos, _ = unir([], [fila(str(n)) for n in range(10)], "2026-02-01")
        with self.assertRaises(CapturaSospechosa):
            unir(previos, [fila("1")], "2026-02-02")

    def test_ida_y_vuelta_a_csv(self):
        episodios, _ = unir([], [fila(obs="Texto, con «comas» y ñ")], "2026-02-01")
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "e.csv"
            escribir(ruta, episodios, CAMPOS)
            self.assertEqual(leer(ruta), episodios)


if __name__ == "__main__":
    unittest.main()
