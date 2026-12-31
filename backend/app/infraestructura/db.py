"""Esquema y conexión a la base de datos (PostgreSQL; SQLite para pruebas rápidas)."""

import logging
import time

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    event,
    func,
)
from sqlalchemy.exc import OperationalError

log = logging.getLogger("incidentflow")
metadata = MetaData()

usuarios = Table(
    "usuarios",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("nombre", String(80), nullable=False),
    Column("correo", String(120), nullable=False, unique=True),
    Column("clave_hash", String(255), nullable=False),
    Column("rol", String(20), nullable=False),
    Column("creado_en", DateTime(timezone=True), server_default=func.now()),
)

sesiones = Table(
    "sesiones",
    metadata,
    Column("huella", String(64), primary_key=True),
    Column("usuario_id", ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
    Column("expira_en", DateTime(timezone=True), nullable=False),
)

incidencias = Table(
    "incidencias",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("titulo", String(120), nullable=False),
    Column("descripcion", Text, nullable=False, default=""),
    Column("prioridad", String(20), nullable=False, index=True),
    Column("estado", String(20), nullable=False, index=True),
    Column("fecha_registro", Date, nullable=False),
    Column("fecha_resolucion", Date),
    Column("creador_id", ForeignKey("usuarios.id"), nullable=False),
    Column("responsable_id", ForeignKey("usuarios.id"), index=True),
)

historial = Table(
    "historial",
    metadata,
    Column("id", Integer, primary_key=True),
    Column(
        "incidencia_id",
        ForeignKey("incidencias.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("autor_id", ForeignKey("usuarios.id"), nullable=False),
    Column("campo", String(40), nullable=False),
    Column("anterior", Text),
    Column("nuevo", Text),
    Column("fecha", DateTime(timezone=True), server_default=func.now()),
)


def crear_motor(url: str):
    if url.startswith("sqlite"):
        motor = create_engine(url)

        @event.listens_for(motor, "connect")
        def _activar_claves(conexion, _):
            conexion.execute("PRAGMA foreign_keys=ON")

        return motor
    return create_engine(
        url,
        pool_size=10,
        max_overflow=5,
        pool_pre_ping=True,  # descarta conexiones muertas tras reiniciar la base
        pool_timeout=5,
        connect_args={"connect_timeout": 3},
    )


def preparar_esquema(motor, intentos: int = 10, espera: float = 2.0) -> None:
    """Crea las tablas que falten. Reintenta porque la base puede tardar en arrancar."""
    for n in range(1, intentos + 1):
        try:
            metadata.create_all(motor)
            return
        except OperationalError as error:
            log.warning(
                "base_no_disponible", extra={"intento": n, "detalle": str(error.orig)[:200]}
            )
            if n == intentos:
                raise
            time.sleep(espera)
