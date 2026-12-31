"""Salud, métricas e indicadores."""

import logging

from flask import current_app, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ..dominio.errores import PermisoDenegado
from ..servicios.indicadores import CalculadoraIndicadores
from . import rutas
from .apoyo import con_sesion

log = logging.getLogger("incidentflow")


@rutas.get("/health")
def salud():
    config = current_app.config["IF"]
    try:
        with current_app.extensions["motor"].connect() as conexion:
            conexion.execute(text("SELECT 1"))
        base = "ok"
    except SQLAlchemyError as error:
        log.error("salud_base_caida", extra={"detalle": str(error)[:200]})
        base = "caida"
    cuerpo = {
        "estado": "ok" if base == "ok" else "degradado",
        "base_datos": base,
        "ambiente": config.ambiente,
        "version": config.version,
    }
    return jsonify(cuerpo), 200 if base == "ok" else 503


@rutas.get("/api/metricas")
@con_sesion
def metricas(s, usuario):
    if not usuario.es_admin:
        raise PermisoDenegado("Solo un administrador puede ver las métricas.")
    return jsonify(current_app.extensions["metricas"].resumen())


@rutas.get("/api/indicadores")
@con_sesion
def indicadores(s, usuario):
    return jsonify(CalculadoraIndicadores(s.hoy()).calcular(s.repo_incidencias.resumen()))
