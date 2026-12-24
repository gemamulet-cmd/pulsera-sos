"""SEC-01: configuración cerrada por defecto y sesiones revocables en memoria.

Un proceso por despliegue: reiniciarlo revoca todas las sesiones.
No abre bases de datos ni almacena contraseñas o tokens de dispositivos.
"""
import json
import os
import re
import secrets
import time
from threading import RLock

from flask import g, jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


def configurar_seguridad(app):
    app.config.update(
        SECURITY_READY=False,
        SESSION_COOKIE_NAME="abrazo_sesion",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=True,
        SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=16 * 1024,
    )
    app.extensions["seguridad"] = {
        "sesiones": {}, "intentos": {}, "lock": RLock(),
    }
    try:
        entorno = os.environ.get("SOS_ENV", "production")
        secreto = os.environ["SOS_SECRET_KEY"]
        usuarios = json.loads(os.environ["SOS_USERS_JSON"])
        dispositivos = json.loads(os.environ["SOS_DEVICES_JSON"])
        duracion = int(os.environ.get("SOS_SESSION_SECONDS", "1800"))
        if entorno not in ("development", "production") or len(secreto) < 32:
            raise ValueError()
        if not 60 <= duracion <= 86400:
            raise ValueError()
        if not isinstance(usuarios, dict) or not usuarios:
            raise ValueError()
        if not isinstance(dispositivos, dict) or not dispositivos:
            raise ValueError()
        for dispositivo, credencial in dispositivos.items():
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", dispositivo):
                raise ValueError()
            validar_hash(credencial)
        for usuario, cuenta in usuarios.items():
            if (not isinstance(usuario, str) or not 1 <= len(usuario) <= 100
                    or not isinstance(cuenta, dict)):
                raise ValueError()
            validar_hash(cuenta.get("password_hash"))
            permisos = cuenta.get("dispositivos")
            if not isinstance(permisos, dict) or not permisos:
                raise ValueError()
            for dispositivo, contacto in permisos.items():
                if dispositivo not in dispositivos:
                    raise ValueError()
                if contacto is not None and (type(contacto) is not int or contacto <= 0):
                    raise ValueError()
        app.config.update(
            SECRET_KEY=secreto, SOS_USERS=usuarios, SOS_DEVICES=dispositivos,
            SOS_SESSION_SECONDS=duracion, SESSION_COOKIE_SECURE=entorno != "development",
            SECURITY_READY=True,
            # Mismo coste para un usuario/dispositivo desconocido.
            SOS_DUMMY_HASH=generate_password_hash(secrets.token_urlsafe(32)),
        )
    except (KeyError, TypeError, ValueError):
        # No imprimir la configuración ni sus valores en errores.
        app.config["SECRET_KEY"] = None


def validar_hash(valor):
    if not isinstance(valor, str) or not re.fullmatch(
        r"scrypt:32768:8:1\$[A-Za-z0-9]+\$[a-f0-9]{128}", valor
    ):
        raise ValueError("Se requiere un hash scrypt de Werkzeug")


def instalar_seguridad(app):
    configurar_seguridad(app)

    def nueva_sesion(usuario=None):
        estado = app.extensions["seguridad"]
        with estado["lock"]:
            estado["sesiones"].pop(session.get("sid"), None)
            session.clear()
            sid = secrets.token_urlsafe(32)
            registro = {
                "usuario": usuario, "csrf": secrets.token_urlsafe(32),
                "vence": time.time() + (app.config["SOS_SESSION_SECONDS"] if usuario else 300),
            }
            estado["sesiones"][sid] = registro
            session["sid"] = sid
        return registro

    @app.before_request
    def controlar_acceso():
        if request.endpoint in ("static", "verificar_servidor"):
            return None
        if not app.config["SECURITY_READY"]:
            return jsonify(error="Seguridad sin configurar"), 503
        if app.config["SESSION_COOKIE_SECURE"] and not request.is_secure:
            return jsonify(error="HTTPS obligatorio"), 400

        estado = app.extensions["seguridad"]
        ahora = time.time()
        with estado["lock"]:
            for sid, registro in list(estado["sesiones"].items()):
                if registro["vence"] <= ahora:
                    del estado["sesiones"][sid]
            for clave, intentos in list(estado["intentos"].items()):
                if intentos[0] + 60 <= ahora:
                    del estado["intentos"][clave]
            g.sesion = estado["sesiones"].get(session.get("sid"))

        g.usuario = None
        g.dispositivo = None
        if "Authorization" in request.headers or "X-Device-ID" in request.headers:
            dispositivo = request.headers.get("X-Device-ID", "")
            autorizacion = request.headers.get("Authorization", "")
            credencial = app.config["SOS_DEVICES"].get(dispositivo)
            token = autorizacion.removeprefix("Bearer ")
            if (not autorizacion.startswith("Bearer ") or len(token) > 512
                    or not check_password_hash(credencial or app.config["SOS_DUMMY_HASH"], token)
                    or credencial is None):
                return jsonify(error="Credenciales inválidas"), 401
            if request.endpoint != "crear_alerta" or request.method != "POST":
                return jsonify(error="Operación no autorizada para dispositivos"), 403
            g.dispositivo = dispositivo
            return None

        if g.sesion:
            g.usuario = app.config["SOS_USERS"].get(g.sesion["usuario"])
        if request.endpoint in ("login", "estado_sesion"):
            return None
        if request.endpoint != "iniciar_sesion" and not g.usuario:
            if request.path.startswith("/api/"):
                return jsonify(error="Iniciá sesión nuevamente"), 401
            dispositivo = request.args.get("dispositivo")
            return redirect(url_for("login", dispositivo=dispositivo) if dispositivo else "/login")
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            token = request.headers.get("X-CSRF-Token", "")
            if (not g.sesion or not secrets.compare_digest(token.encode(), g.sesion["csrf"].encode())
                    or request.headers.get("Sec-Fetch-Site") == "cross-site"
                    or (request.headers.get("Origin") is not None
                        and request.headers["Origin"] != request.host_url.rstrip("/"))):
                return jsonify(error="CSRF inválido"), 403
        return None

    @app.after_request
    def cabeceras(respuesta):
        respuesta.headers["Cache-Control"] = "no-store"
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["Referrer-Policy"] = "no-referrer"
        respuesta.headers["X-Frame-Options"] = "DENY"
        respuesta.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        if app.config["SESSION_COOKIE_SECURE"] and request.is_secure:
            respuesta.headers["Strict-Transport-Security"] = "max-age=31536000"
        return respuesta

    @app.get("/api/sesion")
    def estado_sesion():
        estado = app.extensions["seguridad"]
        with estado["lock"]:
            if not g.sesion and len(estado["sesiones"]) >= 10000:
                return jsonify(error="Servicio ocupado. Reintentá más tarde."), 503
            registro = g.sesion or nueva_sesion()
        permisos = g.usuario["dispositivos"] if g.usuario else {}
        return jsonify(autenticada=bool(g.usuario), csrf=registro["csrf"],
                       dispositivos=permisos,
                       vence_en=max(0, registro["vence"] - time.time()))

    @app.post("/api/login")
    def iniciar_sesion():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            return jsonify(error="JSON inválido"), 400
        usuario, password = datos.get("usuario"), datos.get("password")
        if (not isinstance(usuario, str) or not isinstance(password, str)
                or len(usuario) > 100 or len(password) > 512):
            return jsonify(error="Credenciales inválidas"), 401
        estado = app.extensions["seguridad"]
        with estado["lock"]:
            clave = request.remote_addr
            inicio, cantidad = estado["intentos"].get(clave, (time.time(), 0))
            if cantidad >= 5:
                return jsonify(error="Demasiados intentos. Esperá un minuto."), 429
            estado["intentos"][clave] = (inicio, cantidad + 1)
        cuenta = app.config["SOS_USERS"].get(usuario)
        hash_password = cuenta["password_hash"] if cuenta else app.config["SOS_DUMMY_HASH"]
        if not check_password_hash(hash_password, password) or not cuenta:
            return jsonify(error="Credenciales inválidas"), 401
        nueva_sesion(usuario)
        return jsonify(autenticada=True)

    @app.post("/api/logout")
    def cerrar_sesion():
        estado = app.extensions["seguridad"]
        with estado["lock"]:
            estado["sesiones"].pop(session.get("sid"), None)
        session.clear()
        return jsonify(autenticada=False)


def dispositivo_permitido(dispositivo):
    if g.dispositivo:
        return dispositivo == g.dispositivo
    return dispositivo in g.usuario["dispositivos"]
