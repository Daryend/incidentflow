from flask import jsonify

from . import rutas
from .apoyo import con_sesion, cuerpo_json, servicios, token_de_cabecera


@rutas.post("/api/usuarios")
def registrar_usuario():
    # El rol no se acepta desde fuera: nadie puede registrarse como administrador.
    datos = cuerpo_json()
    with servicios() as s:
        usuario = s.usuarios.registrar(datos.get("nombre"), datos.get("correo"), datos.get("clave"))
    return jsonify(usuario.a_dict()), 201


@rutas.get("/api/usuarios")
@con_sesion
def listar_usuarios(s, usuario):
    return jsonify([{"id": u.id, "nombre": u.nombre} for u in s.usuarios.listar()])


@rutas.post("/api/sesion")
def iniciar_sesion():
    datos = cuerpo_json()
    with servicios() as s:
        usuario, token = s.usuarios.iniciar_sesion(datos.get("correo"), datos.get("clave"))
    return jsonify({"token": token, "usuario": usuario.a_dict()}), 201


@rutas.get("/api/sesion")
@con_sesion
def ver_sesion(s, usuario):
    return jsonify(usuario.a_dict())


@rutas.delete("/api/sesion")
@con_sesion
def cerrar_sesion(s, usuario):
    s.usuarios.cerrar_sesion(token_de_cabecera())
    return "", 204
