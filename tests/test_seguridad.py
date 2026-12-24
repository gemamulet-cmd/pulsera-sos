import io
import json
import os
import sys
import threading
import time
import unittest
from email.message import Message
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from werkzeug.serving import make_server

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "backend"), str(RAIZ / "simulador")]

import database
import cola
import pulsera
from app import app
from security import configurar_seguridad
from seguridad_helpers import configurar, cliente_autenticado, DEVICE, TOKEN, PASSWORD


class TestSeguridad(unittest.TestCase):
    def setUp(self):
        configurar(self, app)
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        for modulo, archivo in ((database, "backend.db"), (cola, "cola.db")):
            parche = patch.object(modulo, "DB_PATH", Path(temporal.name) / archivo)
            parche.start()
            self.addCleanup(parche.stop)
        database.crear_tabla()
        database.crear_tabla_contactos()
        cola.crear_cola()
        self.anonimo = app.test_client()
        self.headers = {"X-Device-ID": DEVICE, "Authorization": "Bearer " + TOKEN}
        self.datos = {"dispositivo": DEVICE, "evento_id": "sec-01",
                      "fecha_evento": "2026-12-20T10:00:00Z",
                      "ubicacion": {"latitud": -31.54, "longitud": -68.53, "precision_m": 15}}

    def test_matriz_anonimos_y_endpoints_publicos(self):
        for ruta in ("/", "/panel", "/contactos"):
            with self.subTest(ruta=ruta):
                respuesta = self.anonimo.get(ruta)
                self.assertEqual(respuesta.status_code, 302)
                self.assertEqual(respuesta.location, "/login")
        for metodo, ruta in (("GET", "/api/alertas"), ("POST", "/api/alertas"),
                             ("GET", "/api/contactos?dispositivo=" + DEVICE),
                             ("POST", "/api/contactos"), ("PATCH", "/api/alertas/1/atender"),
                             ("PATCH", "/api/alertas/1/estado"), ("POST", "/api/logout")):
            with self.subTest(metodo=metodo, ruta=ruta):
                self.assertEqual(self.anonimo.open(ruta, method=metodo).status_code, 401)
        for ruta in ("/login", "/api/salud", "/api/sesion", "/static/login.js"):
            with self.anonimo.get(ruta) as respuesta:
                self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(database.listar_alertas(), [])

    def test_segundo_dispositivo_independiente_y_cuenta_sin_contacto(self):
        segundo = {"X-Device-ID": "otra-pulsera",
                   "Authorization": "Bearer token-ficticio-otra-pulsera-solo-pruebas"}
        respuesta = self.anonimo.post("/api/alertas", headers=segundo,
                                      json={**self.datos, "dispositivo": "otra-pulsera"})
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(self.anonimo.post("/api/alertas", headers=segundo,
                                          json=self.datos).status_code, 403)
        usuarios = json.loads(os.environ["SOS_USERS_JSON"])
        usuarios["familia"]["dispositivos"][DEVICE] = None
        with patch.dict(os.environ, {"SOS_USERS_JSON": json.dumps(usuarios)}):
            configurar_seguridad(app)
        cliente = cliente_autenticado(app)
        contacto = cliente.post("/api/contactos", json={"dispositivo": DEVICE, "nombre": "Ficticio",
                                 "telefono": "+5491112345678"}).get_json()
        alerta = cliente.post("/api/alertas", json=self.datos).get_json()
        self.assertEqual(cliente.patch(f"/api/alertas/{alerta['id']}/atender",
                                      json={"contacto_id": contacto["id"]}).status_code, 403)

    def test_login_incorrecto_generico_y_limite_intentos(self):
        csrf = self.anonimo.get("/api/sesion").get_json()["csrf"]
        errores = []
        for usuario in ("familia", "inexistente", "familia", "inexistente", "familia"):
            respuesta = self.anonimo.post("/api/login", json={"usuario": usuario, "password": "mal"},
                                         headers={"X-CSRF-Token": csrf})
            self.assertEqual(respuesta.status_code, 401)
            errores.append(respuesta.get_json())
        self.assertTrue(all(e == errores[0] for e in errores))
        self.assertEqual(self.anonimo.post("/api/login", json={"usuario": "familia", "password": PASSWORD},
                                          headers={"X-CSRF-Token": csrf}).status_code, 429)
        self.assertEqual(self.anonimo.get("/api/alertas").status_code, 401)

    def test_csrf_login_rotacion_y_cierre_revoca_cookie_copiada(self):
        csrf = self.anonimo.get("/api/sesion").get_json()["csrf"]
        cookie_previa = self.anonimo.get_cookie("abrazo_sesion")
        for token in (None, "incorrecto", "ñ"):
            headers = {} if token is None else {"X-CSRF-Token": token}
            self.assertEqual(self.anonimo.post("/api/login", json={"usuario": "familia", "password": PASSWORD},
                                              headers=headers).status_code, 403)
        respuesta = self.anonimo.post("/api/login", json={"usuario": "familia", "password": PASSWORD},
                                     headers={"X-CSRF-Token": csrf})
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotEqual(cookie_previa, self.anonimo.get_cookie("abrazo_sesion"))
        self.assertEqual(self.anonimo.post("/api/logout", headers={"X-CSRF-Token": csrf}).status_code, 403)
        nuevo = self.anonimo.get("/api/sesion").get_json()["csrf"]
        copia = app.test_client()
        cookie = self.anonimo.get_cookie("abrazo_sesion")
        assert cookie is not None
        copia.set_cookie("abrazo_sesion", cookie.value)
        self.assertEqual(copia.get("/api/alertas").status_code, 200)
        self.assertEqual(self.anonimo.post("/api/logout", headers={"X-CSRF-Token": nuevo}).status_code, 200)
        self.assertIsNone(self.anonimo.get_cookie("abrazo_sesion"))
        self.assertEqual(copia.get("/api/alertas").status_code, 401)
        self.assertEqual(copia.post("/api/alertas", json=self.datos,
                                   headers={"X-CSRF-Token": nuevo}).status_code, 401)

    def test_expiracion_absoluta_no_se_extiende_con_actividad(self):
        cliente = cliente_autenticado(app)
        ahora = time.time()
        with patch("security.time.time", return_value=ahora + 1700):
            self.assertEqual(cliente.get("/api/alertas").status_code, 200)
        with patch("security.time.time", return_value=ahora + 1801):
            self.assertEqual(cliente.get("/api/alertas").status_code, 401)
            self.assertEqual(cliente.post("/api/alertas", json=self.datos).status_code, 401)
        self.assertEqual(database.listar_alertas(), [])

    def test_csrf_en_todas_las_mutaciones_y_origen(self):
        cliente = cliente_autenticado(app)
        token = cliente.environ_base.pop("HTTP_X_CSRF_TOKEN")
        for ruta, metodo in (("/api/alertas", "POST"), ("/api/contactos", "POST"),
                             ("/api/alertas/1/atender", "PATCH"),
                             ("/api/alertas/1/estado", "PATCH"), ("/api/logout", "POST")):
            for headers in ({}, {"X-CSRF-Token": "incorrecto"},
                            {"X-CSRF-Token": token, "Origin": "https://ajeno.invalid"},
                            {"X-CSRF-Token": token, "Sec-Fetch-Site": "cross-site"}):
                with self.subTest(ruta=ruta, headers=headers):
                    self.assertEqual(cliente.open(ruta, method=metodo, json=self.datos,
                                                  headers=headers).status_code, 403)
        ajeno = app.test_client().get("/api/sesion").get_json()["csrf"]
        self.assertEqual(cliente.post("/api/alertas", json=self.datos,
                                      headers={"X-CSRF-Token": ajeno}).status_code, 403)
        self.assertEqual(database.listar_alertas(), [])
        self.assertEqual(cliente.post("/api/alertas", json=self.datos,
                                      headers={"X-CSRF-Token": token}).status_code, 201)

    def test_aislamiento_entre_familias_y_suplantacion_contacto(self):
        familia = cliente_autenticado(app)
        otra = cliente_autenticado(app, "otra")
        contacto = familia.post("/api/contactos", json={"dispositivo": DEVICE,
                                 "nombre": "Familia ficticia", "telefono": "+5491112345678"})
        self.assertEqual(contacto.status_code, 201)
        contacto_id = contacto.get_json()["id"]
        alerta = familia.post("/api/alertas", json=self.datos).get_json()
        otra_alerta = otra.post("/api/alertas", json={**self.datos, "dispositivo": "otra-pulsera"}).get_json()
        self.assertEqual([a["id"] for a in familia.get("/api/alertas").get_json()], [alerta["id"]])
        self.assertEqual([a["id"] for a in otra.get("/api/alertas").get_json()], [otra_alerta["id"]])
        self.assertEqual(otra.get("/api/contactos?dispositivo=" + DEVICE).status_code, 403)
        self.assertEqual(otra.post("/api/contactos", json={"dispositivo": DEVICE,
                                   "nombre": "Ajeno", "telefono": "+5491112345679"}).status_code, 403)
        self.assertEqual(otra.post("/api/alertas", json=self.datos).status_code, 403)
        for ruta in ("/", "/panel", "/contactos"):
            self.assertEqual(otra.get(ruta + "?dispositivo=" + DEVICE).status_code, 403)
        for accion in ("atender", "estado"):
            ruta = f"/api/alertas/{alerta['id']}/{accion}"
            datos = {"contacto_id": contacto_id, "estado": "resuelta"}
            self.assertEqual(otra.patch(ruta, json=datos).status_code, 404)
            self.assertEqual(familia.patch(ruta, json={**datos, "contacto_id": contacto_id + 1}).status_code, 403)
        registrada = database.obtener_alerta(alerta["id"])
        assert registrada is not None
        self.assertEqual(registrada["estado"], "registrada")
        self.assertEqual(familia.patch(f"/api/alertas/{alerta['id']}/atender",
                                      json={"contacto_id": contacto_id}).status_code, 200)
        self.assertEqual(familia.patch(f"/api/alertas/{alerta['id']}/estado",
                                      json={"contacto_id": contacto_id, "estado": "resuelta"}).status_code, 200)

    def test_dispositivo_credenciales_incorrectas_y_suplantacion(self):
        for headers in ({"X-Device-ID": DEVICE}, {"Authorization": "Bearer " + TOKEN},
                        {**self.headers, "Authorization": "Bearer incorrecto"},
                        {**self.headers, "X-Device-ID": "otra-pulsera"},
                        {**self.headers, "X-Device-ID": "inexistente"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.anonimo.post("/api/alertas", json=self.datos,
                                                  headers=headers).status_code, 401)
        self.assertEqual(self.anonimo.post("/api/alertas", json={**self.datos, "dispositivo": "otra-pulsera"},
                                          headers=self.headers).status_code, 403)
        # No se permite usar una sesión válida como fallback de una cabecera inválida.
        cliente = cliente_autenticado(app)
        self.assertEqual(cliente.post("/api/alertas", json=self.datos,
                                      headers={"Authorization": "Bearer mal"}).status_code, 401)
        self.assertEqual(database.listar_alertas(), [])

    def test_dispositivo_no_lee_familia_ni_administra_y_reintento_no_filtra_seguimiento(self):
        for metodo, ruta in (("GET", "/api/alertas"), ("GET", "/api/contactos?dispositivo=" + DEVICE),
                             ("POST", "/api/contactos"), ("PATCH", "/api/alertas/1/atender"),
                             ("PATCH", "/api/alertas/1/estado"), ("GET", "/panel"),
                             ("GET", "/contactos"), ("GET", "/"), ("GET", "/api/sesion"),
                             ("POST", "/api/login"), ("POST", "/api/logout")):
            with self.subTest(metodo=metodo, ruta=ruta):
                self.assertEqual(self.anonimo.open(ruta, method=metodo, json={},
                                                  headers=self.headers).status_code, 403)
        primera = self.anonimo.post("/api/alertas", json=self.datos, headers=self.headers)
        self.assertEqual(primera.status_code, 201)
        contacto_id = database.registrar_contacto(DEVICE, "Nombre privado", "+5491112345678")
        database.tomar_alerta(primera.get_json()["id"], contacto_id, "2026-12-24T12:00:00Z")
        original = database.listar_alertas()[0]
        repetida = self.anonimo.post("/api/alertas", json={**self.datos, "fecha_evento": "2030-01-01T00:00:00Z"},
                                     headers=self.headers)
        self.assertEqual(repetida.status_code, 200)
        self.assertEqual(repetida.get_json(), {**primera.get_json(), "repetida": True})
        self.assertEqual(database.listar_alertas(), [original])
        self.assertNotIn("responsable_nombre", repetida.get_json())
        self.assertNotIn("estado", repetida.get_json())
        self.assertEqual(repetida.get_json()["fecha_evento"], "2026-12-20T10:00:00+00:00")
        self.assertEqual(repetida.get_json()["latitud"], -31.54)

    def test_credenciales_solo_en_encabezados(self):
        respuesta = self.anonimo.post("/api/alertas?token=" + TOKEN, json={**self.datos, "token": TOKEN})
        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(database.listar_alertas(), [])

    def test_configuracion_invalida_falla_cerrada(self):
        with patch.dict(os.environ):
            os.environ.pop("SOS_SECRET_KEY")
            configurar_seguridad(app)
            self.assertEqual(self.anonimo.get("/api/sesion").status_code, 503)
        for variable, valor in (("SOS_SECRET_KEY", "corto"), ("SOS_USERS_JSON", "{}"),
                                ("SOS_DEVICES_JSON", "{}"), ("SOS_USERS_JSON", "no-json"),
                                ("SOS_ENV", "typo"), ("SOS_SESSION_SECONDS", "0"),
                                ("SOS_DEVICES_JSON", json.dumps({DEVICE: TOKEN}))):
            with self.subTest(variable=variable), patch.dict(os.environ, {variable: valor}):
                configurar_seguridad(app)
                self.assertFalse(app.config["SECURITY_READY"])
                self.assertEqual(self.anonimo.get("/panel").status_code, 503)
                self.assertEqual(self.anonimo.post("/api/alertas", json=self.datos, headers=self.headers).status_code, 503)
        self.assertEqual(database.listar_alertas(), [])

    def test_cookies_entornos_cabeceras_y_https(self):
        respuesta = self.anonimo.get("/api/sesion")
        cookie = respuesta.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.assertNotIn("Secure;", cookie)
        self.assertEqual(respuesta.headers["Cache-Control"], "no-store")
        self.assertEqual(respuesta.headers["X-Content-Type-Options"], "nosniff")
        with patch.dict(os.environ, {"SOS_ENV": "production"}):
            configurar_seguridad(app)
        self.assertEqual(self.anonimo.get("/api/sesion").status_code, 400)
        respuesta = self.anonimo.get("/api/sesion", base_url="https://localhost")
        self.assertIn("Secure;", respuesta.headers["Set-Cookie"])
        self.assertIn("max-age", respuesta.headers["Strict-Transport-Security"])
        # No confiar en cabeceras de proxy enviadas por cualquier cliente.
        self.assertEqual(self.anonimo.get("/api/sesion", headers={"X-Forwarded-Proto": "https"}).status_code, 400)

    def test_cookie_alterada_no_autentica_y_limite_body(self):
        cliente = cliente_autenticado(app)
        cookie = cliente.get_cookie("abrazo_sesion")
        assert cookie is not None
        cliente.set_cookie("abrazo_sesion", cookie.value + "alterada")
        self.assertEqual(cliente.get("/api/alertas").status_code, 401)
        self.assertEqual(self.anonimo.post("/api/alertas", json={**self.datos, "extra": "x" * 17000},
                                          headers=self.headers).status_code, 413)

    def test_simulador_autenticacion_detiene_y_recupera_sin_duplicados(self):
        cola.guardar_pendiente(self.datos)
        servidor = make_server("127.0.0.1", 0, app)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        try:
            with patch.object(pulsera, "API_URL", f"http://127.0.0.1:{servidor.server_port}/api/alertas"), \
                 patch.object(pulsera.time, "sleep", side_effect=AssertionError("No reintentar autenticación")):
                # Confirmación perdida y luego credencial revocada/incorrecta.
                self.assertEqual(pulsera.enviar_alerta(self.datos), "confirmada")
                original = database.listar_alertas()
                salida = io.StringIO()
                with patch.dict(os.environ, {"SOS_DEVICE_TOKEN": "incorrecto"}), redirect_stdout(salida):
                    pulsera.procesar_cola()
                self.assertNotIn("incorrecto", salida.getvalue())
                self.assertEqual(cola.listar_pendientes(), [self.datos])
                self.assertEqual(cola.listar_rechazadas(), [])
                pulsera.procesar_cola()
                self.assertEqual(cola.listar_pendientes(), [])
                self.assertEqual(database.listar_alertas(), original)
        finally:
            servidor.shutdown()
            hilo.join(timeout=5)
            servidor.server_close()

    def test_simulador_403_sin_credencial_transporte_y_reintentos_acotados(self):
        cola.guardar_pendiente(self.datos)
        with patch.object(pulsera, "urlopen") as enviar:
            with patch.dict(os.environ, {"SOS_DEVICE_TOKEN": ""}):
                self.assertEqual(pulsera.enviar_alerta(self.datos), "autenticacion")
            with patch.object(pulsera, "API_URL", "http://ajeno.invalid/api/alertas"):
                self.assertEqual(pulsera.enviar_alerta(self.datos), "autenticacion")
            enviar.assert_not_called()
        with patch.object(pulsera, "urlopen", side_effect=HTTPError(pulsera.API_URL, 403, "Forbidden", Message(), None)) as enviar, \
             patch.object(pulsera.time, "sleep") as pausa:
            pulsera.procesar_cola()
            self.assertEqual(enviar.call_count, 1)
            pausa.assert_not_called()
        with patch.object(pulsera, "urlopen", side_effect=URLError("offline")) as enviar, \
             patch.object(pulsera.time, "sleep") as pausa:
            pulsera.procesar_cola()
            self.assertEqual(enviar.call_count, 3)
            self.assertEqual(pausa.call_count, 2)
        self.assertEqual(cola.listar_pendientes(), [self.datos])
        self.assertEqual(cola.listar_rechazadas(), [])

    def test_simulador_no_reenvia_credencial_en_redireccion(self):
        destinos = []

        def redireccion(environ, start_response):
            destinos.append(environ["PATH_INFO"])
            start_response("302 Found", [("Location", "/destino-no-autorizado")])
            return [b""]

        servidor = make_server("127.0.0.1", 0, redireccion)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        try:
            with patch.object(pulsera, "API_URL", f"http://127.0.0.1:{servidor.server_port}/api/alertas"):
                self.assertEqual(pulsera.enviar_alerta(self.datos), "pendiente")
            self.assertEqual(destinos, ["/api/alertas"])
        finally:
            servidor.shutdown()
            hilo.join(timeout=5)
            servidor.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
