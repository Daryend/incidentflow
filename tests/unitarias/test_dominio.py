"""Pruebas unitarias: reglas de negocio aisladas, sin base de datos ni red."""

from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from app.config import Config
from app.dominio.enums import Estado, Prioridad, Rol
from app.dominio.errores import DatoInvalido
from app.dominio.incidencia import Incidencia
from app.dominio.usuario import Usuario
from app.infraestructura.metricas import Metricas
from app.servicios.gestor_incidencias import GestorIncidencias
from app.servicios.indicadores import CalculadoraIndicadores


def incidencia(hoy, **cambios):
    datos = {
        "titulo": "Servidor caído",
        "descripcion": "Sin respuesta",
        "prioridad": "alta",
        "fecha_registro": hoy,
        "creador_id": 1,
    }
    return Incidencia.crear(**{**datos, **cambios})


@pytest.mark.caso("CP-U01")
def test_crear_incidencia_valida(hoy, registrar):
    i = incidencia(hoy, titulo="  Servidor caído  ")
    registrar(f"título '{i.titulo}', estado {i.estado}, responsable {i.responsable_id}")
    assert (i.titulo, i.estado, i.prioridad) == (
        "Servidor caído",
        Estado.PENDIENTE,
        Prioridad.ALTA,
    )
    assert i.responsable_id is None and i.fecha_resolucion is None


@pytest.mark.caso("CP-U02")
def test_prioridades_admitidas(hoy, registrar):
    aceptadas = [
        incidencia(hoy, prioridad=p).prioridad.value for p in ("baja", "MEDIA", " alta ", "critica")
    ]
    registrar("aceptadas: " + ", ".join(aceptadas))
    assert aceptadas == ["baja", "media", "alta", "critica"]


@pytest.mark.caso("CP-U03")
def test_actualizar_estado(hoy, registrar):
    i = incidencia(hoy)
    i.cambiar_estado("en_proceso", hoy)
    registrar(f"estado {i.estado}")
    assert i.estado == Estado.EN_PROCESO


@pytest.mark.caso("CP-U04")
def test_permiso_de_edicion(hoy, registrar):
    i = incidencia(hoy, creador_id=1)
    i.asignar(2)
    personas = {
        "creador": Usuario("A", "a@x.ec", "", id=1),
        "responsable": Usuario("B", "b@x.ec", "", id=2),
        "ajeno": Usuario("C", "c@x.ec", "", id=3),
        "admin": Usuario("D", "d@x.ec", "", Rol.ADMIN, 4),
    }
    permisos = {nombre: u.puede_editar(i) for nombre, u in personas.items()}
    registrar(str(permisos))
    assert permisos == {"creador": True, "responsable": True, "ajeno": False, "admin": True}


@pytest.mark.caso("CP-U05")
def test_solo_admin_elimina(registrar):
    usuario, admin = Usuario("A", "a@x.ec", ""), Usuario("B", "b@x.ec", "", Rol.ADMIN)
    registrar(f"usuario {usuario.puede_eliminar()}, admin {admin.puede_eliminar()}")
    assert not usuario.puede_eliminar()
    assert admin.puede_eliminar()


def fila(estado, prioridad, dias, resuelta_en=None, responsable=None, hoy=date(2026, 12, 30)):
    registro = hoy - timedelta(days=dias)
    return {
        "estado": estado,
        "prioridad": prioridad,
        "fecha_registro": registro,
        "fecha_resolucion": None if resuelta_en is None else registro + timedelta(days=resuelta_en),
        "responsable": responsable,
    }


@pytest.mark.caso("CP-U06")
def test_calcular_indicadores(hoy, registrar):
    filas = [
        fila("pendiente", "critica", 9),
        fila("en_proceso", "baja", 2, responsable="Ana"),
        fila("resuelta", "alta", 5, resuelta_en=1),
        fila("cerrada", "critica", 8, resuelta_en=4),
    ]
    d = CalculadoraIndicadores(hoy).calcular(filas)
    registrar(
        f"abiertas {d['abiertas']}, críticas {d['criticas_abiertas']}, "
        f"resueltas {d['porcentaje_resueltas']} %, promedio {d['promedio_dias_resolucion']} días"
    )
    assert (d["total"], d["abiertas"], d["criticas_abiertas"]) == (4, 2, 1)
    assert d["porcentaje_resueltas"] == 50.0
    assert d["promedio_dias_resolucion"] == 2.5
    assert d["dias_mas_antigua_abierta"] == 9
    assert d["abiertas_por_responsable"] == {"Ana": 1, "Sin asignar": 1}


@pytest.mark.caso("CP-U07")
def test_indicadores_sin_datos(hoy, registrar):
    d = CalculadoraIndicadores(hoy).calcular([])
    registrar(f"total {d['total']}, porcentaje {d['porcentaje_resueltas']}, sin división por cero")
    assert d["total"] == 0 and d["porcentaje_resueltas"] == 0.0
    assert d["promedio_dias_resolucion"] is None


@pytest.mark.caso("CP-U08")
def test_resolver_fija_fecha_de_hoy(hoy, registrar):
    i = incidencia(hoy - timedelta(days=3))
    i.cambiar_estado("en_proceso", hoy)
    i.cambiar_estado("resuelta", hoy)
    registrar(f"fecha de resolución {i.fecha_resolucion}")
    assert i.fecha_resolucion == hoy


@pytest.mark.caso("CP-U09")
def test_asignar_exige_usuario_registrado(hoy, registrar):
    i = incidencia(hoy)
    i.id = 5
    repo, usuarios = Mock(), Mock()
    repo.por_id.return_value = i
    usuarios.por_id.side_effect = lambda n: SimpleNamespace(id=2) if n == 2 else None
    gestor = GestorIncidencias(repo, usuarios, lambda: hoy)
    actor = Usuario("A", "a@x.ec", "", id=1)
    gestor.asignar(actor, 5, 2)
    assert i.responsable_id == 2
    with pytest.raises(DatoInvalido) as error:
        gestor.asignar(actor, 5, 99)
    registrar(f"usuario 2 asignado; usuario 99 rechazado con {error.value.codigo}")
    assert error.value.codigo == "responsable_invalido" and i.responsable_id == 2


@pytest.mark.caso("CP-U10")
def test_clave_se_guarda_con_hash(registrar):
    u = Usuario.registrar("Ana", "Ana@X.ec", "secreto-123")
    registrar(f"almacenado con {u.clave_hash.split('$')[0]}, correo {u.correo}")
    assert u.clave_hash.startswith("scrypt:") and "secreto-123" not in u.clave_hash
    assert u.verificar_clave("secreto-123") and not u.verificar_clave("otra-clave")
    assert "clave" not in str(u.a_dict())


@pytest.mark.caso("CP-U11")
@pytest.mark.parametrize("cambio", [{"ADMIN_CLAVE": "corta"}, {"DATABASE_URL": "sqlite:///x.db"}])
def test_produccion_rechaza_configuracion_insegura(cambio, registrar):
    seguro = {
        "APP_AMBIENTE": "produccion",
        "DATABASE_URL": "postgresql+psycopg://u:p@db/x",
        "ADMIN_CLAVE": "x" * 12,
    }
    assert Config.desde_entorno(seguro).ambiente == "produccion"
    with pytest.raises(ValueError) as error:
        Config.desde_entorno({**seguro, **cambio})
    registrar(f"arranque rechazado: {error.value}")


@pytest.mark.caso("CP-U12")
def test_metricas_basicas(registrar):
    m = Metricas()
    for ms in range(1, 101):
        m.registrar("GET /api/incidencias", 500 if ms > 98 else 200, ms)
    r = m.resumen()
    registrar(
        f"{r['solicitudes']} solicitudes, {r['errores_5xx']} errores, "
        f"p95 {r['latencia_ms']['p95']} ms"
    )
    assert (r["solicitudes"], r["errores_5xx"], r["porcentaje_errores"]) == (100, 2, 2.0)
    assert 95 <= r["latencia_ms"]["p95"] <= 96
