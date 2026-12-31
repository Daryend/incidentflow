"""Clase Incidencia: datos, máquina de estados e historial de cambios."""

from dataclasses import dataclass, field
from datetime import date

from .enums import Estado, Prioridad
from .errores import DatoInvalido, IncidenciaCerrada, TransicionInvalida

TITULO_MAXIMO = 120
DESCRIPCION_MAXIMA = 4000

TRANSICIONES = {
    Estado.PENDIENTE: {Estado.EN_PROCESO},
    Estado.EN_PROCESO: {Estado.PENDIENTE, Estado.RESUELTA},
    Estado.RESUELTA: {Estado.EN_PROCESO, Estado.CERRADA},
    Estado.CERRADA: set(),  # solo se sale con reabrir()
}


@dataclass(frozen=True)
class Cambio:
    """Una línea del historial: qué campo cambió, de qué valor a cuál."""

    campo: str
    anterior: str | None
    nuevo: str | None


def _validar_titulo(titulo) -> str:
    titulo = titulo.strip() if isinstance(titulo, str) else ""
    if not titulo:
        raise DatoInvalido("El título es obligatorio.", "titulo_requerido")
    if len(titulo) > TITULO_MAXIMO:
        raise DatoInvalido(
            f"El título admite hasta {TITULO_MAXIMO} caracteres.", "titulo_muy_largo"
        )
    return titulo


def _validar_descripcion(descripcion) -> str:
    descripcion = descripcion.strip() if isinstance(descripcion, str) else ""
    if len(descripcion) > DESCRIPCION_MAXIMA:
        raise DatoInvalido(
            f"La descripción admite hasta {DESCRIPCION_MAXIMA} caracteres.",
            "descripcion_muy_larga",
        )
    return descripcion


@dataclass
class Incidencia:
    titulo: str
    descripcion: str
    prioridad: Prioridad
    fecha_registro: date
    creador_id: int
    estado: Estado = Estado.PENDIENTE
    responsable_id: int | None = None
    fecha_resolucion: date | None = None
    id: int | None = None
    cambios: list[Cambio] = field(default_factory=list, repr=False)

    @classmethod
    def crear(cls, titulo, descripcion, prioridad, fecha_registro: date, creador_id: int):
        incidencia = cls(
            titulo=_validar_titulo(titulo),
            descripcion=_validar_descripcion(descripcion),
            prioridad=Prioridad.desde(prioridad),
            fecha_registro=fecha_registro,
            creador_id=creador_id,
        )
        incidencia._anotar("creacion", None, incidencia.titulo)
        return incidencia

    # --- operaciones -----------------------------------------------------
    def editar(self, titulo=None, descripcion=None, prioridad=None) -> None:
        self._exigir_abierta()
        # Se valida todo antes de tocar el objeto: o cambia completo o no cambia.
        nuevos = {}
        if titulo is not None:
            nuevos["titulo"] = _validar_titulo(titulo)
        if descripcion is not None:
            nuevos["descripcion"] = _validar_descripcion(descripcion)
        if prioridad is not None:
            nuevos["prioridad"] = Prioridad.desde(prioridad)
        for campo, valor in nuevos.items():
            self._fijar(campo, valor)

    def asignar(self, responsable_id: int | None) -> None:
        self._exigir_abierta()
        self._fijar("responsable_id", responsable_id)

    def cambiar_estado(self, nuevo, hoy: date, fecha_resolucion: date | None = None) -> None:
        self._exigir_abierta()
        nuevo = Estado.desde(nuevo)
        if nuevo not in TRANSICIONES[self.estado]:
            raise TransicionInvalida(f"No se puede pasar de {self.estado} a {nuevo}.")
        if nuevo == Estado.RESUELTA:
            fecha = fecha_resolucion or hoy
            if fecha < self.fecha_registro:
                raise DatoInvalido(
                    "La fecha de resolución no puede ser anterior a la de registro.",
                    "fecha_resolucion_invalida",
                )
            if fecha > hoy:
                raise DatoInvalido(
                    "La fecha de resolución no puede ser futura.", "fecha_resolucion_invalida"
                )
            self._fijar("fecha_resolucion", fecha)
        elif nuevo != Estado.CERRADA:
            self._fijar("fecha_resolucion", None)
        self._fijar("estado", nuevo)

    def reabrir(self) -> None:
        if self.estado != Estado.CERRADA:
            raise TransicionInvalida("Solo se puede reabrir una incidencia cerrada.")
        self._fijar("fecha_resolucion", None)
        self._fijar("estado", Estado.EN_PROCESO)

    def extraer_cambios(self) -> list[Cambio]:
        """Entrega los cambios pendientes de guardar y vacía la lista."""
        pendientes, self.cambios = self.cambios, []
        return pendientes

    # --- apoyo -----------------------------------------------------------
    @property
    def esta_cerrada(self) -> bool:
        return self.estado == Estado.CERRADA

    def _exigir_abierta(self) -> None:
        if self.esta_cerrada:
            raise IncidenciaCerrada("La incidencia está cerrada. Reábrala para modificarla.")

    def _fijar(self, campo: str, valor) -> None:
        anterior = getattr(self, campo)
        if anterior != valor:
            setattr(self, campo, valor)
            self._anotar(campo, anterior, valor)

    def _anotar(self, campo, anterior, nuevo) -> None:
        def texto(v):
            return None if v is None else str(v)

        self.cambios.append(Cambio(campo, texto(anterior), texto(nuevo)))

    def a_dict(self) -> dict:
        return {
            "id": self.id,
            "titulo": self.titulo,
            "descripcion": self.descripcion,
            "prioridad": self.prioridad.value,
            "estado": self.estado.value,
            "fecha_registro": self.fecha_registro.isoformat(),
            "fecha_resolucion": self.fecha_resolucion.isoformat()
            if self.fecha_resolucion
            else None,
            "creador_id": self.creador_id,
            "responsable_id": self.responsable_id,
        }
