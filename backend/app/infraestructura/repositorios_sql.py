"""Implementación de los repositorios con SQLAlchemy Core."""

from datetime import UTC, datetime

from sqlalchemy import delete, func, insert, or_, select, update

from ..dominio.enums import Estado, Prioridad, Rol
from ..dominio.incidencia import Incidencia
from ..dominio.usuario import Usuario
from .db import historial, incidencias, sesiones, usuarios


class UsuariosSQL:
    def __init__(self, conexion):
        self._cx = conexion

    @staticmethod
    def _a_objeto(fila) -> Usuario | None:
        if fila is None:
            return None
        return Usuario(fila.nombre, fila.correo, fila.clave_hash, Rol(fila.rol), fila.id)

    def agregar(self, usuario: Usuario) -> Usuario:
        usuario.id = self._cx.execute(
            insert(usuarios).values(
                nombre=usuario.nombre,
                correo=usuario.correo,
                clave_hash=usuario.clave_hash,
                rol=usuario.rol.value,
            )
        ).inserted_primary_key[0]
        return usuario

    def por_id(self, usuario_id: int) -> Usuario | None:
        return self._a_objeto(
            self._cx.execute(select(usuarios).where(usuarios.c.id == usuario_id)).first()
        )

    def por_correo(self, correo: str) -> Usuario | None:
        return self._a_objeto(
            self._cx.execute(select(usuarios).where(usuarios.c.correo == correo)).first()
        )

    def listar(self) -> list[Usuario]:
        filas = self._cx.execute(select(usuarios).order_by(usuarios.c.nombre, usuarios.c.id))
        return [self._a_objeto(f) for f in filas]


class SesionesSQL:
    def __init__(self, conexion):
        self._cx = conexion

    def abrir(self, huella: str, usuario_id: int, expira_en: datetime) -> None:
        self._cx.execute(delete(sesiones).where(sesiones.c.expira_en < datetime.now(UTC)))
        self._cx.execute(
            insert(sesiones).values(huella=huella, usuario_id=usuario_id, expira_en=expira_en)
        )

    def usuario_vigente(self, huella: str, ahora: datetime) -> int | None:
        return self._cx.execute(
            select(sesiones.c.usuario_id).where(
                sesiones.c.huella == huella, sesiones.c.expira_en > ahora
            )
        ).scalar()

    def cerrar(self, huella: str) -> None:
        self._cx.execute(delete(sesiones).where(sesiones.c.huella == huella))


class IncidenciasSQL:
    def __init__(self, conexion):
        self._cx = conexion

    @staticmethod
    def _a_objeto(f) -> Incidencia | None:
        if f is None:
            return None
        return Incidencia(
            titulo=f.titulo,
            descripcion=f.descripcion,
            prioridad=Prioridad(f.prioridad),
            fecha_registro=f.fecha_registro,
            creador_id=f.creador_id,
            estado=Estado(f.estado),
            responsable_id=f.responsable_id,
            fecha_resolucion=f.fecha_resolucion,
            id=f.id,
        )

    @staticmethod
    def _valores(i: Incidencia) -> dict:
        return {
            "titulo": i.titulo,
            "descripcion": i.descripcion,
            "prioridad": i.prioridad.value,
            "estado": i.estado.value,
            "fecha_registro": i.fecha_registro,
            "fecha_resolucion": i.fecha_resolucion,
            "creador_id": i.creador_id,
            "responsable_id": i.responsable_id,
        }

    def agregar(self, incidencia: Incidencia) -> Incidencia:
        resultado = self._cx.execute(insert(incidencias).values(**self._valores(incidencia)))
        incidencia.id = resultado.inserted_primary_key[0]
        return incidencia

    def por_id(self, incidencia_id: int) -> Incidencia | None:
        return self._a_objeto(
            self._cx.execute(select(incidencias).where(incidencias.c.id == incidencia_id)).first()
        )

    def guardar(self, incidencia: Incidencia) -> None:
        self._cx.execute(
            update(incidencias)
            .where(incidencias.c.id == incidencia.id)
            .values(**self._valores(incidencia))
        )

    def eliminar(self, incidencia_id: int) -> None:
        self._cx.execute(delete(incidencias).where(incidencias.c.id == incidencia_id))

    def buscar(self, filtros: dict, pagina: int, tamano: int):
        condiciones = []
        if "estado" in filtros:
            condiciones.append(incidencias.c.estado == filtros["estado"].value)
        if "prioridad" in filtros:
            condiciones.append(incidencias.c.prioridad == filtros["prioridad"].value)
        if "responsable" in filtros:
            condiciones.append(incidencias.c.responsable_id == filtros["responsable"])
        if "texto" in filtros:
            # autoescape: % y _ se buscan como texto, no como comodines de SQL
            condiciones.append(
                or_(
                    incidencias.c.titulo.icontains(filtros["texto"], autoescape=True),
                    incidencias.c.descripcion.icontains(filtros["texto"], autoescape=True),
                )
            )
        total = self._cx.execute(
            select(func.count()).select_from(incidencias).where(*condiciones)
        ).scalar_one()
        filas = self._cx.execute(
            select(incidencias)
            .where(*condiciones)
            .order_by(incidencias.c.id.desc())
            .limit(tamano)
            .offset((pagina - 1) * tamano)
        )
        return [self._a_objeto(f) for f in filas], total

    def similares_abiertas(self, titulo: str) -> list[int]:
        return list(
            self._cx.execute(
                select(incidencias.c.id).where(
                    func.lower(incidencias.c.titulo) == titulo.lower(),
                    incidencias.c.estado.in_([Estado.PENDIENTE.value, Estado.EN_PROCESO.value]),
                )
            ).scalars()
        )

    def anotar_cambios(self, incidencia_id: int, autor_id: int, cambios) -> None:
        self._cx.execute(
            insert(historial),
            [
                {
                    "incidencia_id": incidencia_id,
                    "autor_id": autor_id,
                    "campo": c.campo,
                    "anterior": c.anterior,
                    "nuevo": c.nuevo,
                }
                for c in cambios
            ],
        )

    def historial(self, incidencia_id: int) -> list[dict]:
        filas = self._cx.execute(
            select(historial, usuarios.c.nombre.label("autor"))
            .join(usuarios, usuarios.c.id == historial.c.autor_id)
            .where(historial.c.incidencia_id == incidencia_id)
            .order_by(historial.c.id)
        )
        return [
            {
                "campo": f.campo,
                "anterior": f.anterior,
                "nuevo": f.nuevo,
                "autor": f.autor,
                "fecha": f.fecha.isoformat(),
            }
            for f in filas
        ]

    def resumen(self) -> list[dict]:
        filas = self._cx.execute(
            select(
                incidencias.c.estado,
                incidencias.c.prioridad,
                incidencias.c.fecha_registro,
                incidencias.c.fecha_resolucion,
                usuarios.c.nombre.label("responsable"),
            ).join(usuarios, usuarios.c.id == incidencias.c.responsable_id, isouter=True)
        )
        return [dict(f._mapping) for f in filas]
