# Radar de desabastecimientos

**¿Cuánto duran las faltas de medicamentos en España y se cumplen las fechas de fin que se anuncian?**

Un histórico abierto, actualizado cada día con los datos públicos de la AEMPS, y el análisis para responder a esas dos preguntas. [Ver la web](https://zamora16.github.io/radar-desabastecimientos/).

> *Open daily dataset of drug shortages in Spain, built from the AEMPS public API, with a survival analysis of how long shortages last that corrects for right-censoring and left-truncation.*

## Por qué

Ya hay buenas herramientas para saber si hoy falta un medicamento, empezando por [CIMA](https://cima.aemps.es/cima/publico/listadesabastecimiento.html?activos=1). Pero CIMA solo conserva los problemas activos y los resueltos en los últimos seis meses. Sin un histórico no se puede medir bien cuánto duran ni comparar lo anunciado con lo que pasó después.

Aquí una «falta» es cualquier problema de suministro que publica la AEMPS, también cuando aún quedan unidades. Cada presentación (tamaño de envase) cuenta por separado.

## Cuánto dura una falta

Resultado con la captura del 13/12/2026 (954 faltas activas y 969 resueltas):

| Cálculo | Mediana |
|---|---|
| Solo las ya resueltas | 56 días |
| Corregido | **67 días** (intervalo del 95 %: 60 a 77) |

Al cabo de un año sigue abierta cerca del 13 %.

Mirar solo las resueltas engaña por dos motivos:

- **Censura:** las faltas activas aún no han terminado, y entre ellas están las más largas.
- **Truncamiento:** una falta antigua solo aparece si duró lo bastante para llegar a la ventana de seis meses.

Se corrige con Kaplan-Meier con entrada tardía: cada falta cuenta como «en riesgo» desde la edad que tenía al empezar la ventana. Una de las pruebas simula diez años de faltas, mira solo los últimos 180 días y comprueba que el método recupera la mediana real. El intervalo remuestrea principios activos enteros, porque varios envases del mismo medicamento suelen faltar a la vez.

**Límites:** la estimación junta todos los medicamentos y no predice casos concretos. Supone además que la duración no ha cambiado con los años, porque de las faltas antiguas solo se ven las que siguen abiertas.

## Si se cumplen las fechas

Aún no hay resultado: hace falta que pase el tiempo. El radar guarda la primera fecha de fin que ve anunciada para cada falta y, cuando vence, mira si ya estaba resuelta. Cuentan todas las vencidas, cerradas o no, porque las primeras en cerrarse son las que van bien. El porcentaje se publicará en la web con 50 fechas vencidas.

## Cómo funciona

1. **Captura.** Lee la API de CIMA y comprueba que no falta ninguna fila. Si llegan menos de la mitad de los problemas activos que había, no guarda nada.
2. **Histórico.** Une la captura con lo anterior. Distingue recaídas, correcciones de la fecha de inicio y problemas que desaparecen sin explicación.
3. **Análisis.** Recalcula la duración y el cumplimiento de las fechas.
4. **Web.** Genera una página estática, con un buscador de medicamentos. Lo que se busca no sale del navegador.

## Datos

| Fichero | Contenido |
|---|---|
| [`datos/episodios.csv`](datos/episodios.csv) | Un problema por fila, con su último estado conocido |
| [`datos/cambios.csv`](datos/cambios.csv) | Cada novedad desde la primera captura: altas, cierres y cambios de fecha |

Columnas de `episodios.csv`:

| Columna | Significado |
|---|---|
| `cn` | Código nacional de la presentación. Con `inicio` identifica el problema |
| `inicio`, `fin` | Fechas reales según la AEMPS. `fin` está vacío si no consta |
| `estado` | `activo`, `resuelto` o `retirado` (dejó de aparecer sin fecha de fin) |
| `fin_previsto` | Última fecha de fin anunciada. Vacía en los que ya estaban resueltos en la primera captura |
| `tipo`, `observaciones` | Código y nota de la AEMPS |
| `visto_desde`, `visto_hasta` | Primera y última captura en la que aparece |

## Uso

Solo necesita Python 3.11 o posterior, sin dependencias. En Windows hace falta además `pip install tzdata`.

```
python -m radar todo
python -m http.server 8770 --directory salida
python -m unittest
```

`python -m radar web --cache` rehace la web sin volver a descargar el catálogo.

La captura diaria está en [`.github/workflows/diario.yml`](.github/workflows/diario.yml). Guarda el histórico en el repositorio y publica la web en GitHub Pages. Hace hasta cuatro intentos al día, porque a veces los servidores de GitHub no consiguen conectar con CIMA. Si se pierde un día entero, las faltas cerradas se recuperan en la siguiente captura, porque CIMA las enseña durante seis meses. Solo se perderían los cambios de la fecha anunciada.

## Siguientes pasos

- Publicar el primer resultado sobre las fechas anunciadas.
- Estimar la duración según el grupo terapéutico, el laboratorio o el número de alternativas.
- Cargar el histórico en PostgreSQL con dbt.

## Fuente y aviso

Datos de [CIMA](https://cima.aemps.es/), Agencia Española de Medicamentos y Productos Sanitarios. Proyecto independiente, sin relación con la AEMPS. La información no sustituye el consejo de un profesional sanitario.

El código tiene licencia MIT. Los datos se reutilizan citando su origen y su fecha, como pide la AEMPS.
