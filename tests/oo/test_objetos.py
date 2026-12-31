"""Pruebas orientadas a objetos: métodos, estados, interacción, excepciones y mocks."""

from datetime import UTC, datetime
from unittest.mock import Mock, call

import pytest
from app.dominio.enums import Estado, Prioridad, Rol
from app.dominio.errores import (
    CredencialesInvalidas,
    DatoInvalido,
    ErrorDominio,
    IncidenciaCerrada,
    NoEncontrado,
    PermisoDenegado,
)
from app.dominio.incidencia import Incidencia
from app.dominio.repositorios import RepositorioIncidencias, RepositorioUsuarios
from app.dominio.usuario import Usuario
from app.servicios.gestor_incidencias import GestorIncidencias
from app.servicios.gestor_usuarios import GestorUsuarios, huella


@pytest.fixture
def incidencia(hoy):
    i = Incidencia.crear("Impresora sin red", "", "media", hoy, creador_id=1)
    i.id = 10
    return i


@pytest.fixture
def piezas(hoy, incidencia):
    incidencia.extraer_cambios()
    repo = Mock(spec=RepositorioIncidencias)
    repo.por_id.return_value = incidencia
    usuarios = Mock(spec=RepositorioUsuarios)
    return GestorIncidencias(repo, usuarios, lambda: hoy), repo, usuarios


@pytest.mark.caso("CP-O01")
def test_estados_del_objeto(incidencia, hoy, registrar):
    recorrido = [incidencia.estado]
    for estado in ("en_proceso", "resuelta", "cerrada"):
        incidencia.cambiar_estado(estado, hoy)
        recorrido.append(incidencia.estado)
    assert incidencia.esta_cerrada and incidencia.fecha_resolucion == hoy
    incidencia.reabrir()
    recorrido.append(incidencia.estado)
    registrar(" > ".join(recorrido) + f"; fecha de resolución {incidencia.fecha_resolucion}")
    assert recorrido[-1] == Estado.EN_PROCESO and incidencia.fecha_resolucion is None


@pytest.mark.caso("CP-O02")
def test_excepcion_no_deja_cambios_parciales(incidencia, registrar):
    incidencia.extraer_cambios()
    with pytest.raises(DatoInvalido):
        incidencia.editar(titulo="Nuevo", prioridad="urgente")
    registrar(f"título '{incidencia.titulo}', cambios anotados {len(incidencia.cambios)}")
    assert incidencia.titulo == "Impresora sin red"
    assert incidencia.prioridad == Prioridad.MEDIA and incidencia.cambios == []


@pytest.mark.caso("CP-O03")
def test_gestor_colabora_con_repositorios(piezas, incidencia, registrar):
    gestor, repo, usuarios = piezas
    gestor.asignar(Usuario("Ana", "a@x.ec", "", id=1), 10, 7)
    usuarios.por_id.assert_called_once_with(7)
    repo.guardar.assert_called_once_with(incidencia)
    (id_, autor, cambios) = repo.anotar_cambios.call_args.args
    registrar(f"llamadas: {[c[0] for c in repo.method_calls]}; cambio {cambios[0]}")
    assert [c[0] for c in repo.method_calls] == ["por_id", "guardar", "anotar_cambios"]
    assert (id_, autor) == (10, 1)
    assert (cambios[0].campo, cambios[0].anterior, cambios[0].nuevo) == (
        "responsable_id",
        None,
        "7",
    )


@pytest.mark.caso("CP-O04")
def test_gestor_no_guarda_si_hay_excepcion(piezas, registrar):
    gestor, repo, _ = piezas
    ajeno = Usuario("Eva", "e@x.ec", "", id=99)
    with pytest.raises(PermisoDenegado):
        gestor.editar(ajeno, 10, {"titulo": "X"})
    with pytest.raises(PermisoDenegado):
        gestor.eliminar(ajeno, 10)
    repo.por_id.return_value = None
    with pytest.raises(NoEncontrado):
        gestor.eliminar(Usuario("Root", "r@x.ec", "", Rol.ADMIN, 1), 404)
    registrar("PermisoDenegado x2 y NoEncontrado; guardar() y eliminar() sin llamadas")
    repo.guardar.assert_not_called()
    repo.eliminar.assert_not_called()


@pytest.mark.caso("CP-O05")
def test_historial_encapsulado(incidencia, registrar):
    incidencia.extraer_cambios()
    incidencia.editar(titulo="Impresora sin red", prioridad="alta")  # el título no cambia
    primero, segundo = incidencia.extraer_cambios(), incidencia.extraer_cambios()
    registrar(f"primera extracción {len(primero)} cambio, segunda {len(segundo)}")
    assert [(c.campo, c.anterior, c.nuevo) for c in primero] == [("prioridad", "media", "alta")]
    assert segundo == []
    with pytest.raises(AttributeError):
        primero[0].nuevo = "baja"


@pytest.mark.caso("CP-O06")
def test_gestor_usuarios_guarda_huella_del_token(registrar):
    ana = Usuario.registrar("Ana", "ana@x.ec", "clave-segura")
    ana.id = 3
    usuarios, sesiones = Mock(spec=RepositorioUsuarios), Mock()
    usuarios.por_correo.side_effect = {"ana@x.ec": ana}.get
    gestor = GestorUsuarios(usuarios, sesiones, lambda: datetime(2026, 12, 30, tzinfo=UTC), 8)
    _, token = gestor.iniciar_sesion(" ANA@x.ec ", "clave-segura")
    esperado = call.abrir(huella(token), 3, datetime(2026, 12, 30, 8, tzinfo=UTC))
    assert sesiones.method_calls == [esperado]
    with pytest.raises(CredencialesInvalidas):
        gestor.iniciar_sesion("ana@x.ec", "incorrecta")
    registrar("se guardó la huella SHA-256 y no el token; clave incorrecta no abre sesión")
    assert sesiones.abrir.call_count == 1


@pytest.mark.caso("CP-O07")
def test_jerarquia_de_excepciones(registrar):
    clases = [DatoInvalido, IncidenciaCerrada, NoEncontrado, PermisoDenegado, CredencialesInvalidas]
    codigos = {c.codigo for c in clases}
    registrar(f"{len(clases)} excepciones derivan de ErrorDominio con códigos distintos")
    assert all(issubclass(c, ErrorDominio) for c in clases) and len(codigos) == len(clases)
