import sys
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright, expect

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))

import database
from app import app

from seguridad_helpers import configurar, autenticar_navegador


class TestAlertaWeb(unittest.TestCase):
    def setUp(self):
        configurar(self, app)


    def test_ui_08(self):

        with TemporaryDirectory() as carpeta:

            with patch.object(
                database, "DB_PATH",
                Path(carpeta) / "pruebas_web.db"
            ):

                database.crear_tabla()
                database.crear_tabla_contactos()

                servidor = make_server("127.0.0.1", 0, app)

                hilo = threading.Thread(
                    target=servidor.serve_forever,
                    daemon=True
                )
                hilo.start()

                url = f"http://127.0.0.1:{servidor.server_port}"

                solicitudes = []
                codigos = []

                try:
                    with sync_playwright() as playwright:

                        navegador = playwright.chromium.launch(
                            channel="chrome",
                            headless=True
                        )

                        try:
                            pagina = navegador.new_page(
                                viewport={
                                    "width": 390,
                                    "height": 844
                                }
                            )

                            def interceptar(ruta):
                                if ruta.request.method != "POST":
                                    ruta.continue_()
                                    return

                                solicitudes.append(
                                    ruta.request.post_data_json
                                )

                                # Identificador y fecha ya deben estar persistidos
                                # antes de permitir que la solicitud llegue al servidor.
                                self.assertEqual(
                                    pagina.evaluate(
                                        "clave => JSON.parse(localStorage.getItem(clave))",
                                        "sos-pendiente-pulsera-demo-001"
                                    ),
                                    {"evento_id": solicitudes[-1]["evento_id"],
                                     "fecha_evento": solicitudes[-1]["fecha_evento"]}
                                )

                                respuesta = ruta.fetch()
                                codigos.append(respuesta.status)

                                if len(solicitudes) == 1:
                                    ruta.abort()
                                else:
                                    ruta.fulfill(response=respuesta)

                            pagina.route(
                                "**/api/alertas",
                                interceptar
                            )

                            autenticar_navegador(pagina.context, url)
                            pagina.goto(url)

                            estado = pagina.locator("#estado")
                            boton = pagina.locator("#boton-sos")

                            clave = "sos-pendiente-pulsera-demo-001"

                            # Primer envio: respuesta perdida.
                            expect(boton).to_be_enabled()
                            boton.click()

                            expect(estado).to_have_text(
                                "REGISTRO NO CONFIRMADO"
                            )

                            self.assertEqual(codigos, [201])

                            self.assertEqual(
                                len(database.listar_alertas()), 1
                            )

                            evento_original = solicitudes[0]["evento_id"]

                            self.assertEqual(
                                pagina.evaluate(
                                    "clave => JSON.parse(localStorage.getItem(clave))",
                                    clave
                                ),
                                {"evento_id": evento_original,
                                 "fecha_evento": solicitudes[0]["fecha_evento"]}
                            )

                            print("PASS: alerta guardada sin confirmacion")

                            # Recarga y reintento.
                            pagina.reload()

                            expect(estado).to_have_text(
                                "SOLICITUD PENDIENTE"
                            )

                            expect(boton).to_be_enabled()
                            boton.click()

                            expect(estado).to_have_text(
                                "SOLICITUD REGISTRADA"
                            )

                            self.assertEqual(codigos, [201, 200])

                            self.assertEqual(
                                solicitudes[1]["fecha_evento"],
                                solicitudes[0]["fecha_evento"]
                            )

                            self.assertEqual(
                                solicitudes[1]["evento_id"],
                                evento_original
                            )

                            self.assertEqual(
                                len(database.listar_alertas()), 1
                            )

                            self.assertIsNone(
                                pagina.evaluate(
                                    "clave => localStorage.getItem(clave)",
                                    clave
                                )
                            )

                            print("PASS: reintento sin duplicados")

                            # Una nueva emergencia.
                            pagina.reload()

                            expect(boton).to_be_enabled()
                            boton.click()

                            expect(estado).to_have_text(
                                "SOLICITUD REGISTRADA"
                            )

                            self.assertEqual(codigos, [201, 200, 201])

                            self.assertNotEqual(
                                solicitudes[2]["evento_id"],
                                evento_original
                            )

                            self.assertEqual(
                                len(database.listar_alertas()), 2
                            )

                            print("PASS: nueva alerta independiente")

                        finally:
                            navegador.close()

                finally:
                    servidor.shutdown()
                    hilo.join(timeout=5)
                    servidor.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
