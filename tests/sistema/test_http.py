"""Pruebas de sistema por HTTP: funcionalidad, seguridad básica y manejo de errores."""

import uuid

import pytest
import requests


@pytest.mark.caso("CP-S01")
def test_ciclo_completo(ana, luis, registrar):
    ruta = f"/api/incidencias/{ana.crear('Sistema contable no abre', 'alta')}"
    ana.pedir("PUT", ruta + "/responsable", json={"responsable_id": luis.id})
    for estado in ("en_proceso", "resuelta", "cerrada"):
        assert luis.pedir("PUT", ruta + "/estado", json={"estado": estado}).status_code == 200
    bloqueo = ana.pedir("PATCH", ruta, json={"titulo": "Otro"})
    reabierta = ana.pedir("POST", ruta + "/reapertura").json()
    cambios = len(ana.pedir("GET", ruta + "/historial").json())
    registrar(
        f"cerrada: editar da HTTP {bloqueo.status_code}; reabierta en {reabierta['estado']}; "
        f"{cambios} cambios en el historial"
    )
    assert bloqueo.status_code == 409 and reabierta["estado"] == "en_proceso"
    assert cambios == 8


@pytest.mark.caso("CP-S02")
def test_registrar_sin_titulo(ana, registrar):
    r = ana.pedir("POST", "/api/incidencias", json={"titulo": " ", "prioridad": "alta"})
    registrar(f"HTTP {r.status_code}, {r.json()['error']['mensaje']}")
    assert r.status_code == 400 and r.json()["error"]["codigo"] == "titulo_requerido"


@pytest.mark.caso("CP-S03")
def test_consultar_inexistente(ana, registrar):
    codigos = [
        ana.pedir("GET", f"/api/incidencias/{n}").status_code for n in (2147483647, 99999999999999)
    ]
    registrar(f"HTTP {codigos}")
    assert codigos == [404, 404]


@pytest.mark.caso("CP-S04")
def test_modificar_sin_autorizacion(ana, luis, url, registrar):
    id_ = ana.crear("Privada de Ana")
    ruta = f"/api/incidencias/{id_}"
    anonimo = requests.patch(url + ruta, json={"titulo": "X"}, timeout=10).status_code
    falso = requests.patch(
        url + ruta, json={"titulo": "X"}, headers={"Authorization": "Bearer falso"}, timeout=10
    ).status_code
    ajeno = luis.pedir("PATCH", ruta, json={"titulo": "X"}).status_code
    titulo = ana.pedir("GET", ruta).json()["titulo"]
    registrar(f"sin sesión {anonimo}, token falso {falso}, otro usuario {ajeno}; título intacto")
    assert (anonimo, falso, ajeno, titulo) == (401, 401, 403, "Privada de Ana")


@pytest.mark.caso("CP-S05")
def test_servicios_contenerizados_se_comunican(url, registrar):
    web = requests.get(url, timeout=10)
    salud = requests.get(url + "/health", timeout=10)
    registrar(f"frontend {web.status_code}; /health {salud.status_code} {salud.json()}")
    assert "IncidentFlow" in web.text
    assert salud.json()["estado"] == "ok" and salud.json()["base_datos"] == "ok"


@pytest.mark.caso("CP-S06")
def test_cabeceras_de_seguridad(url, registrar):
    presentes = {}
    for ruta in ("/", "/app.js", "/api/incidencias"):
        r = requests.get(url + ruta, timeout=10)
        presentes[ruta] = "Content-Security-Policy" in r.headers
        assert r.headers.get("X-Content-Type-Options", "").startswith("nosniff")
        assert not any(c.isdigit() for c in r.headers.get("Server", ""))
    registrar(f"Content-Security-Policy presente: {presentes}")
    assert all(presentes.values())


@pytest.mark.caso("CP-S07")
def test_entradas_maliciosas_y_extremas(ana, url, registrar):
    ataque = "'; DROP TABLE incidencias; --"
    id_ = ana.crear(ataque)
    assert ana.pedir("GET", f"/api/incidencias/{id_}").json()["titulo"] == ataque
    inyeccion = requests.post(
        url + "/api/sesion", json={"correo": "' OR 1=1 --", "clave": "x"}, timeout=10
    ).status_code
    extremos = {
        "carácter nulo": ana.pedir(
            "POST", "/api/incidencias", json={"titulo": "a\x00b", "prioridad": "baja"}
        ).status_code,
        "responsable gigante": ana.pedir(
            "GET", "/api/incidencias?responsable=99999999999999999999"
        ).status_code,
    }
    registrar(f"SQL guardado como texto; login inyectado {inyeccion}; {extremos}")
    assert inyeccion == 401
    assert all(c in (200, 400) for c in extremos.values())


@pytest.mark.caso("CP-S08")
def test_errores_uniformes(ana, url, registrar):
    casos = {
        "JSON roto": ana.pedir("POST", "/api/incidencias", data="{mal"),
        "lista en vez de objeto": ana.pedir("POST", "/api/incidencias", json=[1]),
        "ruta inexistente": requests.get(url + "/api/nada", timeout=10),
        "método no permitido": requests.put(url + "/api/usuarios", json={}, timeout=10),
        "cuerpo excesivo": ana.pedir("POST", "/api/incidencias", json={"titulo": "x" * 70000}),
    }
    codigos = {k: r.status_code for k, r in casos.items()}
    registrar(str(codigos))
    assert list(codigos.values()) == [400, 400, 404, 405, 413]
    for r in casos.values():
        assert r.json()["error"]["mensaje"], "todo error debe llegar como JSON"


@pytest.mark.caso("CP-S09")
def test_no_se_puede_escalar_privilegios(ana, admin, url, registrar):
    correo = f"{uuid.uuid4().hex[:8]}@sistema.ec"
    datos = {"nombre": "Intruso", "correo": correo, "clave": "clave-larga", "rol": "admin"}
    rol = requests.post(url + "/api/usuarios", json=datos, timeout=10).json()["rol"]
    usuario = ana.pedir("GET", "/api/metricas").status_code
    jefe = admin.pedir("GET", "/api/metricas")
    registrar(f"rol asignado '{rol}'; métricas: usuario {usuario}, admin {jefe.status_code}")
    assert (rol, usuario, jefe.status_code) == ("usuario", 403, 200)
    assert "correo" not in ana.pedir("GET", "/api/usuarios").json()[0]
