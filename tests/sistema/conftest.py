"""Sistema: caja negra contra la aplicación desplegada en contenedores."""

import os
import uuid

import pytest
import requests

URL = os.environ.get("URL_SISTEMA", "http://localhost:8082")


def pytest_configure(config):
    config.addinivalue_line("markers", "navegador: prueba con un navegador real")


class Persona:
    def __init__(self, correo, clave):
        self.correo, self.clave = correo, clave
        r = requests.post(f"{URL}/api/sesion", json={"correo": correo, "clave": clave}, timeout=10)
        r.raise_for_status()
        self.id = r.json()["usuario"]["id"]
        self.cabeceras = {"Authorization": f"Bearer {r.json()['token']}"}

    def pedir(self, metodo, ruta, **kwargs):
        return requests.request(metodo, URL + ruta, headers=self.cabeceras, timeout=10, **kwargs)

    def crear(self, titulo, prioridad="media"):
        r = self.pedir("POST", "/api/incidencias", json={"titulo": titulo, "prioridad": prioridad})
        assert r.status_code == 201, r.text
        return r.json()["id"]


def cuenta(nombre):
    correo, clave = f"{uuid.uuid4().hex[:10]}@sistema.ec", "clave-de-sistema"
    r = requests.post(
        f"{URL}/api/usuarios", json={"nombre": nombre, "correo": correo, "clave": clave}, timeout=10
    )
    assert r.status_code == 201, r.text
    return Persona(correo, clave)


@pytest.fixture(scope="session")
def url():
    return URL


@pytest.fixture
def ana():
    return cuenta("Ana Vera")


@pytest.fixture
def luis():
    return cuenta("Luis Mora")


@pytest.fixture
def admin():
    if not os.environ.get("ADMIN_CLAVE"):
        pytest.skip("Defina ADMIN_CORREO y ADMIN_CLAVE")
    return Persona(os.environ["ADMIN_CORREO"], os.environ["ADMIN_CLAVE"])


@pytest.fixture(scope="session")
def navegador():
    sync = pytest.importorskip("playwright.sync_api")
    with sync.sync_playwright() as p:
        nombre = os.environ.get("NAVEGADOR", "chromium")
        n = getattr(p, nombre).launch(executable_path=os.environ.get("NAVEGADOR_RUTA") or None)
        yield n
        n.close()


@pytest.fixture
def abrir(navegador):
    """Abre la aplicación con la sesión iniciada desde el formulario."""
    contextos = []

    def _abrir(persona, ancho=1280, alto=800):
        contexto = navegador.new_context(viewport={"width": ancho, "height": alto}, locale="es-EC")
        contextos.append(contexto)
        pagina = contexto.new_page()
        pagina.goto(URL)
        ingreso = pagina.locator("#form-ingreso")
        ingreso.get_by_label("Correo").fill(persona.correo)
        ingreso.get_by_label("Contraseña").fill(persona.clave)
        ingreso.get_by_role("button", name="Iniciar sesión").click()
        pagina.get_by_role("heading", name="Incidencias").wait_for()
        return pagina

    yield _abrir
    for c in contextos:
        c.close()
