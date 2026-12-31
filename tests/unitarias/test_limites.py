"""Pruebas negativas y de valores límite de las reglas de negocio."""

from datetime import timedelta
from unittest.mock import Mock

import pytest
from app.dominio.enums import Estado
from app.dominio.errores import DatoInvalido, IncidenciaCerrada, TransicionInvalida
from app.dominio.incidencia import Incidencia
from app.dominio.usuario import Usuario
from app.servicios.gestor_incidencias import GestorIncidencias, leer_fecha


def nueva(hoy, titulo="Título", prioridad="media"):
    return Incidencia.crear(titulo, "", prioridad, hoy, 1)


@pytest.mark.caso("CP-N01")
def test_rechaza_titulo_vacio(hoy, registrar):
    for titulo in ("", "   ", None, 123):
        with pytest.raises(DatoInvalido) as error:
            nueva(hoy, titulo=titulo)
        assert error.value.codigo == "titulo_requerido"
    registrar("'', espacios, nulo y número rechazados con titulo_requerido")


@pytest.mark.caso("CP-N02")
def test_limite_del_titulo(hoy, registrar):
    assert len(nueva(hoy, titulo="x" * 1).titulo) == 1
    assert len(nueva(hoy, titulo="x" * 120).titulo) == 120
    with pytest.raises(DatoInvalido) as error:
        nueva(hoy, titulo="x" * 121)
    registrar(f"1 y 120 aceptados; 121 rechazado con {error.value.codigo}")
    assert error.value.codigo == "titulo_muy_largo"


@pytest.mark.caso("CP-N03")
def test_rechaza_prioridad_desconocida(hoy, registrar):
    for prioridad in ("urgente", "", None):
        with pytest.raises(DatoInvalido) as error:
            nueva(hoy, prioridad=prioridad)
        assert error.value.codigo == "prioridad_invalido"
    registrar("'urgente', vacío y nulo rechazados")


@pytest.mark.caso("CP-N04")
def test_limite_fecha_de_resolucion(hoy, registrar):
    def resolver(fecha):
        i = nueva(hoy - timedelta(days=2))
        i.cambiar_estado("en_proceso", hoy)
        i.cambiar_estado("resuelta", hoy, fecha)
        return i.fecha_resolucion

    registro = hoy - timedelta(days=2)
    assert resolver(registro) == registro
    assert resolver(hoy) == hoy
    for fuera in (registro - timedelta(days=1), hoy + timedelta(days=1)):
        with pytest.raises(DatoInvalido):
            resolver(fuera)
    registrar("mismo día y hoy aceptados; un día antes del registro y mañana rechazados")


@pytest.mark.caso("CP-N05")
def test_cerrada_no_se_modifica(hoy, registrar):
    i = nueva(hoy)
    for estado in ("en_proceso", "resuelta", "cerrada"):
        i.cambiar_estado(estado, hoy)
    for operacion in (
        lambda: i.editar(titulo="Otro"),
        lambda: i.asignar(2),
        lambda: i.cambiar_estado("en_proceso", hoy),
    ):
        with pytest.raises(IncidenciaCerrada):
            operacion()
    registrar(f"editar, asignar y cambiar estado rechazados; título sigue '{i.titulo}'")
    assert i.titulo == "Título" and i.estado == Estado.CERRADA


@pytest.mark.caso("CP-N06")
def test_transiciones_no_permitidas(hoy, registrar):
    for destino in ("resuelta", "cerrada", "pendiente"):
        with pytest.raises(TransicionInvalida):
            nueva(hoy).cambiar_estado(destino, hoy)
    with pytest.raises(TransicionInvalida):
        nueva(hoy).reabrir()
    registrar("saltos desde pendiente y reapertura de una abierta rechazados")


@pytest.mark.caso("CP-N07")
def test_limite_de_la_clave_y_correo(registrar):
    assert Usuario.registrar("Ana", "a@x.ec", "12345678")
    casos = [
        ("Ana", "a@x.ec", "1234567"),
        ("Ana", "sin-arroba", "12345678"),
        (" ", "a@x.ec", "12345678"),
    ]
    codigos = []
    for datos in casos:
        with pytest.raises(DatoInvalido) as error:
            Usuario.registrar(*datos)
        codigos.append(error.value.codigo)
    registrar("8 caracteres aceptados; rechazos: " + ", ".join(codigos))
    assert codigos == ["clave_invalida", "correo_invalido", "nombre_invalido"]


@pytest.mark.caso("CP-N08")
def test_formato_y_limite_de_fecha_de_registro(hoy, registrar):
    for texto in ("30/12/2026", "2026-02-30", "20261230", 20261230):
        with pytest.raises(DatoInvalido):
            leer_fecha(texto, "fecha_registro")
    repo = Mock(similares_abiertas=Mock(return_value=[]))
    gestor = GestorIncidencias(repo, Mock(), lambda: hoy)
    actor = Usuario("A", "a@x.ec", "", id=1)
    datos = {"titulo": "T", "prioridad": "baja"}
    gestor.crear(actor, {**datos, "fecha_registro": hoy.isoformat()})
    with pytest.raises(DatoInvalido):
        gestor.crear(actor, {**datos, "fecha_registro": (hoy + timedelta(days=1)).isoformat()})
    registrar("hoy aceptado; mañana, 30 de febrero y formatos distintos de AAAA-MM-DD rechazados")
