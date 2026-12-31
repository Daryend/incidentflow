"""Clase Usuario: identidad, contraseña cifrada con hash y permisos."""

import re
from dataclasses import dataclass

from werkzeug.security import check_password_hash, generate_password_hash

from .enums import Rol
from .errores import DatoInvalido

CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CLAVE_MINIMA = 8
NOMBRE_MAXIMO = 80


@dataclass
class Usuario:
    nombre: str
    correo: str
    clave_hash: str
    rol: Rol = Rol.USUARIO
    id: int | None = None

    @classmethod
    def registrar(cls, nombre: str, correo: str, clave: str, rol: Rol = Rol.USUARIO) -> "Usuario":
        nombre = nombre.strip() if isinstance(nombre, str) else ""
        correo = correo.strip().lower() if isinstance(correo, str) else ""
        if not 1 <= len(nombre) <= NOMBRE_MAXIMO:
            raise DatoInvalido(
                f"El nombre debe tener entre 1 y {NOMBRE_MAXIMO} caracteres.", "nombre_invalido"
            )
        if len(correo) > 120 or not CORREO.match(correo):
            raise DatoInvalido("El correo no tiene un formato válido.", "correo_invalido")
        if not isinstance(clave, str) or len(clave) < CLAVE_MINIMA:
            raise DatoInvalido(
                f"La contraseña debe tener al menos {CLAVE_MINIMA} caracteres.", "clave_invalida"
            )
        return cls(nombre, correo, generate_password_hash(clave, method="scrypt"), rol)

    def verificar_clave(self, clave: str) -> bool:
        return isinstance(clave, str) and check_password_hash(self.clave_hash, clave)

    @property
    def es_admin(self) -> bool:
        return self.rol == Rol.ADMIN

    def puede_editar(self, incidencia) -> bool:
        """Edita quien administra, quien creó la incidencia o quien la atiende."""
        return self.es_admin or self.id in (incidencia.creador_id, incidencia.responsable_id)

    def puede_eliminar(self) -> bool:
        return self.es_admin

    def a_dict(self) -> dict:
        return {"id": self.id, "nombre": self.nombre, "correo": self.correo, "rol": self.rol.value}
