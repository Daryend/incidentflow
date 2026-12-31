"""GestorUsuarios: registro, inicio y cierre de sesión."""

import hashlib
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta

from ..dominio.enums import Rol
from ..dominio.errores import CorreoDuplicado, CredencialesInvalidas
from ..dominio.repositorios import RepositorioUsuarios
from ..dominio.usuario import Usuario


def huella(token: str) -> str:
    """En la base se guarda la huella del token, nunca el token."""
    return hashlib.sha256(token.encode()).hexdigest()


class GestorUsuarios:
    def __init__(
        self,
        usuarios: RepositorioUsuarios,
        sesiones,
        ahora: Callable[[], datetime],
        horas_sesion: int = 8,
    ):
        self._usuarios = usuarios
        self._sesiones = sesiones
        self._ahora = ahora
        self._duracion = timedelta(hours=horas_sesion)

    def registrar(self, nombre, correo, clave, rol: Rol = Rol.USUARIO) -> Usuario:
        usuario = Usuario.registrar(nombre, correo, clave, rol)
        if self._usuarios.por_correo(usuario.correo):
            raise CorreoDuplicado("Ya existe una cuenta con ese correo.")
        return self._usuarios.agregar(usuario)

    def iniciar_sesion(self, correo, clave) -> tuple[Usuario, str]:
        correo = correo.strip().lower() if isinstance(correo, str) else ""
        usuario = self._usuarios.por_correo(correo)
        if usuario is None or not usuario.verificar_clave(clave):
            raise CredencialesInvalidas("Correo o contraseña incorrectos.")
        token = secrets.token_urlsafe(32)
        self._sesiones.abrir(huella(token), usuario.id, self._ahora() + self._duracion)
        return usuario, token

    def usuario_de(self, token: str) -> Usuario | None:
        usuario_id = self._sesiones.usuario_vigente(huella(token), self._ahora())
        return self._usuarios.por_id(usuario_id) if usuario_id else None

    def cerrar_sesion(self, token: str) -> None:
        self._sesiones.cerrar(huella(token))

    def listar(self) -> list[Usuario]:
        return self._usuarios.listar()
