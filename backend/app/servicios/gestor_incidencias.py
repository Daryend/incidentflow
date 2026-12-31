"""GestorIncidencias: casos de uso de incidencias y control de permisos."""

from collections.abc import Callable
from datetime import date

from ..dominio.enums import Estado, Prioridad
from ..dominio.errores import DatoInvalido, NoEncontrado, PermisoDenegado
from ..dominio.incidencia import Incidencia
from ..dominio.repositorios import RepositorioIncidencias, RepositorioUsuarios
from ..dominio.usuario import Usuario

TAMANO_MAXIMO = 100
PAGINA_MAXIMA = 1_000_000
ID_MAXIMO = 2_147_483_647


def leer_fecha(valor, campo: str) -> date | None:
    if valor in (None, ""):
        return None
    try:
        fecha = date.fromisoformat(valor)
        if fecha.isoformat() != valor:  # fromisoformat también admite 20261230 y 2026-W53-3
            raise ValueError
        return fecha
    except (TypeError, ValueError):
        raise DatoInvalido(
            f"{campo} debe tener el formato AAAA-MM-DD.", f"{campo}_invalida"
        ) from None


class GestorIncidencias:
    def __init__(
        self,
        incidencias: RepositorioIncidencias,
        usuarios: RepositorioUsuarios,
        hoy: Callable[[], date],
    ):
        self._incidencias = incidencias
        self._usuarios = usuarios
        self._hoy = hoy

    def crear(self, actor: Usuario, datos: dict) -> tuple[Incidencia, list[int]]:
        fecha = leer_fecha(datos.get("fecha_registro"), "fecha_registro") or self._hoy()
        if fecha > self._hoy():
            raise DatoInvalido(
                "La fecha de registro no puede ser futura.", "fecha_registro_invalida"
            )
        incidencia = Incidencia.crear(
            datos.get("titulo"), datos.get("descripcion"), datos.get("prioridad"), fecha, actor.id
        )
        if datos.get("responsable_id") is not None:
            self._exigir_usuario(datos["responsable_id"])
            incidencia.asignar(datos["responsable_id"])
        similares = self._incidencias.similares_abiertas(incidencia.titulo)
        self._incidencias.agregar(incidencia)
        self._registrar(incidencia, actor)
        return incidencia, similares

    def obtener(self, incidencia_id: int) -> Incidencia:
        incidencia = self._incidencias.por_id(incidencia_id) if incidencia_id <= ID_MAXIMO else None
        if incidencia is None:
            raise NoEncontrado(f"No existe la incidencia {incidencia_id}.")
        return incidencia

    def buscar(self, filtros: dict, pagina: int = 1, tamano: int = 20):
        limpios = {}
        if filtros.get("estado"):
            limpios["estado"] = Estado.desde(filtros["estado"])
        if filtros.get("prioridad"):
            limpios["prioridad"] = Prioridad.desde(filtros["prioridad"])
        if filtros.get("responsable"):
            limpios["responsable"] = self._leer_responsable(filtros["responsable"])
        if filtros.get("texto"):
            limpios["texto"] = filtros["texto"].strip()
        pagina, tamano = min(max(1, pagina), PAGINA_MAXIMA), min(max(1, tamano), TAMANO_MAXIMO)
        return self._incidencias.buscar(limpios, pagina, tamano)

    def editar(self, actor: Usuario, incidencia_id: int, datos: dict) -> Incidencia:
        incidencia = self._para_editar(actor, incidencia_id)
        incidencia.editar(datos.get("titulo"), datos.get("descripcion"), datos.get("prioridad"))
        return self._guardar(incidencia, actor)

    def asignar(self, actor: Usuario, incidencia_id: int, responsable_id) -> Incidencia:
        incidencia = self._para_editar(actor, incidencia_id)
        if responsable_id is not None:
            self._exigir_usuario(responsable_id)
        incidencia.asignar(responsable_id)
        return self._guardar(incidencia, actor)

    def cambiar_estado(self, actor: Usuario, incidencia_id: int, estado, fecha=None) -> Incidencia:
        incidencia = self._para_editar(actor, incidencia_id)
        incidencia.cambiar_estado(estado, self._hoy(), leer_fecha(fecha, "fecha_resolucion"))
        return self._guardar(incidencia, actor)

    def reabrir(self, actor: Usuario, incidencia_id: int) -> Incidencia:
        incidencia = self._para_editar(actor, incidencia_id)
        incidencia.reabrir()
        return self._guardar(incidencia, actor)

    def eliminar(self, actor: Usuario, incidencia_id: int) -> None:
        if not actor.puede_eliminar():
            raise PermisoDenegado("Solo un administrador puede eliminar incidencias.")
        self.obtener(incidencia_id)
        self._incidencias.eliminar(incidencia_id)

    def historial(self, incidencia_id: int) -> list[dict]:
        self.obtener(incidencia_id)
        return self._incidencias.historial(incidencia_id)

    # --- apoyo -----------------------------------------------------------
    def _para_editar(self, actor: Usuario, incidencia_id: int) -> Incidencia:
        incidencia = self.obtener(incidencia_id)
        if not actor.puede_editar(incidencia):
            raise PermisoDenegado(
                "Solo el creador, el responsable o un administrador puede editar."
            )
        return incidencia

    def _exigir_usuario(self, usuario_id) -> None:
        valido = (
            isinstance(usuario_id, int)
            and not isinstance(usuario_id, bool)
            and 0 < usuario_id <= ID_MAXIMO
        )
        if not valido or self._usuarios.por_id(usuario_id) is None:
            raise DatoInvalido(
                "El responsable debe ser un usuario registrado.", "responsable_invalido"
            )

    @staticmethod
    def _leer_responsable(valor):
        if valor == "sin_asignar":
            return None
        try:
            numero = int(valor)
            if not 0 < numero <= ID_MAXIMO:
                raise ValueError
            return numero
        except ValueError:
            raise DatoInvalido(
                "El filtro responsable debe ser un id.", "responsable_invalido"
            ) from None

    def _guardar(self, incidencia: Incidencia, actor: Usuario) -> Incidencia:
        self._incidencias.guardar(incidencia)
        self._registrar(incidencia, actor)
        return incidencia

    def _registrar(self, incidencia: Incidencia, actor: Usuario) -> None:
        cambios = incidencia.extraer_cambios()
        if cambios:
            self._incidencias.anotar_cambios(incidencia.id, actor.id, cambios)
