"""Configuración leída solo de variables de entorno."""

import os
from dataclasses import dataclass, field

AMBIENTES = ("desarrollo", "pruebas", "produccion")


@dataclass(frozen=True)
class Config:
    ambiente: str = "desarrollo"
    url_base: str = field(default="sqlite:///incidentflow.db", repr=False)
    nivel_log: str = "INFO"
    zona_horaria: str = "America/Guayaquil"
    horas_sesion: int = 8
    version: str = "1.0.0"
    admin_correo: str | None = None
    admin_clave: str | None = field(default=None, repr=False)

    @classmethod
    def desde_entorno(cls, env=os.environ) -> "Config":
        config = cls(
            ambiente=env.get("APP_AMBIENTE", cls.ambiente),
            url_base=env.get("DATABASE_URL", "sqlite:///incidentflow.db"),
            nivel_log=env.get("LOG_LEVEL", cls.nivel_log).upper(),
            zona_horaria=env.get("TZ_APP", cls.zona_horaria),
            horas_sesion=int(env.get("HORAS_SESION", cls.horas_sesion)),
            version=env.get("APP_VERSION", cls.version),
            admin_correo=env.get("ADMIN_CORREO") or None,
            admin_clave=env.get("ADMIN_CLAVE") or None,
        )
        if config.ambiente not in AMBIENTES:
            raise ValueError(f"APP_AMBIENTE debe ser uno de {AMBIENTES}.")
        if config.ambiente == "produccion":
            if config.url_base.startswith("sqlite"):
                raise ValueError("Producción exige PostgreSQL: defina DATABASE_URL.")
            if len(config.admin_clave or "") < 12:
                raise ValueError("Producción exige ADMIN_CLAVE de 12 caracteres o más.")
        return config
