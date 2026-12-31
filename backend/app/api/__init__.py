"""Rutas HTTP. Traducen peticiones a casos de uso y no contienen reglas de negocio."""

from flask import Blueprint

rutas = Blueprint("api", __name__)

from . import autenticacion, incidencias, operacion  # noqa: E402,F401
