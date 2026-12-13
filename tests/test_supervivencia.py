import random
import unittest

from radar.supervivencia import abierta_en, cuantil, curva, tramos


class Curva(unittest.TestCase):
    def test_sin_censura_es_la_proporcion_simple(self):
        puntos = curva([(0, d, True) for d in (10, 20, 30, 40)])
        self.assertAlmostEqual(abierta_en(puntos, 20), 0.5)
        self.assertEqual(cuantil(puntos, 0.5), 20)

    def test_la_censura_no_cuenta_como_final(self):
        # Tras el día 10 quedan 2 en riesgo: 0,75 * 1/2
        puntos = curva([(0, 10, True), (0, 15, False), (0, 20, True), (0, 30, False)])
        self.assertAlmostEqual(abierta_en(puntos, 10), 0.75)
        self.assertAlmostEqual(abierta_en(puntos, 20), 0.375)
        self.assertIsNone(cuantil(puntos, 0.9))

    def test_quien_entra_tarde_no_esta_en_riesgo_antes(self):
        puntos = curva([(0, 10, True), (0, 20, True), (15, 30, True)])
        self.assertAlmostEqual(abierta_en(puntos, 10), 0.5)
        self.assertAlmostEqual(abierta_en(puntos, 20), 0.25)

    def test_cuantil_condicionado(self):
        puntos = curva([(0, d, True) for d in (10, 20, 30, 40)])
        self.assertEqual(cuantil(puntos, 0.5, desde=20), 30)

    def test_recupera_la_mediana_real_con_una_ventana_de_seis_meses(self):
        """Simula diez años de problemas y mira solo los últimos 180 días, como CIMA."""
        azar = random.Random(7)
        hoy, ventana, media = 3650, 3650 - 180, 100
        datos, ingenuas = [], []
        for _ in range(60_000):
            inicio = azar.randrange(0, hoy)
            dura = max(1, round(azar.expovariate(1 / media)))
            fin = inicio + dura
            if fin <= ventana:
                continue  # resuelto antes de la ventana: CIMA no lo enseña
            datos.append((max(0, ventana - inicio), min(fin, hoy) - inicio, fin <= hoy))
            ingenuas.append(min(fin, hoy) - inicio)
        datos = [d for d in datos if d[1] > d[0]]
        mediana = cuantil(curva(datos), 0.5)
        self.assertAlmostEqual(mediana, 69.3, delta=5)


class Tramos(unittest.TestCase):
    def test_tipos_de_episodio(self):
        base = {"visto_hasta": "2026-06-20"}
        episodios = [
            {**base, "inicio": "2026-05-01", "estado": "resuelto", "fin": "2026-06-11"},
            {**base, "inicio": "2026-06-05", "estado": "activo", "fin": ""},
            {**base, "inicio": "2026-06-10", "estado": "retirado", "fin": ""},
        ]
        self.assertEqual(tramos(episodios, "2026-06-30", ventana="2026-06-01"),
                         [(31, 41, True), (0, 25, False), (0, 10, False)])


if __name__ == "__main__":
    unittest.main()
