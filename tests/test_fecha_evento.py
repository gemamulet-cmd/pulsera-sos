import sqlite3
import sys
import threading
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import URLError

from werkzeug.serving import make_server

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "backend"), str(RAIZ / "simulador")]

import app as backend
import cola
import database
import pulsera

from seguridad_helpers import configurar, cliente_autenticado


class TestFechaEvento(unittest.TestCase):
    def setUp(self):
        configurar(self, backend.app)
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        for modulo, archivo in ((database, "servidor.db"), (cola, "cola.db")):
            parche = patch.object(modulo, "DB_PATH", Path(temporal.name) / archivo)
            parche.start()
            self.addCleanup(parche.stop)
        database.crear_tabla()
        database.crear_tabla_contactos()
        cola.crear_cola()
        self.cliente = cliente_autenticado(backend.app)

    def enviar(self, **campos):
        return self.cliente.post("/api/alertas", json={
            "dispositivo": "pulsera-demo-001", **campos
        })

    def test_normalizacion_zonas_horarias(self):
        for fecha in ("2026-12-23T12:30:00Z", "2026-12-23T09:30:00-03:00",
                      "2026-12-23T18:00:00+05:30", "2026-12-24T02:30:00+14:00",
                      "2026-12-23T12:30Z"):
            with self.subTest(fecha=fecha):
                respuesta = self.enviar(fecha_evento=fecha)
                self.assertEqual(respuesta.status_code, 201)
                datos = respuesta.get_json()
                self.assertEqual(datos["fecha_evento"], "2026-12-23T12:30:00+00:00")
                self.assertIsNone(datos["advertencia"])
                self.assertEqual(database.listar_alertas()[0]["fecha_evento"],
                                 datos["fecha_evento"])

    def test_fracciones_y_cambio_de_dia(self):
        respuesta = self.enviar(fecha_evento="2026-12-23T23:30:12.123-03:00")
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.get_json()["fecha_evento"],
                         "2026-12-24T02:30:12.123000+00:00")

    def test_fechas_invalidas_no_pierden_emergencia(self):
        invalidas = (True, 12, [], {}, "", "ayer", "2026-12-23",
                     "2026-12-23T12:30:00", "2026-02-30T12:30:00Z",
                     "2026-12-23T25:00:00Z", "2026-12-23T12:00:00+24:00",
                     "2026-12-23T12:00:00+03:60", "2026-12-23X12:00:00Z",
                     "0001-01-01T00:00:00+14:00", "9999-12-31T23:59:59-03:00")
        for indice, fecha in enumerate(invalidas):
            with self.subTest(fecha=fecha):
                campos = {"evento_id": f"invalida-{indice}", "fecha_evento": fecha}
                primera = self.enviar(**campos)
                repetida = self.enviar(**campos)
                self.assertEqual(primera.status_code, 201)
                self.assertEqual(repetida.status_code, 200)
                datos = primera.get_json()
                self.assertIsNone(datos["fecha_evento"])
                self.assertEqual(datos["advertencia"],
                                 "Fecha de evento inválida: se requiere ISO 8601 con zona horaria")
                self.assertEqual(repetida.get_json(), {**datos, "repetida": True})
                self.assertIsNone(database.listar_alertas()[0]["fecha_evento"])
        self.assertEqual(len(database.listar_alertas()), len(invalidas))

    def test_advertencias_fecha_y_ubicacion_se_conservan(self):
        for ubicacion, aviso in (([], "Formato de ubicación inválido"),
                                 ({"latitud": 999, "longitud": 0}, "Coordenadas inválidas")):
            with self.subTest(ubicacion=ubicacion):
                respuesta = self.enviar(fecha_evento="inválida", ubicacion=ubicacion)
                self.assertEqual(respuesta.status_code, 201)
                self.assertEqual(respuesta.get_json()["advertencia"],
                                 aviso + "; Fecha de evento inválida: se requiere ISO 8601 con zona horaria")

    def test_solicitudes_anteriores_y_null(self):
        for indice, campos in enumerate(({}, {"fecha_evento": None})):
            with self.subTest(campos=campos):
                datos = {"evento_id": f"anterior-{indice}", **campos}
                primera = self.enviar(**datos)
                repetida = self.enviar(**datos)
                self.assertEqual(primera.status_code, 201)
                self.assertEqual(repetida.status_code, 200)
                self.assertIsNone(primera.get_json()["fecha_evento"])
                self.assertIsNone(primera.get_json()["advertencia"])
                self.assertEqual(repetida.get_json(), {**primera.get_json(), "repetida": True})
                # Un cliente nuevo tampoco debe inventar una fecha al reintentar.
                actualizada = self.enviar(evento_id=datos["evento_id"],
                                          fecha_evento="2026-12-23T12:00:00Z")
                self.assertEqual(actualizada.get_json(), repetida.get_json())

    def test_reintento_no_modifica_ninguna_fecha(self):
        recepcion = datetime(2026, 12, 23, 18, tzinfo=timezone.utc)
        with patch.object(backend, "datetime") as reloj:
            reloj.now.return_value = recepcion
            reloj.fromisoformat.side_effect = datetime.fromisoformat
            primera = self.enviar(evento_id="estable", fecha_evento="2026-12-20T09:00:00-03:00")
        self.assertEqual(primera.status_code, 201)
        self.assertEqual(primera.get_json()["fecha"], recepcion.isoformat())
        original = database.listar_alertas()[0]
        for campos in ({}, {"fecha_evento": "2030-01-01T00:00:00Z"},
                       {"fecha_evento": "inválida"}):
            with self.subTest(campos=campos):
                repetida = self.enviar(evento_id="estable", **campos)
                self.assertEqual(repetida.status_code, 200)
                self.assertEqual(set(repetida.get_json()), set(primera.get_json()))
                self.assertEqual({k: repetida.get_json()[k] for k in original}, original)
                self.assertEqual(database.listar_alertas(), [original])

    def test_migracion_compatible_sin_perdida(self):
        # Construir una base previa a CON-02 exclusivamente en la carpeta temporal.
        ruta = database.DB_PATH.parent / "anterior.db"
        with patch.object(database, "DB_PATH", ruta):
            with closing(sqlite3.connect(ruta)) as conexion:
                conexion.execute("""CREATE TABLE alertas (
                    id INTEGER PRIMARY KEY, dispositivo TEXT NOT NULL,
                    fecha TEXT NOT NULL, estado TEXT NOT NULL,
                    evento_id TEXT, responsable_id INTEGER,
                    responsable_nombre TEXT, fecha_atencion TEXT,
                    latitud REAL, longitud REAL)""")
                conexion.execute("""INSERT INTO alertas VALUES
                    (7, 'pulsera-demo-001', '2026-12-20T10:00:00+00:00',
                     'en_atencion', 'antigua', 3, 'Ana',
                     '2026-12-20T10:05:00+00:00', -31.54, -68.53)""")
                conexion.commit()
            anteriores = database.listar_alertas()
            database.crear_tabla()
            database.crear_tabla_contactos()
            migrada = database.listar_alertas()[0]
            self.assertIsNone(migrada["fecha_evento"])
            self.assertEqual({k: migrada[k] for k in anteriores[0]}, anteriores[0])
            database.crear_tabla()
            self.assertEqual(database.listar_alertas(), [migrada])
            repetida = self.enviar(evento_id="antigua", fecha_evento="2026-12-23T12:00:00Z")
            self.assertEqual(repetida.status_code, 200)
            self.assertEqual(database.listar_alertas(), [migrada])
            nueva = self.enviar(evento_id="nueva", fecha_evento="2026-12-23T12:00:00Z")
            self.assertEqual(nueva.status_code, 201)
            self.assertGreater(nueva.get_json()["id"], 7)

    def test_simulador_sin_conexion_reapertura_y_envio_posterior(self):
        activacion = datetime(2026, 12, 20, 9, 30, tzinfo=timezone.utc)
        with patch.object(pulsera, "datetime") as reloj:
            reloj.now.return_value = activacion
            pulsera.activar_sos()
        original = cola.listar_pendientes()[0]
        self.assertEqual(original["fecha_evento"], activacion.isoformat())
        self.assertTrue(original["evento_id"])
        with patch.object(pulsera, "urlopen", side_effect=URLError("sin conexión")):
            self.assertEqual(pulsera.enviar_alerta(original), "pendiente")
        cola.crear_cola()
        self.assertEqual(cola.listar_pendientes(), [original])

        servidor = make_server("127.0.0.1", 0, backend.app)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        try:
            with patch.object(pulsera, "API_URL", f"http://127.0.0.1:{servidor.server_port}/api/alertas"):
                # Confirmación perdida: la fila llega, pero el pendiente se conserva.
                self.assertEqual(pulsera.enviar_alerta(original), "confirmada")
                registrada = database.listar_alertas()[0]
                pulsera.procesar_cola()
                self.assertEqual(database.listar_alertas(), [registrada])
                self.assertEqual(registrada["fecha_evento"], activacion.isoformat())
                self.assertGreater(datetime.fromisoformat(registrada["fecha"]), activacion)
                self.assertEqual(cola.listar_pendientes(), [])
        finally:
            servidor.shutdown()
            hilo.join(timeout=5)
            servidor.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
