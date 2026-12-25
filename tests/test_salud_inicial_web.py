import json
import sys
import unittest
from pathlib import Path

from playwright.sync_api import expect

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))

import database
import test_seguridad_web as soporte
from seguridad_helpers import DEVICE

CLAVE = "sos-pendiente-" + DEVICE


class TestSaludInicialWeb(unittest.TestCase):
    def setUp(self):
        # Composición: reutilizar el entorno temporal sin heredar ni duplicar tests.
        self.web = soporte.TestSeguridadWeb("test_timeout_consulta_sesion_conserva_pendiente")
        self.addCleanup(self.web.doCleanups)
        self.web.setUp()
        self.web.preparar_reloj_timeout()
        self.pagina = self.web.pagina

    def tearDown(self):
        self.assertEqual(self.web.errores, [])

    def verificar_sos_mientras_salud_no_responde(self, con_pendiente):
        pagina = self.pagina
        evento = {"evento_id": "salud-pendiente-original", "fecha_evento": "2026-12-20T10:00:00Z"}
        original = None
        if con_pendiente:
            pagina.add_init_script(
                "localStorage.setItem(" + json.dumps(CLAVE) + ", " + json.dumps(json.dumps(evento)) + ");"
            )
            # Simular una confirmación perdida: el servidor ya tiene el evento.
            original, _ = database.registrar_alerta(
                DEVICE, "2026-12-20T10:01:00+00:00",
                evento_id=evento["evento_id"], fecha_evento=evento["fecha_evento"]
            )
        pagina.route("**/api/salud", lambda ruta: None)
        pagina.goto(self.web.url)
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE),
                         json.dumps(evento) if con_pendiente else None)
        with pagina.expect_request("**/api/alertas") as solicitud, \
             pagina.expect_response("**/api/alertas") as respuesta:
            pagina.locator("#boton-sos").click()
        self.assertEqual(respuesta.value.status, 200 if con_pendiente else 201)
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        datos = solicitud.value.post_data_json
        assert isinstance(datos, dict)
        self.assertEqual(datos["dispositivo"], DEVICE)
        self.assertTrue(datos["evento_id"])
        self.assertTrue(datos["fecha_evento"])
        self.assertEqual(len(database.listar_alertas()), 1)
        if con_pendiente:
            self.assertEqual(datos, {"dispositivo": DEVICE, **evento})
            self.assertEqual(database.listar_alertas(), [original])
        self.assertIsNone(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE))
        # El timeout informativo posterior no puede sobrescribir el éxito del SOS.
        mensaje = pagina.locator("#mensaje").inner_text()
        pagina.clock.fast_forward(3000)
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        expect(pagina.locator("#mensaje")).to_have_text(mensaje)
        expect(pagina.locator("#boton-sos")).to_be_disabled()

    def test_salud_sin_respuesta_permite_nueva_alerta(self):
        self.verificar_sos_mientras_salud_no_responde(False)

    def test_salud_sin_respuesta_permite_recuperar_pendiente(self):
        self.verificar_sos_mientras_salud_no_responde(True)

    def test_salud_y_sesion_sin_respuesta_conservan_y_recuperan_sos(self):
        pagina = self.pagina
        self.web.retener_respuestas_reales("/api/salud")
        pagina.route("**/api/sesion", lambda ruta: None)
        pagina.goto(self.web.url)
        expect(pagina.locator("html")).to_have_attribute("data-retenidas", "1")
        pagina.locator("#boton-sos").click()
        original = pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE)
        self.assertTrue(original)
        pagina.clock.fast_forward(3000)
        expect(pagina.locator("#estado-servidor")).to_have_text("CONEXIÓN NO CONFIRMADA")
        expect(pagina.locator("#estado")).to_have_text("REGISTRANDO SOLICITUD")
        pagina.clock.fast_forward(7000)
        expect(pagina.locator("#estado")).to_have_text("REGISTRO NO CONFIRMADO")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE), original)
        self.assertEqual(database.listar_alertas(), [])
        # Reintentar mientras sesión sigue sin responder y liberar salud vencida.
        pagina.locator("#boton-sos").click()
        pagina.evaluate("window.respuestasRetenidas[0]()")
        expect(pagina.locator("#estado-servidor")).to_have_text("CONEXIÓN NO CONFIRMADA")
        expect(pagina.locator("#estado")).to_have_text("REGISTRANDO SOLICITUD")
        expect(pagina.locator("#boton-sos")).to_be_disabled()
        pagina.clock.fast_forward(10000)
        expect(pagina.locator("#estado")).to_have_text("REGISTRO NO CONFIRMADO")
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE), original)
        pagina.unroute("**/api/sesion")
        with pagina.expect_request("**/api/alertas") as solicitud:
            pagina.locator("#boton-sos").click()
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        self.assertEqual(solicitud.value.post_data_json, {"dispositivo": DEVICE, **json.loads(original)})
        self.assertEqual(len(database.listar_alertas()), 1)
        self.assertIsNone(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE))

    def test_salud_timeout_tres_segundos_con_y_sin_pendiente(self):
        pagina = self.pagina
        pagina.route("**/api/salud", lambda ruta: None)
        for con_pendiente in (False, True):
            with self.subTest(con_pendiente=con_pendiente):
                original = json.dumps({"evento_id": "salud-plazo", "fecha_evento": "2026-12-20T10:00:00Z"})
                if con_pendiente:
                    pagina.add_init_script(
                        "localStorage.setItem(" + json.dumps(CLAVE) + ", " + json.dumps(original) + ");"
                    )
                pagina.goto(self.web.url)
                expect(pagina.locator("#boton-sos")).to_be_enabled()
                estado_inicial = pagina.locator("#estado").inner_text()
                pagina.clock.fast_forward(2999)
                expect(pagina.locator("#estado-servidor")).to_have_text("VERIFICANDO CONEXIÓN")
                pagina.clock.fast_forward(1)
                expect(pagina.locator("#estado-servidor")).to_have_text("CONEXIÓN NO CONFIRMADA")
                expect(pagina.locator("#estado")).to_have_text(estado_inicial)
                expect(pagina.locator("#boton-sos")).to_be_enabled()
                self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE),
                                 original if con_pendiente else None)
                self.assertEqual(database.listar_alertas(), [])

    def test_salud_disponible_con_y_sin_pendiente(self):
        pagina = self.pagina
        for con_pendiente in (False, True):
            with self.subTest(con_pendiente=con_pendiente):
                original = json.dumps({"evento_id": "salud-disponible", "fecha_evento": "2026-12-20T10:00:00Z"})
                if con_pendiente:
                    pagina.add_init_script(
                        "localStorage.setItem(" + json.dumps(CLAVE) + ", " + json.dumps(original) + ");"
                    )
                pagina.goto(self.web.url)
                expect(pagina.locator("#estado-servidor")).to_have_text("SERVIDOR DISPONIBLE")
                expect(pagina.locator("#estado")).to_have_text(
                    "SOLICITUD PENDIENTE" if con_pendiente else "LISTO PARA PEDIR AYUDA"
                )
                expect(pagina.locator("#boton-sos")).to_be_enabled()
                self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE),
                                 original if con_pendiente else None)
                pagina.clock.fast_forward(3000)
                expect(pagina.locator("#estado-servidor")).to_have_text("SERVIDOR DISPONIBLE")
                self.assertEqual(database.listar_alertas(), [])

    def test_salud_tardia_durante_envio_respeta_estado_y_plazo_sos(self):
        pagina = self.pagina
        self.web.retener_respuestas_reales("/api/salud")
        pagina.route("**/api/alertas", lambda ruta: None)
        pagina.goto(self.web.url)
        expect(pagina.locator("html")).to_have_attribute("data-retenidas", "1")
        with pagina.expect_request("**/api/alertas"):
            pagina.locator("#boton-sos").click()
        original = pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE)
        pagina.clock.fast_forward(1000)
        pagina.evaluate("window.respuestasRetenidas[0]()")
        expect(pagina.locator("#estado-servidor")).to_have_text("SERVIDOR DISPONIBLE")
        expect(pagina.locator("#estado")).to_have_text("REGISTRANDO SOLICITUD")
        expect(pagina.locator("#boton-sos")).to_be_disabled()
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE), original)
        pagina.clock.fast_forward(8999)
        expect(pagina.locator("#estado")).to_have_text("REGISTRANDO SOLICITUD")
        pagina.clock.fast_forward(1)
        expect(pagina.locator("#estado")).to_have_text("REGISTRO NO CONFIRMADO")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE), original)
        self.assertEqual(database.listar_alertas(), [])

    def verificar_salud_tardia_tras_confirmacion(self, vence_salud):
        pagina = self.pagina
        self.web.retener_respuestas_reales("/api/salud")
        pagina.goto(self.web.url)
        expect(pagina.locator("html")).to_have_attribute("data-retenidas", "1")
        with pagina.expect_response("**/api/alertas") as respuesta:
            pagina.locator("#boton-sos").click()
        self.assertEqual(respuesta.value.status, 201)
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        mensaje = pagina.locator("#mensaje").inner_text()
        filas = database.listar_alertas()
        pagina.clock.fast_forward(3000 if vence_salud else 1000)
        pagina.evaluate("window.respuestasRetenidas[0]()")
        expect(pagina.locator("#estado-servidor")).to_have_text(
            "CONEXIÓN NO CONFIRMADA" if vence_salud else "SERVIDOR DISPONIBLE"
        )
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        expect(pagina.locator("#mensaje")).to_have_text(mensaje)
        expect(pagina.locator("#boton-sos")).to_be_disabled()
        expect(pagina.locator("#volver")).to_be_visible()
        self.assertIsNone(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE))
        self.assertEqual(database.listar_alertas(), filas)
        self.assertEqual(len(filas), 1)

    def test_salud_tardia_tras_confirmacion_no_sobrescribe_exito(self):
        self.verificar_salud_tardia_tras_confirmacion(False)

    def test_salud_respuesta_posterior_a_tres_segundos_se_descarta(self):
        self.verificar_salud_tardia_tras_confirmacion(True)

    def test_salud_no_habilita_sos_si_almacenamiento_no_disponible(self):
        pagina = self.pagina
        pagina.add_init_script("Object.defineProperty(window, 'localStorage', {get() {throw new Error('bloqueado');}});")
        for sin_respuesta in (False, True):
            with self.subTest(sin_respuesta=sin_respuesta):
                if sin_respuesta:
                    pagina.route("**/api/salud", lambda ruta: None)
                pagina.goto(self.web.url)
                expect(pagina.locator("#estado")).to_have_text("ALMACENAMIENTO NO DISPONIBLE")
                expect(pagina.locator("#boton-sos")).to_be_disabled()
                if sin_respuesta:
                    pagina.clock.fast_forward(3000)
                expect(pagina.locator("#estado-servidor")).to_have_text(
                    "CONEXIÓN NO CONFIRMADA" if sin_respuesta else "SERVIDOR DISPONIBLE"
                )
                expect(pagina.locator("#estado")).to_have_text("ALMACENAMIENTO NO DISPONIBLE")
                expect(pagina.locator("#boton-sos")).to_be_disabled()
                self.assertEqual(database.listar_alertas(), [])

    def test_salud_no_oculta_error_de_escritura_del_pendiente(self):
        pagina = self.pagina
        self.web.retener_respuestas_reales("/api/salud")
        pagina.add_init_script("Storage.prototype.setItem = () => {throw new Error('sin espacio');};")
        envios = []
        pagina.on("request", lambda solicitud: envios.append(solicitud.url)
                  if solicitud.method == "POST" else None)
        pagina.goto(self.web.url)
        expect(pagina.locator("html")).to_have_attribute("data-retenidas", "1")
        pagina.locator("#boton-sos").click()
        expect(pagina.locator("#estado")).to_have_text("NO SE PUDO PREPARAR LA ALERTA")
        mensaje = pagina.locator("#mensaje").inner_text()
        pagina.evaluate("window.respuestasRetenidas[0]()")
        expect(pagina.locator("#estado-servidor")).to_have_text("SERVIDOR DISPONIBLE")
        expect(pagina.locator("#estado")).to_have_text("NO SE PUDO PREPARAR LA ALERTA")
        expect(pagina.locator("#mensaje")).to_have_text(mensaje)
        self.assertEqual(envios, [])
        self.assertIsNone(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE))
        self.assertEqual(database.listar_alertas(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
