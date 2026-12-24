import sys
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from werkzeug.serving import make_server
import sqlite3
import json
from contextlib import closing

RAIZ = Path(__file__).resolve().parents[1]

sys.path[:0] = [
    str(RAIZ / "backend"),
    str(RAIZ / "simulador")
]

import database
import cola
import pulsera
from app import app

from seguridad_helpers import configurar


class TestColaRechazada(unittest.TestCase):
    def setUp(self):
        configurar(self, app)


    def test_sim_03(self):
        invalida = {
            "dispositivo": "",
            "evento_id": "qa-invalida"
        }

        valida = {
            "dispositivo": "pulsera-demo-001",
            "evento_id": "qa-valida"
        }

        with TemporaryDirectory() as carpeta:
            with patch.object(database, "DB_PATH",
                              Path(carpeta) / "servidor.db"), \
                 patch.object(cola, "DB_PATH",
                              Path(carpeta) / "cola.db"):

                database.crear_tabla()
                database.crear_tabla_contactos()
                cola.crear_cola()

                cola.guardar_pendiente(invalida)
                cola.guardar_pendiente(valida)

                servidor = make_server(
                    "127.0.0.1", 0, app
                )

                hilo = threading.Thread(
                    target=servidor.serve_forever,
                    daemon=True
                )

                hilo.start()

                try:
                    url = (
                        f"http://127.0.0.1:"
                        f"{servidor.server_port}/api/alertas"
                    )

                    with patch.object(pulsera, "API_URL", url), \
                         patch.object(pulsera, "time") as reloj:

                        reloj.sleep.side_effect = AssertionError(
                            "La cola no debería necesitar reintentos"
                        )

                        pulsera.procesar_cola()

                        self.assertEqual(
                            cola.listar_pendientes(), []
                        )

                        self.assertEqual(
                            cola.listar_rechazadas(), [invalida]
                        )

                        self.assertEqual(
                            [a["evento_id"]
                             for a in database.listar_alertas()],
                            ["qa-valida"]
                        )

                        # Reabrir la cola y reenviar el evento.
                        cola.crear_cola()
                        cola.guardar_pendiente(valida)
                        pulsera.procesar_cola()

                        self.assertEqual(
                            cola.listar_pendientes(), []
                        )

                        self.assertEqual(
                            cola.listar_rechazadas(), [invalida]
                        )

                        self.assertEqual(
                            [a["evento_id"]
                             for a in database.listar_alertas()],
                            ["qa-valida"]
                        )

                finally:
                    servidor.shutdown()
                    hilo.join(timeout=5)
                    servidor.server_close()
    def test_migracion_cola(self):
        datos = {
            "dispositivo": "pulsera-demo-001",
            "evento_id": "evento-anterior"
        }

        with TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "cola_anterior.db"

            with patch.object(cola, "DB_PATH", ruta):

                with closing(sqlite3.connect(ruta)) as conexion:
                    conexion.execute("""
                        CREATE TABLE pendientes (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            evento_id TEXT NOT NULL UNIQUE,
                            datos TEXT NOT NULL
                        )
                    """)

                    conexion.execute("""
                        INSERT INTO pendientes (evento_id, datos)
                        VALUES (?, ?)
                    """, (datos["evento_id"], json.dumps(datos)))

                    conexion.commit()

                cola.crear_cola()

                self.assertEqual(
                    cola.listar_pendientes(), [datos]
                )

                cola.marcar_rechazada(datos["evento_id"])
                cola.crear_cola()

                self.assertEqual(
                    cola.listar_pendientes(), []
                )

                self.assertEqual(
                    cola.listar_rechazadas(), [datos]
                )

if __name__ == "__main__":
    unittest.main(verbosity=2)
