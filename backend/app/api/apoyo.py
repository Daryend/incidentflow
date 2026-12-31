from contextlib import contextmanager
from functools import wraps

from flask import current_app, g, request

from ..dominio.errores import CredencialesInvalidas, DatoInvalido


@contextmanager
def servicios():
    """Una transacción por petición: confirma al salir bien y revierte si hay error."""
    with current_app.extensions["motor"].begin() as conexion:
        yield current_app.extensions["servicios"](current_app, conexion)


def token_de_cabecera() -> str:
    esquema, _, token = request.headers.get("Authorization", "").partition(" ")
    return token if esquema == "Bearer" else ""


def con_sesion(vista):
    """Exige un token vigente y entrega a la vista los servicios y el usuario."""

    @wraps(vista)
    def envoltura(*args, **kwargs):
        with servicios() as s:
            usuario = s.usuarios.usuario_de(token_de_cabecera())
            if usuario is None:
                raise CredencialesInvalidas("Inicie sesión para continuar.", "sesion_requerida")
            g.usuario_id = usuario.id
            return vista(s, usuario, *args, **kwargs)

    return envoltura


def cuerpo_json() -> dict:
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise DatoInvalido("El cuerpo debe ser un objeto JSON.", "json_invalido")
    return datos
