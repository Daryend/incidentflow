from flask import jsonify, request

from . import rutas
from .apoyo import con_sesion, cuerpo_json


@rutas.get("/api/incidencias")
@con_sesion
def listar(s, usuario):
    filtros = {k: request.args.get(k) for k in ("estado", "prioridad", "responsable", "texto")}
    pagina = request.args.get("pagina", 1, type=int)
    tamano = request.args.get("tamano", 20, type=int)
    items, total = s.incidencias.buscar(filtros, pagina, tamano)
    return jsonify({"total": total, "pagina": pagina, "items": [i.a_dict() for i in items]})


@rutas.post("/api/incidencias")
@con_sesion
def crear(s, usuario):
    incidencia, similares = s.incidencias.crear(usuario, cuerpo_json())
    return jsonify({**incidencia.a_dict(), "posibles_duplicadas": similares}), 201


@rutas.get("/api/incidencias/<int:incidencia_id>")
@con_sesion
def ver(s, usuario, incidencia_id):
    return jsonify(s.incidencias.obtener(incidencia_id).a_dict())


@rutas.patch("/api/incidencias/<int:incidencia_id>")
@con_sesion
def editar(s, usuario, incidencia_id):
    return jsonify(s.incidencias.editar(usuario, incidencia_id, cuerpo_json()).a_dict())


@rutas.delete("/api/incidencias/<int:incidencia_id>")
@con_sesion
def eliminar(s, usuario, incidencia_id):
    s.incidencias.eliminar(usuario, incidencia_id)
    return "", 204


@rutas.put("/api/incidencias/<int:incidencia_id>/responsable")
@con_sesion
def asignar(s, usuario, incidencia_id):
    responsable = cuerpo_json().get("responsable_id")
    return jsonify(s.incidencias.asignar(usuario, incidencia_id, responsable).a_dict())


@rutas.put("/api/incidencias/<int:incidencia_id>/estado")
@con_sesion
def cambiar_estado(s, usuario, incidencia_id):
    datos = cuerpo_json()
    incidencia = s.incidencias.cambiar_estado(
        usuario, incidencia_id, datos.get("estado"), datos.get("fecha_resolucion")
    )
    return jsonify(incidencia.a_dict())


@rutas.post("/api/incidencias/<int:incidencia_id>/reapertura")
@con_sesion
def reabrir(s, usuario, incidencia_id):
    return jsonify(s.incidencias.reabrir(usuario, incidencia_id).a_dict())


@rutas.get("/api/incidencias/<int:incidencia_id>/historial")
@con_sesion
def historial(s, usuario, incidencia_id):
    return jsonify(s.incidencias.historial(incidencia_id))
