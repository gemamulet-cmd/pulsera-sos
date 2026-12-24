import sys
import json
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))

import database
from app import app
from seguridad_helpers import configurar, autenticar_navegador, PASSWORD, TOKEN, DEVICE

CLAVE = "sos-pendiente-" + DEVICE


class TestSeguridadWeb(unittest.TestCase):
    def setUp(self):
        configurar(self, app)
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        parche = patch.object(database, "DB_PATH", Path(temporal.name) / "seguridad-web.db")
        parche.start()
        self.addCleanup(parche.stop)
        database.crear_tabla()
        database.crear_tabla_contactos()
        self.servidor = make_server("127.0.0.1", 0, app)
        self.hilo = threading.Thread(target=self.servidor.serve_forever, daemon=True)
        self.hilo.start()
        self.addCleanup(self.cerrar_servidor)
        self.url = f"http://127.0.0.1:{self.servidor.server_port}"
        playwright = sync_playwright().start()
        self.addCleanup(playwright.stop)
        navegador = playwright.chromium.launch(channel="chrome", headless=True)
        self.addCleanup(navegador.close)
        self.contexto = navegador.new_context()
        self.addCleanup(self.contexto.close)
        self.pagina = self.contexto.new_page()
        self.errores = []
        self.pagina.on("pageerror", lambda error: self.errores.append(str(error)))

    def tearDown(self):
        self.assertEqual(self.errores, [])

    def cerrar_servidor(self):
        self.servidor.shutdown()
        self.hilo.join(timeout=5)
        self.servidor.server_close()

    def login(self):
        self.pagina.goto(self.url + "/login")
        self.pagina.locator("#usuario").fill("familia")
        self.pagina.locator("#password").fill(PASSWORD)
        self.pagina.get_by_role("button", name="INICIAR SESIÓN", exact=True).click()
        expect(self.pagina.locator("#boton-sos")).to_be_enabled()

    def test_login_contactos_seguimiento_logout_y_sin_secretos_persistidos(self):
        pagina = self.pagina
        pagina.goto(self.url + "/panel")
        expect(pagina).to_have_url(self.url + "/login")
        pagina.locator("#usuario").fill("familia")
        pagina.locator("#password").fill("incorrecta")
        pagina.get_by_role("button", name="INICIAR SESIÓN", exact=True).click()
        expect(pagina.locator("#mensaje-login")).to_have_text("Credenciales inválidas")
        self.login()
        pagina.goto(self.url + "/contactos")
        nombre = '<img src=x onerror="window.inyeccion=true">'
        pagina.locator("#nombre").fill(nombre)
        pagina.locator("#telefono").fill("+5491112345678")
        pagina.locator("#guardar-contacto").click()
        expect(pagina.locator("#lista-contactos strong")).to_have_text(nombre)
        expect(pagina.locator("#lista-contactos img")).to_have_count(0)
        self.assertIsNone(pagina.evaluate("window.inyeccion"))
        pagina.goto(self.url)
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        pagina.locator("#boton-sos").click()
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        pagina.goto(self.url + "/panel")
        expect(pagina.locator("#historial-alertas article")).to_have_count(1)
        pagina.locator("#familiar").select_option("1")
        pagina.get_by_role("button", name="ME HAGO CARGO").click()
        expect(pagina.locator(".estado-alerta")).to_have_text("Estado: En atención")
        pagina.get_by_role("button", name="ESTOY EN CAMINO").click()
        expect(pagina.locator(".estado-alerta")).to_have_text("Estado: En camino")
        pagina.on("dialog", lambda dialogo: dialogo.accept())
        pagina.get_by_role("button", name="EMERGENCIA RESUELTA").click()
        expect(pagina.locator(".estado-alerta")).to_have_text("Estado: Resuelta")
        almacenado = pagina.evaluate("JSON.stringify({...localStorage})")
        self.assertEqual(almacenado, "{}")
        for secreto in (PASSWORD, TOKEN, app.config["SECRET_KEY"]):
            self.assertNotIn(secreto, pagina.content())
        self.assertNotIn("abrazo_sesion", pagina.evaluate("document.cookie"))
        pagina.locator("#cerrar-sesion").click()
        expect(pagina).to_have_url(self.url + "/login")
        self.assertEqual(self.contexto.request.get(self.url + "/api/alertas").status, 401)
        pagina.goto(self.url + "/panel")
        expect(pagina).to_have_url(self.url + "/login")

    def verificar_recuperacion(self, renovar_en_otra_pestana):
        self.login()
        pagina = self.pagina
        respuestas = []

        def perder_confirmacion(ruta):
            if ruta.request.method != "POST":
                ruta.continue_()
                return
            respuesta = ruta.fetch()
            respuestas.append(respuesta.status)
            ruta.abort()

        pagina.route("**/api/alertas", perder_confirmacion)
        pagina.locator("#boton-sos").click()
        expect(pagina.locator("#estado")).to_have_text("REGISTRO NO CONFIRMADO")
        original = database.listar_alertas()
        guardado = pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE)
        pagina.unroute("**/api/alertas", perder_confirmacion)
        pagina.reload()
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        # Esperar la carga del CSRF de la página antes de invalidarlo.
        pagina.evaluate("sesionActual")
        if renovar_en_otra_pestana:
            autenticar_navegador(self.contexto, self.url)
        else:
            with app.extensions["seguridad"]["lock"]:
                for registro in app.extensions["seguridad"]["sesiones"].values():
                    registro["vence"] = time.time() - 1
        with pagina.expect_response("**/api/alertas") as respuesta:
            pagina.locator("#boton-sos").click()
        self.assertEqual(respuesta.value.status, 403 if renovar_en_otra_pestana else 401)
        expect(pagina.locator("#estado")).to_have_text("SESIÓN REQUERIDA")
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE), guardado)
        self.assertEqual(database.listar_alertas(), original)
        self.login()
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD PENDIENTE")
        with pagina.expect_response("**/api/alertas") as respuesta:
            pagina.locator("#boton-sos").click()
        self.assertEqual(respuesta.value.status, 200)
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        self.assertEqual(database.listar_alertas(), original)
        self.assertIsNone(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE))
        self.assertEqual(respuestas, [201])

    def test_pendiente_se_recupera_tras_expiracion_sin_duplicar(self):
        self.verificar_recuperacion(False)

    def test_pendiente_se_recupera_tras_csrf_obsoleto_sin_duplicar(self):
        self.verificar_recuperacion(True)

    def test_panel_caducado_borra_datos_y_redirige(self):
        self.login()
        database.registrar_alerta(DEVICE, "2026-12-24T12:00:00Z")
        self.pagina.goto(self.url + "/panel")
        expect(self.pagina.locator("#historial-alertas article")).to_have_count(1)
        with app.extensions["seguridad"]["lock"]:
            app.extensions["seguridad"]["sesiones"].clear()
        self.pagina.evaluate("actualizarPanel()")
        expect(self.pagina).to_have_url(self.url + "/login?dispositivo=" + DEVICE)
        expect(self.pagina.locator("#historial-alertas")).to_have_count(0)

    def test_logout_conserva_pendiente_y_reingreso_conserva_dispositivo(self):
        self.login()
        pagina = self.pagina
        pagina.goto(self.url + "/?dispositivo=seguimiento")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        clave = "sos-pendiente-seguimiento"
        pendiente = {"evento_id": "pendiente-logout", "fecha_evento": "2026-12-20T10:00:00Z"}
        pagina.evaluate("([clave, datos]) => localStorage.setItem(clave, JSON.stringify(datos))",
                        [clave, pendiente])
        pagina.locator("#cerrar-sesion").click()
        expect(pagina).to_have_url(self.url + "/login")
        self.assertEqual(pagina.evaluate("clave => JSON.parse(localStorage.getItem(clave))", clave), pendiente)
        pagina.goto(self.url + "/?dispositivo=seguimiento")
        expect(pagina).to_have_url(self.url + "/login?dispositivo=seguimiento")
        pagina.locator("#usuario").fill("familia")
        pagina.locator("#password").fill(PASSWORD)
        pagina.get_by_role("button", name="INICIAR SESIÓN", exact=True).click()
        expect(pagina).to_have_url(self.url + "/?dispositivo=seguimiento")
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD PENDIENTE")
        pagina.locator("#boton-sos").click()
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        registrada = database.listar_alertas()[0]
        self.assertEqual(registrada["dispositivo"], "seguimiento")
        self.assertEqual(registrada["evento_id"], pendiente["evento_id"])
        self.assertEqual(registrada["fecha_evento"], "2026-12-20T10:00:00+00:00")

    def test_logout_tras_reautenticacion_en_otra_pestana(self):
        self.login()
        self.pagina.evaluate("sesionActual")
        autenticar_navegador(self.contexto, self.url)
        self.pagina.locator("#cerrar-sesion").click()
        expect(self.pagina).to_have_url(self.url + "/login")
        self.assertEqual(self.contexto.request.get(self.url + "/api/alertas").status, 401)

    def preparar_reloj_timeout(self):
        autenticar_navegador(self.contexto, self.url)
        inicio = datetime(2026, 12, 24, 12, tzinfo=timezone.utc)
        self.pagina.clock.install(time=inicio)
        self.pagina.clock.pause_at(inicio + timedelta(seconds=1))

    def test_timeout_consulta_sesion_conserva_pendiente(self):
        self.preparar_reloj_timeout()
        pagina = self.pagina
        # La consulta queda abierta; no es un fallo inmediato de conexión.
        pagina.route("**/api/sesion", lambda ruta: None)
        pagina.goto(self.url + "/?dispositivo=seguimiento")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        pagina.locator("#boton-sos").click()
        clave = "sos-pendiente-seguimiento"
        original = pagina.evaluate("clave => localStorage.getItem(clave)", clave)
        self.assertTrue(original)
        pagina.clock.fast_forward(9999)
        expect(pagina.locator("#estado")).to_have_text("REGISTRANDO SOLICITUD")
        pagina.clock.fast_forward(1)
        expect(pagina.locator("#estado")).to_have_text("REGISTRO NO CONFIRMADO")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        expect(pagina.locator("#volver")).to_be_visible()
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", clave), original)
        self.assertEqual(pagina.locator("body").get_attribute("data-dispositivo"), "seguimiento")
        self.assertEqual(database.listar_alertas(), [])
        pagina.unroute("**/api/sesion")
        with pagina.expect_response("**/api/alertas") as respuesta:
            pagina.locator("#boton-sos").click()
        self.assertEqual(respuesta.value.status, 201)
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        registrada = database.listar_alertas()[0]
        self.assertEqual(registrada["dispositivo"], "seguimiento")
        self.assertEqual(registrada["evento_id"], json.loads(original)["evento_id"])
        self.assertEqual(datetime.fromisoformat(registrada["fecha_evento"]),
                         datetime.fromisoformat(json.loads(original)["fecha_evento"]))
        self.assertEqual(len(database.listar_alertas()), 1)
        self.assertIsNone(pagina.evaluate("clave => localStorage.getItem(clave)", clave))

    def retener_respuestas_reales(self, ruta, solo_cuerpo=False):
        # Bufferizar respuestas REALES del backend para entregarlas tarde incluso
        # después de abortar. No se fabrican credenciales ni se omite CSRF.
        self.pagina.add_init_script("""
            (() => {
                const fetchReal = window.fetch.bind(window);
                const rutaRetenida = RUTA_RETENIDA;
                const soloCuerpo = SOLO_CUERPO;
                window.respuestasRetenidas = [];
                window.fetch = async (...argumentos) => {
                    const respuesta = await fetchReal(...argumentos);
                    if (new URL(argumentos[0], location.href).pathname !== rutaRetenida) {
                        return respuesta;
                    }
                    const contenido = await respuesta.text();
                    const copia = new Response(contenido, {
                        status: respuesta.status, headers: respuesta.headers
                    });
                    const demorar = valor => new Promise(resolve => {
                        window.respuestasRetenidas.push(() => resolve(valor));
                        document.documentElement.dataset.retenidas = window.respuestasRetenidas.length;
                    });
                    if (soloCuerpo) {
                        copia.json = () => demorar(JSON.parse(contenido));
                        return copia;
                    }
                    return demorar(copia);
                };
            })();
        """.replace("RUTA_RETENIDA", json.dumps(ruta))
             .replace("SOLO_CUERPO", "true" if solo_cuerpo else "false"))

    def test_timeout_envio_sos_sin_respuesta_conserva_y_recupera(self):
        self.preparar_reloj_timeout()
        pagina = self.pagina
        pagina.route("**/api/alertas", lambda ruta: None)
        pagina.goto(self.url)
        pagina.evaluate("sesionActual")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        with pagina.expect_request("**/api/alertas"):
            pagina.locator("#boton-sos").click()
        original = pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE)
        pagina.clock.fast_forward(10000)
        expect(pagina.locator("#estado")).to_have_text("REGISTRO NO CONFIRMADO")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        expect(pagina.locator("#volver")).to_be_visible()
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE), original)
        self.assertEqual(database.listar_alertas(), [])
        pagina.unroute("**/api/alertas")
        with pagina.expect_response("**/api/alertas") as respuesta:
            pagina.locator("#boton-sos").click()
        self.assertEqual(respuesta.value.status, 201)
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        datos = respuesta.value.json()
        self.assertEqual(datos["evento_id"], json.loads(original)["evento_id"])
        self.assertEqual(datos["dispositivo"], DEVICE)
        self.assertEqual(datetime.fromisoformat(datos["fecha_evento"]),
                         datetime.fromisoformat(json.loads(original)["fecha_evento"]))
        self.assertEqual(len(database.listar_alertas()), 1)

    def test_timeout_presupuesto_unico_para_sesion_y_envio(self):
        self.preparar_reloj_timeout()
        self.retener_respuestas_reales("/api/sesion")
        pagina = self.pagina
        pagina.route("**/api/alertas", lambda ruta: None)
        pagina.goto(self.url)
        expect(pagina.locator("html")).to_have_attribute("data-retenidas", "1")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        pagina.locator("#boton-sos").click()
        original = pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE)
        pagina.clock.fast_forward(6000)
        with pagina.expect_request("**/api/alertas"):
            pagina.evaluate("window.respuestasRetenidas[0]()")
        pagina.clock.fast_forward(3999)
        expect(pagina.locator("#estado")).to_have_text("REGISTRANDO SOLICITUD")
        pagina.clock.fast_forward(1)
        expect(pagina.locator("#estado")).to_have_text("REGISTRO NO CONFIRMADO")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE), original)
        self.assertEqual(database.listar_alertas(), [])

    def test_timeout_sesion_tardia_no_interfiere_con_reintento(self):
        self.preparar_reloj_timeout()
        self.retener_respuestas_reales("/api/sesion")
        pagina = self.pagina
        envios = []
        pagina.on("request", lambda solicitud: envios.append(solicitud.post_data_json)
                  if solicitud.method == "POST" and solicitud.url.endswith("/api/alertas") else None)
        pagina.goto(self.url)
        expect(pagina.locator("html")).to_have_attribute("data-retenidas", "1")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        pagina.locator("#boton-sos").click()
        original = pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE)
        pagina.clock.fast_forward(10000)
        expect(pagina.locator("#estado")).to_have_text("REGISTRO NO CONFIRMADO")
        pagina.locator("#boton-sos").click()
        expect(pagina.locator("html")).to_have_attribute("data-retenidas", "2")
        pagina.evaluate("window.respuestasRetenidas[0]()")
        expect(pagina.locator("#estado")).to_have_text("REGISTRANDO SOLICITUD")
        expect(pagina.locator("#boton-sos")).to_be_disabled()
        self.assertEqual(envios, [])
        self.assertEqual(database.listar_alertas(), [])
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE), original)
        with pagina.expect_response("**/api/alertas") as respuesta:
            pagina.evaluate("window.respuestasRetenidas[1]()")
        self.assertEqual(respuesta.value.status, 201)
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        self.assertEqual(envios, [{"dispositivo": DEVICE, **json.loads(original)}])
        self.assertEqual(len(database.listar_alertas()), 1)

    def verificar_respuesta_sos_tardia(self, solo_cuerpo):
        self.preparar_reloj_timeout()
        self.retener_respuestas_reales("/api/alertas", solo_cuerpo=solo_cuerpo)
        pagina = self.pagina
        pagina.goto(self.url)
        pagina.evaluate("sesionActual")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        with pagina.expect_response("**/api/alertas") as primera:
            pagina.locator("#boton-sos").click()
        self.assertEqual(primera.value.status, 201)
        expect(pagina.locator("html")).to_have_attribute("data-retenidas", "1")
        original = pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE)
        filas = database.listar_alertas()
        self.assertEqual(len(filas), 1)
        pagina.clock.fast_forward(10000)
        expect(pagina.locator("#estado")).to_have_text("REGISTRO NO CONFIRMADO")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE), original)
        with pagina.expect_response("**/api/alertas") as segunda:
            pagina.locator("#boton-sos").click()
        self.assertEqual(segunda.value.status, 200)
        expect(pagina.locator("html")).to_have_attribute("data-retenidas", "2")
        # Entregar la respuesta vieja mientras el intento posterior sigue abierto.
        pagina.evaluate("window.respuestasRetenidas[0]()")
        expect(pagina.locator("#estado")).to_have_text("REGISTRANDO SOLICITUD")
        expect(pagina.locator("#boton-sos")).to_be_disabled()
        expect(pagina.locator("#volver")).to_be_hidden()
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE), original)
        self.assertEqual(database.listar_alertas(), filas)
        pagina.evaluate("window.respuestasRetenidas[1]()")
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        self.assertIsNone(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE))
        self.assertEqual(database.listar_alertas(), filas)
        self.assertEqual(filas[0]["evento_id"], json.loads(original)["evento_id"])
        self.assertEqual(filas[0]["dispositivo"], DEVICE)
        # El temporizador del segundo intento también debe quedar cancelado.
        pagina.clock.fast_forward(10000)
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")

    def test_timeout_sos_tardio_no_confirma_intento_posterior(self):
        self.verificar_respuesta_sos_tardia(False)

    def test_timeout_incluye_lectura_json_y_descarta_cuerpo_tardio(self):
        self.verificar_respuesta_sos_tardia(True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
