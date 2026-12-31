const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const NOMBRES = {
  pendiente: "Pendiente", en_proceso: "En proceso", resuelta: "Resuelta", cerrada: "Cerrada",
  baja: "Baja", media: "Media", alta: "Alta", critica: "Crítica",
};
const ESTADOS = ["pendiente", "en_proceso", "resuelta", "cerrada"];
const PRIORIDADES = ["critica", "alta", "media", "baja"];
const SIGUIENTES = {
  pendiente: [["en_proceso", "Iniciar atención"]],
  en_proceso: [["resuelta", "Marcar resuelta"], ["pendiente", "Devolver a pendiente"]],
  resuelta: [["cerrada", "Cerrar incidencia"], ["en_proceso", "Volver a en proceso"]],
  cerrada: [],
};
const CAMPOS = {
  titulo: "Título", descripcion: "Descripción", prioridad: "Prioridad", estado: "Estado",
  responsable_id: "Responsable", fecha_resolucion: "Fecha de resolución",
};
const TAMANO = 10;

let token = sessionStorage.getItem("token");
let yo = null, usuarios = [], pagina = 1, actual = null, turno = 0;

async function api(ruta, metodo = "GET", cuerpo) {
  let r;
  try {
    r = await fetch("/api" + ruta, {
      method: metodo,
      headers: { "Content-Type": "application/json", ...(token && { Authorization: `Bearer ${token}` }) },
      body: cuerpo && JSON.stringify(cuerpo),
    });
  } catch {
    throw new Error("No hay conexión con el servidor. Intente de nuevo.");
  }
  if (r.status === 204) return null;
  const datos = await r.json().catch(() => null);
  if (!r.ok) {
    if (r.status === 401 && yo) mostrarAcceso();
    throw new Error(datos?.error?.mensaje ?? "El servicio no está disponible. Intente en unos segundos.");
  }
  return datos;
}

// El texto siempre entra como nodo de texto: nunca se interpreta como HTML.
function crear(etiqueta, props = {}, ...hijos) {
  const e = Object.assign(document.createElement(etiqueta), props);
  e.append(...hijos);
  return e;
}
let reloj;
function avisar(texto) {
  $("#aviso").textContent = texto;
  clearTimeout(reloj);
  reloj = setTimeout(() => ($("#aviso").textContent = ""), 4500);
}
const nombreDe = (id) => usuarios.find((u) => u.id === Number(id))?.nombre ?? "Sin asignar";
const fechaLocal = () => {
  const d = new Date();
  return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((n) => String(n).padStart(2, "0")).join("-");
};
function opciones(select, pares) {
  $$("option[data-dinamica]", select).forEach((o) => o.remove());
  for (const [valor, texto] of pares) {
    const o = crear("option", { value: valor }, texto);
    o.dataset.dinamica = "";
    select.append(o);
  }
}

function alEnviar(id, accion) {
  const form = $(id);
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const error = $(".error", form), boton = $("button.principal", form);
    error.textContent = "";
    const invalido = $$("input, select, textarea", form).find((c) => {
      if (c.required && !c.value.trim()) return true;
      return !c.checkValidity();
    });
    if (invalido) {
      const nombre = invalido.closest("label").firstChild.textContent.trim();
      error.textContent = invalido.value.trim() ? `${nombre}: ${invalido.validationMessage}` : `El campo ${nombre} es obligatorio.`;
      invalido.focus();
      return;
    }
    boton.disabled = true;
    try {
      await accion(Object.fromEntries(new FormData(form)), form);
    } catch (e) {
      error.textContent = e.message;
    } finally {
      boton.disabled = false;
    }
  });
}

// --- Sesión ---------------------------------------------------------------
function mostrarAcceso() {
  token = yo = null;
  sessionStorage.removeItem("token");
  $$("dialog[open]").forEach((d) => d.close());
  $("#app").hidden = true;
  $("#acceso").hidden = false;
}
async function entrar() {
  yo = await api("/sesion");
  usuarios = await api("/usuarios");
  const lista = usuarios.map((u) => [u.id, u.nombre]);
  $$("select[name=responsable], select[name=responsable_id]").forEach((s) => opciones(s, lista));
  $("#quien").textContent = yo.nombre;
  $("#nav-monitoreo").hidden = yo.rol !== "admin";
  $("#acceso").hidden = true;
  $("#app").hidden = false;
  pagina = 1;
  verVista("lista");
}
async function ingresar(correo, clave) {
  token = (await api("/sesion", "POST", { correo, clave })).token;
  sessionStorage.setItem("token", token);
  await entrar();
}
alEnviar("#form-ingreso", async (d, f) => { await ingresar(d.correo, d.clave); f.reset(); });
alEnviar("#form-registro", async (d, f) => {
  await api("/usuarios", "POST", d);
  await ingresar(d.correo, d.clave);
  f.reset();
  avisar("Cuenta creada.");
});
$$("[data-mostrar]").forEach((b) => b.addEventListener("click", () => {
  $("#form-ingreso").hidden = b.dataset.mostrar !== "form-ingreso";
  $("#form-registro").hidden = b.dataset.mostrar !== "form-registro";
}));
$("#salir").addEventListener("click", async () => {
  await api("/sesion", "DELETE").catch(() => {});
  mostrarAcceso();
});

// --- Navegación -----------------------------------------------------------
const CARGAS = { lista: cargarLista, panel: cargarPanel, monitoreo: cargarMonitoreo };
function verVista(nombre) {
  for (const v of Object.keys(CARGAS)) $(`#vista-${v}`).hidden = v !== nombre;
  $$("[data-vista]").forEach((b) => b.dataset.vista === nombre ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
  CARGAS[nombre]().catch((e) => avisar(e.message));
}
$$("[data-vista]").forEach((b) => b.addEventListener("click", () => verVista(b.dataset.vista)));
$$("[data-cerrar]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));

// --- Lista ----------------------------------------------------------------
async function cargarLista() {
  const mio = ++turno; // si llega tarde la respuesta de un filtro viejo, se descarta
  const q = new URLSearchParams({ pagina, tamano: TAMANO });
  for (const [k, v] of new FormData($("#filtros"))) if (v) q.set(k, v);
  const { items, total } = await api("/incidencias?" + q);
  if (mio !== turno) return;
  $("#filas").replaceChildren(...items.map((i) => {
    const abrir = crear("button", { type: "button", onclick: () => abrirDetalle(i.id) }, i.titulo);
    const p = crear("span", { className: "prioridad" }, NOMBRES[i.prioridad]);
    p.style.setProperty("--c", `var(--${i.prioridad})`);
    return crear("tr", {},
      crear("td", {}, String(i.id)), crear("td", {}, abrir), crear("td", {}, p),
      crear("td", { className: `estado estado-${i.estado}` }, NOMBRES[i.estado]),
      crear("td", {}, nombreDe(i.responsable_id)), crear("td", {}, i.fecha_registro));
  }));
  const paginas = Math.max(1, Math.ceil(total / TAMANO));
  $("#vacio").hidden = total > 0;
  $("#conteo").textContent = `${total} ${total === 1 ? "incidencia" : "incidencias"}, página ${pagina} de ${paginas}`;
  $("#anterior").disabled = pagina <= 1;
  $("#siguiente").disabled = pagina >= paginas;
}
const recargar = () => cargarLista().catch((e) => avisar(e.message));
$("#anterior").addEventListener("click", () => { pagina--; recargar(); });
$("#siguiente").addEventListener("click", () => { pagina++; recargar(); });
let espera;
$("#filtros").addEventListener("input", () => { clearTimeout(espera); espera = setTimeout(() => { pagina = 1; recargar(); }, 250); });
$("#filtros").addEventListener("reset", () => setTimeout(() => { pagina = 1; recargar(); }));
$("#filtros").addEventListener("submit", (e) => e.preventDefault());

// --- Alta -----------------------------------------------------------------
$("#nueva").addEventListener("click", () => {
  const f = $("#form-nueva");
  f.reset();
  $(".error", f).textContent = "";
  f.prioridad.value = "media";
  f.fecha_registro.value = f.fecha_registro.max = fechaLocal();
  $("#dialogo-nueva").showModal();
});
alEnviar("#form-nueva", async (d) => {
  d.responsable_id = d.responsable_id ? Number(d.responsable_id) : null;
  const i = await api("/incidencias", "POST", d);
  $("#dialogo-nueva").close();
  avisar(i.posibles_duplicadas.length
    ? `Incidencia ${i.id} registrada. Revise la ${i.posibles_duplicadas[0]}: tiene el mismo título.`
    : `Incidencia ${i.id} registrada.`);
  pagina = 1;
  recargar();
});

// --- Detalle --------------------------------------------------------------
async function abrirDetalle(id) {
  try {
    const [i, historial] = await Promise.all([api(`/incidencias/${id}`), api(`/incidencias/${id}/historial`)]);
    pintarDetalle(i, historial);
    if (!$("#dialogo-detalle").open) $("#dialogo-detalle").showModal();
  } catch (e) { avisar(e.message); }
}
function pintarDetalle(i, historial) {
  actual = i;
  const f = $("#form-detalle"), cerrada = i.estado === "cerrada";
  const puede = yo.rol === "admin" || [i.creador_id, i.responsable_id].includes(yo.id);
  $("#d-titulo").textContent = `N.º ${i.id}: ${i.titulo}`;
  $("#d-resumen").textContent = `${NOMBRES[i.estado]}. Registrada el ${i.fecha_registro} por ${nombreDe(i.creador_id)}.`
    + (i.fecha_resolucion ? ` Resuelta el ${i.fecha_resolucion}.` : "")
    + (cerrada ? " Está cerrada: reábrala para modificarla." : puede ? "" : " Solo lectura: no es su incidencia.");
  for (const c of ["titulo", "descripcion", "prioridad"]) f[c].value = i[c];
  f.responsable_id.value = i.responsable_id ?? "";
  $("#d-campos").disabled = cerrada || !puede;
  $(".error", f).textContent = "";
  const botones = puede ? SIGUIENTES[i.estado].map(([estado, texto]) =>
    crear("button", { type: "button", onclick: () => accion(() => api(`/incidencias/${i.id}/estado`, "PUT", { estado })) }, texto)) : [];
  if (cerrada && puede) botones.push(crear("button", { type: "button", onclick: () => accion(() => api(`/incidencias/${i.id}/reapertura`, "POST")) }, "Reabrir"));
  if (yo.rol === "admin") botones.push(crear("button", { type: "button", className: "peligro", onclick: eliminar }, "Eliminar"));
  $("#d-estados").replaceChildren(...botones);
  $("#d-historial").replaceChildren(...historial.map((h) => {
    const valor = (v) => (v === null || v === "") ? "vacío" : h.campo === "responsable_id" ? nombreDe(v) : NOMBRES[v] ?? v;
    const texto = h.campo === "creacion" ? "Incidencia registrada" : `${CAMPOS[h.campo]}: de ${valor(h.anterior)} a ${valor(h.nuevo)}`;
    return crear("li", {}, texto, crear("br"), crear("small", {}, `${h.autor}, ${new Date(h.fecha).toLocaleString("es-EC")}`));
  }));
}
async function accion(llamada) {
  try {
    await llamada();
    await abrirDetalle(actual.id);
    recargar();
  } catch (e) { $("#form-detalle .error").textContent = e.message; }
}
async function eliminar() {
  if (!confirm(`¿Eliminar la incidencia ${actual.id}? Se borra también su historial.`)) return;
  try {
    await api(`/incidencias/${actual.id}`, "DELETE");
    $("#dialogo-detalle").close();
    avisar("Incidencia eliminada.");
    recargar();
  } catch (e) { $("#form-detalle .error").textContent = e.message; }
}
alEnviar("#form-detalle", async (d) => {
  const nuevo = d.responsable_id ? Number(d.responsable_id) : null;
  await api(`/incidencias/${actual.id}`, "PATCH", { titulo: d.titulo, descripcion: d.descripcion, prioridad: d.prioridad });
  if (nuevo !== actual.responsable_id) await api(`/incidencias/${actual.id}/responsable`, "PUT", { responsable_id: nuevo });
  await abrirDetalle(actual.id);
  avisar("Cambios guardados.");
  recargar();
});

// --- Indicadores y monitoreo ----------------------------------------------
function cifras(destino, pares) {
  $(destino).replaceChildren(...pares.map(([t, v]) => crear("div", {}, crear("dt", {}, t), crear("dd", {}, String(v)))));
}
function barras(titulo, datos, orden, color) {
  const pares = orden ? orden.map((k) => [k, datos[k]]) : Object.entries(datos);
  const max = Math.max(1, ...pares.map(([, n]) => n));
  return crear("div", { className: "grafico" }, crear("h2", {}, titulo), ...pares.map(([k, n]) => {
    const barra = crear("i");
    barra.style.width = `${(100 * n) / max}%`;
    if (color) barra.style.setProperty("--c", `var(--${k})`);
    return crear("div", { className: "fila-barra" }, crear("span", {}, NOMBRES[k] ?? k), barra, crear("b", {}, String(n)));
  }));
}
async function cargarPanel() {
  const d = await api("/indicadores");
  cifras("#cifras", [
    ["Total", d.total], ["Abiertas", d.abiertas], ["Críticas abiertas", d.criticas_abiertas],
    ["Resueltas o cerradas", `${d.porcentaje_resueltas} %`],
    ["Días promedio de resolución", d.promedio_dias_resolucion ?? "Sin datos"],
    ["Días de la abierta más antigua", d.dias_mas_antigua_abierta],
  ]);
  $("#graficos").replaceChildren(
    barras("Por estado", d.por_estado, ESTADOS), barras("Por prioridad", d.por_prioridad, PRIORIDADES, true),
    barras("Abiertas por responsable", d.abiertas_por_responsable));
}
async function cargarMonitoreo() {
  const [m, salud] = await Promise.all([api("/metricas"), fetch("/health").then((r) => r.json())]);
  cifras("#cifras-monitoreo", [
    ["Estado del servicio", salud.estado], ["Base de datos", salud.base_datos], ["Ambiente", salud.ambiente],
    ["Minutos activo", Math.floor(m.segundos_activo / 60)], ["Solicitudes", m.solicitudes],
    ["Errores 5xx", `${m.porcentaje_errores} %`], ["Latencia p95", `${m.latencia_ms.p95} ms`],
  ]);
  $("#graficos-monitoreo").replaceChildren(
    barras("Respuestas por código HTTP", m.por_codigo), barras("Rutas más usadas", m.por_ruta));
}
$("#refrescar").addEventListener("click", () => cargarMonitoreo().catch((e) => avisar(e.message)));

// --- Arranque -------------------------------------------------------------
opciones($("#filtros [name=estado]"), ESTADOS.map((e) => [e, NOMBRES[e]]));
$$("select[name=prioridad]").forEach((s) => opciones(s, PRIORIDADES.map((p) => [p, NOMBRES[p]])));
if (token) entrar().catch(mostrarAcceso); else mostrarAcceso();
