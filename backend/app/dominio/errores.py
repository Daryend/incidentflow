"""Excepciones del dominio. Cada una lleva un código estable para la API."""


class ErrorDominio(Exception):
    codigo = "error_dominio"

    def __init__(self, mensaje: str, codigo: str | None = None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        if codigo:
            self.codigo = codigo


class DatoInvalido(ErrorDominio):
    codigo = "dato_invalido"


class TransicionInvalida(ErrorDominio):
    codigo = "transicion_invalida"


class IncidenciaCerrada(ErrorDominio):
    codigo = "incidencia_cerrada"


class NoEncontrado(ErrorDominio):
    codigo = "no_encontrado"


class PermisoDenegado(ErrorDominio):
    codigo = "permiso_denegado"


class CredencialesInvalidas(ErrorDominio):
    codigo = "credenciales_invalidas"


class CorreoDuplicado(ErrorDominio):
    codigo = "correo_duplicado"
