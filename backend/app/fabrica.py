"""Fábrica de la aplicación Flask."""

import logging
import time
import uuid
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from flask import Flask, g, request

from .api import rutas
from .api.errores import registrar_errores
from .config import Config
from .dominio.enums import Rol
from .infraestructura.db import crear_motor, preparar_esquema
from .infraestructura.metricas import Metricas
from .infraestructura.registro import configurar_logs
from .infraestructura.repositorios_sql import IncidenciasSQL, SesionesSQL, UsuariosSQL
from .servicios.gestor_incidencias import GestorIncidencias
from .servicios.gestor_usuarios import GestorUsuarios

log = logging.getLogger("incidentflow")


class Servicios:
    """Arma los gestores de una petición sobre una sola transacción."""

    def __init__(self, app, conexion):
        zona = ZoneInfo(app.config["IF"].zona_horaria)
        self.repo_incidencias = IncidenciasSQL(conexion)
        repo_usuarios = UsuariosSQL(conexion)
        self.hoy = lambda: datetime.now(zona).date()
        self.incidencias = GestorIncidencias(self.repo_incidencias, repo_usuarios, self.hoy)
        self.usuarios = GestorUsuarios(
            repo_usuarios,
            SesionesSQL(conexion),
            lambda: datetime.now(UTC),
            app.config["IF"].horas_sesion,
        )


def crear_app(config: Config | None = None) -> Flask:
    config = config or Config.desde_entorno()
    configurar_logs(config.nivel_log)
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.config["IF"] = config
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    app.extensions["motor"] = crear_motor(config.url_base)
    app.extensions["metricas"] = Metricas()
    app.extensions["servicios"] = Servicios

    preparar_esquema(app.extensions["motor"])
    _crear_admin(app, config)
    _instrumentar(app)
    registrar_errores(app)
    app.register_blueprint(rutas)
    log.info("aplicacion_iniciada", extra={"ambiente": config.ambiente, "version": config.version})
    return app


def _crear_admin(app: Flask, config: Config) -> None:
    if not (config.admin_correo and config.admin_clave):
        return
    with app.extensions["motor"].begin() as conexion:
        if UsuariosSQL(conexion).por_correo(config.admin_correo.lower()) is None:
            Servicios(app, conexion).usuarios.registrar(
                "Administración", config.admin_correo, config.admin_clave, Rol.ADMIN
            )
            log.info("administrador_creado", extra={"correo": config.admin_correo})


def _instrumentar(app: Flask) -> None:
    @app.before_request
    def _iniciar():
        g.inicio = time.perf_counter()
        g.solicitud_id = request.headers.get("X-Request-ID", "")[:64] or uuid.uuid4().hex[:12]

    @app.after_request
    def _terminar(respuesta):
        ms = round((time.perf_counter() - g.inicio) * 1000, 1)
        ruta = request.url_rule.rule if request.url_rule else "sin_ruta"
        es_salud = ruta == "/health"
        if not es_salud:  # la sonda corre cada pocos segundos y falsearía las métricas
            app.extensions["metricas"].registrar(
                f"{request.method} {ruta}", respuesta.status_code, ms
            )
        nivel = logging.INFO
        if respuesta.status_code >= 500:
            nivel = logging.ERROR
        elif respuesta.status_code >= 400:
            nivel = logging.WARNING
        elif es_salud:
            nivel = logging.DEBUG
        log.log(
            nivel,
            "solicitud",
            extra={
                "solicitud_id": g.solicitud_id,
                "metodo": request.method,
                "ruta": request.path,
                "codigo": respuesta.status_code,
                "ms": ms,
                "usuario_id": getattr(g, "usuario_id", None),
            },
        )
        respuesta.headers["X-Request-ID"] = g.solicitud_id
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta
