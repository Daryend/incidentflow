"""Traduce excepciones a respuestas JSON uniformes."""

import logging

from flask import g, jsonify
from sqlalchemy.exc import DataError, IntegrityError, OperationalError
from sqlalchemy.exc import TimeoutError as TiempoAgotado
from werkzeug.exceptions import HTTPException

from ..dominio import errores as e

log = logging.getLogger("incidentflow")

CODIGOS_HTTP = {
    e.DatoInvalido: 400,
    e.CredencialesInvalidas: 401,
    e.PermisoDenegado: 403,
    e.NoEncontrado: 404,
    e.TransicionInvalida: 409,
    e.IncidenciaCerrada: 409,
    e.CorreoDuplicado: 409,
}


def _respuesta(codigo_http: int, codigo: str, mensaje: str):
    cuerpo = {
        "error": {"codigo": codigo, "mensaje": mensaje, "solicitud_id": g.get("solicitud_id")}
    }
    return jsonify(cuerpo), codigo_http


def registrar_errores(app) -> None:
    @app.errorhandler(e.ErrorDominio)
    def _dominio(error):
        return _respuesta(CODIGOS_HTTP.get(type(error), 400), error.codigo, error.mensaje)

    @app.errorhandler(IntegrityError)
    def _integridad(error):
        log.warning("conflicto_integridad", extra={"solicitud_id": g.get("solicitud_id")})
        return _respuesta(409, "conflicto", "El dato entra en conflicto con otro existente.")

    @app.errorhandler(DataError)
    def _dato_no_admitido(error):
        log.warning("dato_no_admitido", extra={"solicitud_id": g.get("solicitud_id")})
        return _respuesta(
            400, "dato_invalido", "Un dato contiene caracteres o valores no admitidos."
        )

    @app.errorhandler(OperationalError)
    @app.errorhandler(TiempoAgotado)
    def _base_caida(error):
        log.error(
            "base_de_datos_no_disponible",
            extra={"solicitud_id": g.get("solicitud_id"), "detalle": str(error)[:200]},
        )
        return _respuesta(503, "servicio_no_disponible", "Servicio no disponible. Intente luego.")

    @app.errorhandler(HTTPException)
    def _http(error):
        return _respuesta(error.code, error.name.lower().replace(" ", "_"), error.description)

    @app.errorhandler(Exception)
    def _inesperado(error):
        log.exception("error_inesperado", extra={"solicitud_id": g.get("solicitud_id")})
        return _respuesta(500, "error_interno", "Ocurrió un error interno.")
