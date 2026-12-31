"""Pruebas de integración: API, lógica de negocio, autenticación y base de datos juntas."""

import pytest
from app import crear_app
from app.infraestructura import db
from sqlalchemy import func, select


def filas(app, tabla):
    with app.extensions["motor"].connect() as cx:
        return cx.execute(select(func.count()).select_from(tabla)).scalar()


@pytest.mark.caso("CP-I01")
def test_crear_y_leer_persisten(app, ana, registrar):
    creada = ana.crear("Correo caído", "critica", descripcion="Ñandú: tildes y eñes")
    leida = ana.pedir("GET", f"/api/incidencias/{creada['id']}").json
    with app.extensions["motor"].connect() as cx:
        fila = cx.execute(select(db.incidencias)).one()
    registrar(f"HTTP 201; fila {fila.id} en la base con prioridad {fila.prioridad}")
    assert leida["descripcion"] == fila.descripcion == "Ñandú: tildes y eñes"
    assert fila.creador_id == ana.usuario["id"]


@pytest.mark.caso("CP-I02")
def test_historial_se_guarda(ana, luis, registrar):
    i = ana.crear()
    ruta = f"/api/incidencias/{i['id']}"
    ana.pedir("PATCH", ruta, json={"prioridad": "alta"})
    ana.pedir("PUT", ruta + "/responsable", json={"responsable_id": luis.usuario["id"]})
    luis.pedir("PUT", ruta + "/estado", json={"estado": "en_proceso"})
    h = ana.pedir("GET", ruta + "/historial").json
    registrar("; ".join(f"{c['autor']}: {c['campo']}" for c in h))
    assert [(c["autor"], c["campo"]) for c in h] == [
        ("Ana", "creacion"),
        ("Ana", "prioridad"),
        ("Ana", "responsable_id"),
        ("Luis", "estado"),
    ]
    assert (h[3]["anterior"], h[3]["nuevo"]) == ("pendiente", "en_proceso")


@pytest.mark.caso("CP-I03")
def test_filtros_combinados(ana, luis, registrar):
    id_luis = luis.usuario["id"]
    ana.crear("Red lenta", "alta", responsable_id=id_luis)
    ana.crear("Red caída", "critica", responsable_id=id_luis)
    ana.crear("Monitor roto", "alta")

    def titulos(consulta):
        return {i["titulo"] for i in ana.pedir("GET", "/api/incidencias?" + consulta).json["items"]}

    assert titulos("prioridad=alta") == {"Red lenta", "Monitor roto"}
    assert titulos(f"prioridad=alta&responsable={id_luis}") == {"Red lenta"}
    assert titulos("responsable=sin_asignar") == {"Monitor roto"}
    assert titulos("texto=red") == {"Red lenta", "Red caída"}
    assert titulos("estado=cerrada") == set()
    malo = ana.pedir("GET", "/api/incidencias?estado=archivada")
    otro = ana.pedir("GET", "/api/incidencias?responsable=abc")
    registrar(f"cinco consultas correctas; filtros inválidos HTTP {malo.status_code}")
    assert (malo.status_code, otro.status_code) == (400, 400)


@pytest.mark.caso("CP-I04")
def test_ciclo_de_sesion(app, ana, registrar):
    antes = ana.pedir("GET", "/api/sesion").status_code
    salida = ana.pedir("DELETE", "/api/sesion").status_code
    despues = ana.pedir("GET", "/api/sesion").status_code
    mala = app.test_client().post("/api/sesion", json={"correo": "ana@prueba.ec", "clave": "no"})
    registrar(f"antes {antes}, cierre {salida}, después {despues}, clave mala {mala.status_code}")
    assert (antes, salida, despues, mala.status_code) == (200, 204, 401, 401)
    assert filas(app, db.sesiones) == 0


@pytest.mark.caso("CP-I05")
def test_autorizacion_por_rol(ana, luis, admin, registrar):
    ruta = f"/api/incidencias/{ana.crear()['id']}"
    codigos = {
        "ajeno edita": luis.pedir("PATCH", ruta, json={"titulo": "X"}).status_code,
        "creador elimina": ana.pedir("DELETE", ruta).status_code,
        "admin elimina": admin.pedir("DELETE", ruta).status_code,
        "ya no existe": ana.pedir("GET", ruta).status_code,
    }
    registrar(str(codigos))
    assert list(codigos.values()) == [403, 403, 204, 404]


@pytest.mark.caso("CP-I06")
def test_error_revierte_la_transaccion(app, ana, monkeypatch, registrar):
    from app.infraestructura.repositorios_sql import IncidenciasSQL

    def fallar(*_):
        raise RuntimeError("fallo simulado al escribir el historial")

    monkeypatch.setattr(IncidenciasSQL, "anotar_cambios", fallar)
    r = ana.pedir("POST", "/api/incidencias", json={"titulo": "T", "prioridad": "baja"})
    registrar(f"HTTP {r.status_code}; {filas(app, db.incidencias)} incidencias guardadas")
    assert r.status_code == 500 and filas(app, db.incidencias) == 0
    assert "simulado" not in r.text


@pytest.mark.caso("CP-I07")
def test_indicadores_desde_la_base(ana, registrar):
    ana.crear("Uno", "critica")
    dos = ana.crear("Dos")
    for estado in ("en_proceso", "resuelta"):
        ana.pedir("PUT", f"/api/incidencias/{dos['id']}/estado", json={"estado": estado})
    d = ana.pedir("GET", "/api/indicadores").json
    registrar(
        f"total {d['total']}, abiertas {d['abiertas']}, resueltas {d['porcentaje_resueltas']} %"
    )
    assert (d["total"], d["abiertas"], d["criticas_abiertas"]) == (2, 1, 1)
    assert d["por_estado"]["resuelta"] == 1 and d["promedio_dias_resolucion"] == 0


@pytest.mark.caso("CP-I08")
def test_correo_unico(app, ana, registrar):
    datos = {"nombre": "Otra", "correo": " ANA@prueba.ec ", "clave": "clave-de-prueba"}
    r = app.test_client().post("/api/usuarios", json=datos)
    registrar(f"HTTP {r.status_code}, código {r.json['error']['codigo']}")
    assert r.status_code == 409 and r.json["error"]["codigo"] == "correo_duplicado"


@pytest.mark.caso("CP-I09")
def test_salud_y_api_sin_base(app, ana, registrar):
    bien = app.test_client().get("/health")
    app.extensions["motor"].dispose()
    vivo = app.extensions["motor"]
    app.extensions["motor"] = db.crear_motor("postgresql+psycopg://x:x@127.0.0.1:1/x")
    mal = app.test_client().get("/health")
    lista = ana.pedir("GET", "/api/incidencias")
    app.extensions["motor"] = vivo
    otra = app.test_client().get("/health")
    registrar(
        f"con base {bien.status_code}; sin base /health {mal.status_code}, "
        f"API {lista.status_code}; restaurada {otra.status_code}"
    )
    assert (bien.status_code, mal.status_code, lista.status_code) == (200, 503, 503)
    assert mal.json["base_datos"] == "caida" and otra.status_code == 200


@pytest.mark.caso("CP-I10")
def test_busqueda_trata_comodines_como_texto(ana, registrar):
    ana.crear("Disco al 100% de uso")
    ana.crear("Sin relación")
    n = {
        t: ana.pedir("GET", "/api/incidencias", query_string={"texto": t}).json["total"]
        for t in ("100%", "%", "_")
    }
    registrar(f"coincidencias: {n}")
    assert n == {"100%": 1, "%": 1, "_": 0}


@pytest.mark.caso("CP-I11")
def test_aviso_de_duplicadas(ana, registrar):
    primera = ana.crear("VPN no conecta")
    segunda = ana.crear("vpn NO conecta")
    registrar(f"posibles duplicadas de la segunda: {segunda['posibles_duplicadas']}")
    assert primera["posibles_duplicadas"] == []
    assert segunda["posibles_duplicadas"] == [primera["id"]]


@pytest.mark.caso("CP-I12")
def test_reinicio_conserva_datos(app, ana, registrar):
    ana.crear("Persistente")
    crear_app(app.config["IF"]).extensions["motor"].dispose()
    total = ana.pedir("GET", "/api/incidencias").json["total"]
    registrar(f"tras reiniciar la aplicación hay {total} incidencia")
    assert total == 1


@pytest.mark.caso("CP-I13")
def test_paginacion_en_los_limites(ana, registrar):
    for n in range(3):
        ana.crear(f"T{n}")

    def pagina(q):
        r = ana.pedir("GET", "/api/incidencias?" + q)
        return r.status_code, len(r.json.get("items", []))

    r = {q: pagina(q) for q in ("tamano=2", "tamano=2&pagina=2", "pagina=99", "pagina=0&tamano=0")}
    grande = pagina("pagina=99999999999999999999")
    registrar(f"{r}; página gigante {grande}")
    assert list(r.values()) == [(200, 2), (200, 1), (200, 0), (200, 1)]
    assert grande == (200, 0)
