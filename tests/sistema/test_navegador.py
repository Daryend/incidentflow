"""Pruebas de sistema con navegador: formularios, usabilidad, compatibilidad y errores."""

import uuid

import pytest

pytestmark = pytest.mark.navegador


def titulo_unico(base):
    return f"{base} {uuid.uuid4().hex[:6]}"


@pytest.mark.caso("CP-W01")
def test_registrar_desde_el_formulario(ana, abrir, registrar):
    p, titulo = abrir(ana), titulo_unico("Proyector sin señal")
    p.get_by_role("button", name="Registrar incidencia").click()
    d = p.locator("#dialogo-nueva")
    d.get_by_label("Título").fill(titulo)
    d.get_by_label("Descripción").fill("Sala 3")
    d.get_by_label("Prioridad").select_option("alta")
    d.get_by_role("button", name="Registrar").click()
    fila = p.locator("#filas tr", has_text=titulo)
    fila.wait_for()
    registrar("fila visible: " + " | ".join(fila.locator("td").all_inner_texts()[2:5]))
    assert "Pendiente" in fila.inner_text() and "Alta" in fila.inner_text()


@pytest.mark.caso("CP-W02")
def test_validacion_del_formulario(ana, abrir, registrar):
    p = abrir(ana)
    p.get_by_role("button", name="Registrar incidencia").click()
    d = p.locator("#dialogo-nueva")
    d.get_by_role("button", name="Registrar").click()
    mensaje = d.locator(".error").inner_text()
    foco = p.evaluate("document.activeElement.name")
    d.get_by_label("Título").fill("x" * 130)
    largo = len(d.get_by_label("Título").input_value())
    registrar(f"'{mensaje}', foco en {foco}, el campo admite {largo} caracteres")
    assert "Título" in mensaje and "obligatorio" in mensaje
    assert foco == "titulo" and d.is_visible()


@pytest.mark.caso("CP-W03")
def test_cerrar_y_reabrir(ana, abrir, registrar):
    titulo = titulo_unico("Teclado")
    ana.crear(titulo)
    p = abrir(ana)
    p.get_by_role("button", name=titulo).click()
    d = p.locator("#dialogo-detalle")
    for boton in ("Iniciar atención", "Marcar resuelta", "Cerrar incidencia"):
        d.get_by_role("button", name=boton).click()
    d.get_by_role("button", name="Reabrir").wait_for()
    bloqueado = d.get_by_label("Título").is_disabled()
    d.get_by_role("button", name="Reabrir").click()
    d.get_by_role("button", name="Marcar resuelta").wait_for()
    registrar(f"cerrada: campos bloqueados {bloqueado}; reabierta: editable")
    assert bloqueado and d.get_by_label("Título").is_enabled()


@pytest.mark.caso("CP-W04")
def test_usabilidad_teclado_y_etiquetas(ana, abrir, registrar):
    p, titulo = abrir(ana), titulo_unico("Solo con teclado")
    sin_etiqueta = p.evaluate(
        "[...document.querySelectorAll('input,select,textarea')]"
        ".filter(c => !c.labels.length).length"
    )
    p.get_by_role("button", name="Registrar incidencia").focus()
    p.keyboard.press("Enter")
    p.keyboard.type(titulo)
    p.keyboard.press("Enter")
    p.locator("#filas tr", has_text=titulo).wait_for()
    p.get_by_role("button", name=titulo).press("Enter")
    p.locator("#dialogo-detalle").wait_for()
    p.keyboard.press("Escape")
    registrar(f"{sin_etiqueta} campos sin etiqueta; alta, detalle y cierre sin usar el ratón")
    assert sin_etiqueta == 0 and not p.locator("#dialogo-detalle").is_visible()


@pytest.mark.caso("CP-W05")
@pytest.mark.parametrize("ancho,alto", [(360, 740), (768, 1024), (1920, 1080)])
def test_compatibilidad_de_pantallas(ana, abrir, ancho, alto, registrar):
    p = abrir(ana, ancho, alto)
    ancho_real = p.evaluate("document.documentElement.scrollWidth")
    p.get_by_role("button", name="Indicadores").click()
    p.get_by_text("Por prioridad").wait_for()
    ancho_panel = p.evaluate("document.documentElement.scrollWidth")
    registrar(f"{ancho} px: contenido de {ancho_real} y {ancho_panel} px, sin desborde")
    assert ancho_real <= ancho and ancho_panel <= ancho


@pytest.mark.caso("CP-W06")
def test_aviso_si_el_servicio_cae(ana, abrir, registrar):
    p = abrir(ana)
    p.route("**/api/**", lambda ruta: ruta.abort())
    p.get_by_role("button", name="Indicadores").click()
    p.locator("#aviso:not(:empty)").wait_for()
    aviso = p.locator("#aviso").inner_text()
    p.unroute("**/api/**")
    p.get_by_role("button", name="Indicadores").click()
    p.get_by_text("Por prioridad").wait_for()
    registrar(f"mensaje '{aviso}'; al volver la conexión el panel carga")
    assert "conexión" in aviso


@pytest.mark.caso("CP-W07")
def test_html_en_el_titulo_no_se_ejecuta(ana, abrir, registrar):
    marca = uuid.uuid4().hex[:6]
    ana.crear(f"<img src=x onerror=window.hack=1> {marca}")
    p = abrir(ana)
    p.locator("#filas tr", has_text=marca).wait_for()
    ejecutado, imagenes = p.evaluate(
        "[window.hack ?? 0, document.querySelectorAll('#filas img').length]"
    )
    registrar(f"script ejecutado {bool(ejecutado)}, imágenes insertadas {imagenes}")
    assert not ejecutado and imagenes == 0


@pytest.mark.caso("CP-W08")
def test_filtros_y_cierre_de_sesion(ana, abrir, registrar):
    marca = uuid.uuid4().hex[:8]
    ana.crear(f"{marca} alta", "alta")
    ana.crear(f"{marca} baja", "baja")
    p = abrir(ana)
    p.get_by_label("Buscar").fill(marca)
    p.get_by_text("2 incidencias").wait_for()
    p.locator("#filtros").get_by_label("Prioridad").select_option("baja")
    p.get_by_text("1 incidencia,").wait_for()
    p.get_by_role("button", name="Cerrar sesión").click()
    p.locator("#form-ingreso").wait_for()
    p.reload()
    registrar("2 resultados por texto, 1 al agregar prioridad; al salir pide iniciar sesión")
    assert p.locator("#form-ingreso").is_visible()
