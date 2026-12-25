import re
import sys
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))

import database
from app import app

CLAVE = "sos-pendiente-pulsera-demo-001"

from seguridad_helpers import configurar, autenticar_navegador


class TestFechaEventoWeb(unittest.TestCase):
    def setUp(self):
        configurar(self, app)
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        parche = patch.object(database, "DB_PATH", Path(temporal.name) / "web.db")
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
        self.contexto = navegador.new_context(timezone_id="America/Argentina/Buenos_Aires")
        self.addCleanup(self.contexto.close)
        autenticar_navegador(self.contexto, self.url)
        self.pagina = self.contexto.new_page()
        self.errores = []
        self.pagina.on("pageerror", lambda error: self.errores.append(str(error)))

    def tearDown(self):
        self.assertEqual(self.errores, [])

    def cerrar_servidor(self):
        self.servidor.shutdown()
        self.hilo.join(timeout=5)
        self.servidor.server_close()

    def test_activacion_offline_persiste_fecha_e_id_antes_del_envio(self):
        pagina = self.pagina
        pagina.clock.set_fixed_time(datetime(2026, 12, 20, 12, tzinfo=timezone.utc))
        pagina.route("**/api/salud", lambda ruta: ruta.abort())
        pagina.goto(self.url)
        expect(pagina.locator("#estado-servidor")).to_have_text("CONEXIÓN NO CONFIRMADA")
        expect(pagina.locator("#estado")).to_have_text("LISTO PARA PEDIR AYUDA")
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        self.contexto.set_offline(True)
        pagina.locator("#boton-sos").click()
        expect(pagina.locator("#estado")).to_have_text("REGISTRO NO CONFIRMADO")
        guardado = pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE)
        evento = pagina.evaluate("clave => JSON.parse(localStorage.getItem(clave))", CLAVE)
        self.assertEqual(evento["fecha_evento"], "2026-12-20T12:00:00.000Z")
        self.assertTrue(evento["evento_id"])
        self.assertEqual(database.listar_alertas(), [])

        self.contexto.set_offline(False)
        pagina.unroute("**/api/salud")
        pagina.clock.set_fixed_time(datetime(2026, 12, 23, 18, tzinfo=timezone.utc))
        pagina.reload()
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD PENDIENTE")
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE), guardado)
        with pagina.expect_request("**/api/alertas") as solicitud:
            pagina.locator("#boton-sos").click()
        expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
        self.assertEqual(solicitud.value.post_data_json, {
            "dispositivo": "pulsera-demo-001", **evento
        })
        registrada = database.listar_alertas()[0]
        self.assertEqual(registrada["evento_id"], evento["evento_id"])
        self.assertEqual(registrada["fecha_evento"], "2026-12-20T12:00:00+00:00")
        self.assertGreater(datetime.fromisoformat(registrada["fecha"]),
                           datetime.fromisoformat(registrada["fecha_evento"]))
        self.assertIsNone(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE))

    def test_pendientes_anteriores_sin_fecha_y_sin_duplicados(self):
        pagina = self.pagina
        pagina.goto(self.url)
        for indice, evento_id in enumerate(("pendiente-antiguo", "123")):
            with self.subTest(evento_id=evento_id):
                original = None
                if indice == 1:
                    original, _ = database.registrar_alerta(
                        "pulsera-demo-001", "2026-12-20T12:00:00+00:00",
                        evento_id=evento_id
                    )
                pagina.evaluate("([clave, valor]) => localStorage.setItem(clave, valor)",
                                [CLAVE, evento_id])
                pagina.reload()
                expect(pagina.locator("#estado")).to_have_text("SOLICITUD PENDIENTE")
                with pagina.expect_response("**/api/alertas") as respuesta:
                    pagina.locator("#boton-sos").click()
                expect(pagina.locator("#estado")).to_have_text("SOLICITUD REGISTRADA")
                self.assertEqual(respuesta.value.status, 201 if indice == 0 else 200)
                datos = respuesta.value.json()
                self.assertEqual(datos["evento_id"], evento_id)
                self.assertIsNone(datos["fecha_evento"])
                self.assertIsNone(datos["advertencia"])
                self.assertIsNone(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE))
                if original is not None:
                    self.assertEqual(database.listar_alertas()[0], original)
        self.assertEqual(len(database.listar_alertas()), 2)

    def test_no_envia_si_no_puede_persistir_fecha_e_id(self):
        pagina = self.pagina
        pagina.add_init_script("Storage.prototype.setItem = () => { throw new Error('sin espacio'); };")
        solicitudes = []
        pagina.on("request", lambda solicitud: solicitudes.append(solicitud.method))
        pagina.goto(self.url)
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        pagina.locator("#boton-sos").click()
        expect(pagina.locator("#estado")).to_have_text("NO SE PUDO PREPARAR LA ALERTA")
        self.assertNotIn("POST", solicitudes)
        self.assertEqual(database.listar_alertas(), [])
        self.assertIsNone(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE))

    def test_pendiente_corrupto_no_se_reemplaza(self):
        pagina = self.pagina
        pagina.goto(self.url)
        pagina.evaluate("clave => localStorage.setItem(clave, '{incompleto')", CLAVE)
        pagina.reload()
        expect(pagina.locator("#boton-sos")).to_be_enabled()
        pagina.locator("#boton-sos").click()
        expect(pagina.locator("#estado")).to_have_text("NO SE PUDO PREPARAR LA ALERTA")
        self.assertEqual(pagina.evaluate("clave => localStorage.getItem(clave)", CLAVE),
                         "{incompleto")
        self.assertEqual(database.listar_alertas(), [])

    def test_panel_distingue_fechas_y_no_prioriza_reloj_dispositivo(self):
        antigua, _ = database.registrar_alerta(
            "pulsera-demo-001", "2026-12-23T15:00:00+00:00", evento_id="futura",
            fecha_evento="2099-12-23T12:30:00+00:00"
        )
        nueva, _ = database.registrar_alerta(
            "pulsera-demo-001", "2026-12-23T16:00:00+00:00", evento_id="normal",
            fecha_evento="2026-12-23T12:30:00+00:00"
        )
        sin_fecha, _ = database.registrar_alerta(
            "pulsera-demo-001", "2026-12-23T17:00:00+00:00", evento_id="anterior"
        )
        pagina = self.pagina
        pagina.goto(self.url + "/panel")
        tarjetas = pagina.locator("#historial-alertas article")
        expect(tarjetas).to_have_count(3)
        expect(tarjetas.locator("h3")).to_have_text([
            f"Alerta SOS #{sin_fecha['id']}", f"Alerta SOS #{nueva['id']}",
            f"Alerta SOS #{antigua['id']}"
        ])
        expect(tarjetas.nth(0).locator(".fecha-evento")).to_have_text(
            "Activación según el dispositivo: No disponible")
        expect(tarjetas.nth(1).locator(".fecha-evento")).to_have_text(
            re.compile(r"Activación según el dispositivo: 23/12/2026.*09:30:00"))
        expect(tarjetas.nth(1).locator(".fecha-recepcion")).to_have_text(
            re.compile(r"Recepción por el servidor: 23/12/2026.*13:00:00"))
        expect(pagina.get_by_text("La hora de activación depende del reloj", exact=False)).to_be_visible()
        self.assertNotIn("1970", " ".join(tarjetas.all_inner_texts()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
