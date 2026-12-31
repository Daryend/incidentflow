from enum import StrEnum

from .errores import DatoInvalido


class _EnumValidado(StrEnum):
    @classmethod
    def desde(cls, valor):
        """Convierte texto a enum o lanza DatoInvalido con los valores admitidos."""
        try:
            return cls(str(valor).strip().lower())
        except ValueError:
            admitidos = ", ".join(cls)
            nombre = cls.__name__.lower()
            raise DatoInvalido(
                f"El campo {nombre} debe ser uno de: {admitidos}.", f"{nombre}_invalido"
            ) from None


class Prioridad(_EnumValidado):
    BAJA = "baja"
    MEDIA = "media"
    ALTA = "alta"
    CRITICA = "critica"


class Estado(_EnumValidado):
    PENDIENTE = "pendiente"
    EN_PROCESO = "en_proceso"
    RESUELTA = "resuelta"
    CERRADA = "cerrada"


class Rol(_EnumValidado):
    ADMIN = "admin"
    USUARIO = "usuario"
