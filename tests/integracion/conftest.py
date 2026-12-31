"""Integración: API real sobre una base real. PostgreSQL en contenedores, SQLite sin Docker."""

import os

import pytest
from app import crear_app
from app.config import Config
from app.infraestructura.db import metadata
from sqlalchemy import create_engine, make_url, text

ADMIN = ("admin@prueba.ec", "admin-prueba-123")


@pytest.fixture(scope="session")
def url_base(tmp_path_factory):
    url = os.environ.get("DATABASE_URL_PRUEBAS")
    if not url:
        return f"sqlite:///{tmp_path_factory.mktemp('bd')}/pruebas.db"
    # Base propia: no toca los datos de la aplicación que corre en el mismo servidor.
    nombre = "integracion"
    motor = create_engine(url, isolation_level="AUTOCOMMIT")
    with motor.connect() as cx:
        cx.execute(text(f"DROP DATABASE IF EXISTS {nombre} WITH (FORCE)"))
        cx.execute(text(f"CREATE DATABASE {nombre}"))
    motor.dispose()
    return make_url(url).set(database=nombre).render_as_string(hide_password=False)


@pytest.fixture
def app(url_base):
    app = crear_app(
        Config(ambiente="pruebas", url_base=url_base, admin_correo=ADMIN[0], admin_clave=ADMIN[1])
    )
    yield app
    motor = app.extensions["motor"]
    metadata.drop_all(motor)
    motor.dispose()


class Cliente:
    """Cliente HTTP con la sesión de una persona."""

    def __init__(self, app, correo, clave):
        self._http = app.test_client()
        r = self._http.post("/api/sesion", json={"correo": correo, "clave": clave})
        self.usuario, self.token = r.json["usuario"], r.json["token"]

    def pedir(self, metodo, ruta, **kwargs):
        cabeceras = {"Authorization": f"Bearer {self.token}"}
        return self._http.open(ruta, method=metodo, headers=cabeceras, **kwargs)

    def crear(self, titulo="Falla", prioridad="media", **extra):
        r = self.pedir(
            "POST", "/api/incidencias", json={"titulo": titulo, "prioridad": prioridad, **extra}
        )
        assert r.status_code == 201, r.json
        return r.json


@pytest.fixture
def persona(app):
    def _crear(nombre):
        correo, clave = f"{nombre.lower()}@prueba.ec", "clave-de-prueba"
        r = app.test_client().post(
            "/api/usuarios", json={"nombre": nombre, "correo": correo, "clave": clave}
        )
        assert r.status_code == 201, r.json
        return Cliente(app, correo, clave)

    return _crear


@pytest.fixture
def ana(persona):
    return persona("Ana")


@pytest.fixture
def luis(persona):
    return persona("Luis")


@pytest.fixture
def admin(app):
    return Cliente(app, *ADMIN)
