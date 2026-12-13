"use strict";

const $ = (id) => document.getElementById(id);
const PAGINA = 30;
const ICONOS = {
  falta: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 1 15.5 14.5H.5zM7.2 6v4h1.6V6zm0 5.2v1.6h1.6v-1.6z" fill-rule="evenodd"/></svg>',
  bien: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2.4" d="m2.5 8.5 3.7 3.7 7.3-8"/></svg>',
};

let datos, medicamentos;
let resultados = [];
let visibles = PAGINA;

const esc = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const normal = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const numero = (n) => n.toLocaleString("es-ES", { useGrouping: "always" });
const plural = (n, uno, varios) => `${numero(n)} ${n === 1 ? uno : varios}`;
const dia = (iso) => new Date(`${iso}T12:00:00`);
const fecha = (iso) => dia(iso).toLocaleDateString("es-ES", { day: "numeric", month: "long", year: "numeric" });
const enlazar = (t) => esc(t).replace(/https?:\/\/[^\s<]+/g, (u) => `<a href="${u}">${u}</a>`);

// La AEMPS avisa a veces con unos días de antelación.
const desde = (e) => `${e.inicio > datos.fecha ? "a partir del" : "desde el"} ${fecha(e.inicio)}`;

function problema(m) {
  return (datos.episodios[m.cn] || []).find((e) => e.estado === "activo");
}

/* ---------- Búsqueda ---------- */

function buscar() {
  const texto = normal($("q").value.trim());
  const solo = $("solo").checked;
  const palabras = texto.split(/\s+/).filter(Boolean);
  const hayBusqueda = texto.length >= 2;

  if (hayBusqueda) {
    resultados = medicamentos.filter((m) => (!solo || m.falta) && palabras.every((p) => m.indice.includes(p)));
    const puesto = (m) => (m.falta ? 0 : 2) + (m.indice.startsWith(palabras[0]) ? 0 : 1);
    resultados.sort((a, b) => puesto(a) - puesto(b));
  } else {
    resultados = medicamentos.filter((m) => m.falta)
      .sort((a, b) => b.falta.inicio.localeCompare(a.falta.inicio));
  }
  visibles = hayBusqueda || solo ? PAGINA : 8;
  if (hayBusqueda || location.hash.startsWith("#q=")) history.replaceState(null, "", hayBusqueda ? `#q=${encodeURIComponent($("q").value.trim())}` : location.pathname);

  const faltan = resultados.filter((m) => m.falta).length;
  const nota = $("nota");
  nota.hidden = true;
  if (!hayBusqueda) {
    $("titulo-lista").textContent = solo
      ? `${plural(resultados.length, "presentación tiene", "presentaciones tienen")} problemas`
      : "Últimos problemas comunicados";
  } else if (!resultados.length) {
    $("titulo-lista").textContent = solo ? "Ninguno con problemas comunicados" : "No hay resultados";
    nota.textContent = solo
      ? "Desmarca la casilla para ver también los que no tienen problemas."
      : "Prueba con menos palabras, con el principio activo o con el código nacional de seis cifras.";
    nota.hidden = false;
  } else {
    const total = plural(resultados.length, "presentación", "presentaciones");
    $("titulo-lista").textContent = faltan ? `${total}, ${numero(faltan)} con problemas` : `${total}, sin problemas comunicados`;
    if (!faltan) {
      nota.textContent = "Que no haya un problema comunicado no garantiza que tu farmacia lo tenga hoy.";
      nota.hidden = false;
    }
  }
  pintar();
}

function estado(m) {
  return m.falta
    ? `<span class="estado falta">${ICONOS.falta}Con problemas</span>`
    : `<span class="estado bien">${ICONOS.bien}Sin problemas comunicados</span>`;
}

function pintar() {
  $("lista").innerHTML = resultados.slice(0, visibles).map((m) => `
    <li><details data-cn="${esc(m.cn)}"><summary>
      <span class="nombre">${esc(m.nombre)}</span>
      <span class="cn">CN ${esc(m.cn)}${m.falta ? `, ${desde(m.falta)}` : ""}</span>
      ${estado(m)}
    </summary><div class="detalle"></div></details></li>`).join("");
  $("mas").hidden = resultados.length <= visibles;
}

/* ---------- Detalle ---------- */

function alternativas(m) {
  const otras = medicamentos.filter((o) => o.cn !== m.cn && !o.falta && o.comercializado && o.vtm === m.vtm && m.vtm !== null);
  return {
    iguales: otras.filter((o) => o.dcpf === m.dcpf),
    envase: otras.filter((o) => o.dcp === m.dcp && o.dcpf !== m.dcpf),
    dosis: otras.filter((o) => o.dcp !== m.dcp),
  };
}

function listado(titulo, lista) {
  if (!lista.length) return "";
  const fila = (o) => `<li>${esc(o.nombre)} <span>CN ${esc(o.cn)}</span></li>`;
  const resto = lista.slice(6);
  return `<h3>${titulo}</h3><ul>${lista.slice(0, 6).map(fila).join("")}</ul>` +
    (resto.length ? `<details><summary>Ver ${numero(resto.length)} más</summary><ul>${resto.map(fila).join("")}</ul></details>` : "");
}

function detalle(m) {
  const partes = [];
  const e = m.falta;
  if (e) {
    partes.push(`<p>Tiene problemas de suministro ${desde(e)}. ${e.fin_previsto
      ? `El final está previsto para el <strong>${fecha(e.fin_previsto)}</strong>, aunque esa fecha puede cambiar.`
      : "No hay una fecha de fin anunciada."}</p>`);
    if (e.observaciones) partes.push(`<p>Nota de la AEMPS: ${enlazar(e.observaciones)}</p>`);
    if (e.mitad_en) partes.push(`<p class="nota">Como referencia, la mitad de los problemas que llevan abiertos este tiempo se resuelven en ${plural(e.mitad_en, "día", "días")} más.</p>`);

    const a = alternativas(m);
    const hay = a.iguales.length + a.envase.length + a.dosis.length;
    if (hay) {
      partes.push(`<p class="aviso">${m.nosustituible
        ? "CIMA lo marca como no sustituible: cambiarlo por otro necesita la autorización de tu médico."
        : "Enseña esta lista en la farmacia o a tu médico. Ellos te dirán cuál te corresponde."}</p>`);
      partes.push(listado("Misma dosis y mismo envase, sin problemas comunicados", a.iguales));
      partes.push(listado("Misma dosis en otro envase", a.envase));
      partes.push(listado("Mismo principio activo en otra dosis o forma", a.dosis));
    } else {
      partes.push('<p class="aviso">No consta otra presentación con el mismo principio activo y sin problemas. Habla con tu médico o farmacéutico para ver qué opciones tienes.</p>');
    }
  } else {
    partes.push("<p>Nadie ha comunicado un problema de suministro activo. Puede que tu farmacia no lo tenga hoy por otros motivos.</p>");
  }
  const pasados = (datos.episodios[m.cn] || []).filter((x) => x.estado === "resuelto");
  if (pasados.length) {
    partes.push(`<h3>Problemas anteriores</h3><ul>${pasados.map((x) => `<li>Del ${fecha(x.inicio)} al ${fecha(x.fin)}</li>`).join("")}</ul>`);
  }
  if (m.nregistro) {
    partes.push(`<p><a href="https://cima.aemps.es/cima/publico/detalle.html?nregistro=${encodeURIComponent(m.nregistro)}">Ficha y prospecto en CIMA</a></p>`);
  }
  return partes.join("");
}

/* ---------- Gráfico ---------- */

function abiertos(t) {
  let valor = 1;
  for (const [d, s] of datos.curva) {
    if (d > t) break;
    valor = s;
  }
  return valor;
}

function dibujar() {
  const caja = $("grafico");
  const W = Math.max(300, caja.clientWidth), H = W < 520 ? 250 : 300;
  const [izq, der, arr, aba] = [44, 12, 34, 44];
  const MAX = 365;
  const x = (d) => izq + (d / MAX) * (W - izq - der);
  const y = (s) => arr + (1 - s) * (H - arr - aba);
  let trazo = `M${x(0)} ${y(1)}`;
  for (const [d, s] of datos.curva) if (d > 0 && d <= MAX) trazo += `H${x(d).toFixed(1)}V${y(s).toFixed(1)}`;
  trazo += `H${x(MAX)}`;
  const med = datos.resumen.mediana;
  const marcas = W < 520 ? [0, 90, 180, 270, 365] : [0, 30, 60, 90, 180, 270, 365];
  caja.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Curva descendente: a los ${med} días se ha resuelto la mitad de las faltas y al año sigue abierto el ${Math.round(abiertos(MAX) * 100)} %">
    ${[0, 0.25, 0.5, 0.75, 1].map((s) => `<line class="${s ? "reja" : "base"}" x1="${izq}" x2="${W - der}" y1="${y(s)}" y2="${y(s)}"/><text x="${izq - 8}" y="${y(s) + 4}" text-anchor="end">${s * 100}</text>`).join("")}
    ${marcas.map((d) => `<text x="${x(d)}" y="${H - aba + 20}" text-anchor="${d === MAX ? "end" : "middle"}">${d}</text>`).join("")}
    <text x="${W - der}" y="${H - 4}" text-anchor="end">días desde el inicio</text>
    <path class="curva" d="${trazo}"/>
    <circle class="punto" cx="${x(med)}" cy="${y(0.5)}" r="5"/>
    <text class="clave" x="${x(med) + 12}" y="${y(0.5) - 10}">La mitad, en ${med} días</text>
    <g id="cursor" hidden><line class="guia" y1="${arr}" y2="${H - aba}"/><circle class="punto" r="5"/></g>
  </svg><div class="globo" hidden></div>`;

  const svg = caja.querySelector("svg"), cursor = caja.querySelector("#cursor"), globo = caja.querySelector(".globo");
  cursor.style.display = "none";
  const mover = (ev) => {
    const r = svg.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    const d = Math.round(Math.min(MAX, Math.max(0, ((px - izq) / (W - izq - der)) * MAX)));
    const s = abiertos(d);
    cursor.style.display = "";
    cursor.querySelector("line").setAttribute("x1", x(d));
    cursor.querySelector("line").setAttribute("x2", x(d));
    cursor.querySelector("circle").setAttribute("cx", x(d));
    cursor.querySelector("circle").setAttribute("cy", y(s));
    globo.hidden = false;
    globo.textContent = `Día ${d}: ${Math.round(s * 100)} de cada 100 siguen abiertas`;
    const mitad = globo.offsetWidth / 2;
    globo.style.left = `${Math.min(r.width - mitad, Math.max(mitad, (x(d) / W) * r.width))}px`;
  };
  svg.addEventListener("pointermove", mover);
  svg.addEventListener("pointerdown", mover);
  svg.addEventListener("pointerleave", () => { cursor.style.display = "none"; globo.hidden = true; });
}

/* ---------- Textos con cifras ---------- */

function textos() {
  const r = datos.resumen, f = datos.fechas;
  const alAno = Math.round(abiertos(365) * 100);
  $("fecha").textContent = fecha(datos.fecha);
  $("desde").textContent = `desde el ${fecha(datos.desde)}`;
  $("respuesta").innerHTML = `La mitad se resuelve en <strong>${r.mediana} días</strong>, pero ${alAno} de cada 100 siguen abiertas al cabo de un año.`;
  $("resumen").textContent = `Hoy hay ${plural(r.activos, "falta abierta", "faltas abiertas")} en España. En los últimos 30 días empezaron ${numero(r.nuevos_30)} y se resolvieron ${numero(r.resueltos_30)}.`;
  $("sesgo").textContent = `Si solo se miran las ${numero(r.resueltos)} faltas ya resueltas, la mitad duró ${r.mediana_resueltos} días o menos. Ese cálculo deja fuera las ${numero(r.activos)} que siguen abiertas y no tiene en cuenta que la web oficial solo enseña los últimos seis meses. Al corregirlo salen ${r.mediana} días, con un margen de entre ${r.margen[0]} y ${r.margen[1]}.`;

  if (f.a_tiempo === null) {
    $("cumplimiento").textContent = `Todavía no se puede saber. Hoy hay ${numero(f.con_fecha)} faltas abiertas con una fecha de fin anunciada, y el radar vigila si se resuelven ese día, antes o después. El resultado saldrá aquí cuando hayan vencido al menos ${f.minimo}${f.vencidas ? `. De momento van ${numero(f.vencidas)}` : ""}.`;
  } else {
    $("cumplimiento").textContent = `De las ${numero(f.vencidas)} faltas cuya fecha anunciada ya ha pasado, ${numero(f.a_tiempo)} estaban resueltas a tiempo (el ${Math.round((f.a_tiempo / f.vencidas) * 100)} %).`;
  }
  const movidas = f.retrasos + f.adelantos;
  $("movidas").hidden = !movidas;
  $("movidas").textContent = `Desde que empezó el registro, la fecha anunciada se ha retrasado ${plural(f.retrasos, "vez", "veces")} y se ha adelantado ${plural(f.adelantos, "vez", "veces")}.`;
}

/* ---------- Arranque ---------- */

async function iniciar() {
  const respuesta = await fetch("datos.json");
  if (!respuesta.ok) throw new Error(respuesta.status);
  datos = await respuesta.json();
  medicamentos = datos.medicamentos.map((fila) => {
    const m = Object.fromEntries(datos.campos.map((c, i) => [c, fila[i]]));
    m.falta = problema(m);
    m.indice = normal(`${m.nombre} ${m.principio} ${m.cn}`);
    return m;
  });

  textos();
  $("tabla").innerHTML = [7, 30, 60, 90, 180, 365].map((d) => `<tr><td>${d}</td><td>${Math.round(abiertos(d) * 100)} de cada 100</td></tr>`).join("");

  $("q").disabled = $("solo").disabled = false;
  const inicial = new URLSearchParams(location.hash.slice(1)).get("q");
  if (inicial) $("q").value = inicial;
  const ancla = location.hash;
  buscar();
  dibujar();
  $(inicial ? "buscar" : ancla.slice(1))?.scrollIntoView();

  $("q").addEventListener("input", buscar);
  $("solo").addEventListener("change", buscar);
  $("mas").addEventListener("click", () => { visibles += PAGINA; pintar(); });
  // «toggle» no burbujea: se escucha en la fase de captura.
  $("lista").addEventListener("toggle", (ev) => {
    const caja = ev.target;
    if (!caja.open || !caja.dataset.cn) return;
    const hueco = caja.querySelector(".detalle");
    if (!hueco.innerHTML) hueco.innerHTML = detalle(medicamentos.find((m) => m.cn === caja.dataset.cn));
  }, true);
  let ancho = innerWidth;
  addEventListener("resize", () => { if (innerWidth !== ancho) { ancho = innerWidth; dibujar(); } });
}

iniciar().catch((error) => {
  console.error(error);
  $("titulo-lista").textContent = $("respuesta").textContent = "No se han podido cargar los datos";
  $("nota").textContent = "Recarga la página dentro de un rato o consulta directamente CIMA, enlazado al final.";
  $("nota").hidden = false;
});
