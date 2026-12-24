import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))

import database
from app import app

from seguridad_helpers import configurar, cliente_autenticado


class TestContratoAPI(unittest.TestCase):

    def setUp(self):
        configurar(self, app)
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)

        parche = patch.object(
            database,
            "DB_PATH",
            Path(temporal.name) / "contrato.db"
        )

        parche.start()
        self.addCleanup(parche.stop)

        database.crear_tabla()
        database.crear_tabla_contactos()

        self.cliente = cliente_autenticado(app)

    def verificar_respuestas(self, datos, advertencia=None):

        primera = self.cliente.post(
            "/api/alertas", json=datos
        )

        repetida = self.cliente.post(
            "/api/alertas", json=datos
        )

        self.assertEqual(primera.status_code, 201)
        self.assertEqual(repetida.status_code, 200)

        nueva = primera.get_json()
        existente = repetida.get_json()

        # Ambas respuestas deben tener los mismos campos.
        self.assertEqual(set(nueva), set(existente))

        self.assertIs(nueva["repetida"], False)
        self.assertIs(existente["repetida"], True)

        self.assertEqual(
            nueva["advertencia"], advertencia
        )

        self.assertEqual(
            existente["advertencia"], advertencia
        )

        # Los datos originales no deben cambiar.
        nueva.pop("repetida")
        existente.pop("repetida")

        self.assertEqual(nueva, existente)

        registrada = database.listar_alertas()[0]
        self.assertEqual(set(nueva), set(registrada) | {"advertencia"})
        self.assertEqual(
            {clave: nueva[clave] for clave in registrada}, registrada
        )

        self.assertEqual(
            len(database.listar_alertas()), 1
        )

    def test_con_01_sin_ubicacion(self):
        self.verificar_respuestas({
            "dispositivo": "pulsera-demo-001",
            "evento_id": "contrato-001"
        })

    def test_con_01_ubicacion_valida(self):
        self.verificar_respuestas({
            "dispositivo": "pulsera-demo-001",
            "evento_id": "contrato-002",
            "ubicacion": {
                "latitud": -31.54,
                "longitud": -68.53,
                "precision_m": 15
            }
        })

    def test_con_01_ubicacion_invalida(self):
        self.verificar_respuestas({
            "dispositivo": "pulsera-demo-001",
            "evento_id": "contrato-003",
            "ubicacion": {
                "latitud": 999,
                "longitud": -68.53
            }
        }, advertencia="Coordenadas inválidas")

    def test_coordenadas_invalidas(self):
        valores = [True, False, None, "0", [], {}, 181, -181,
                   float("nan"), float("inf"), -float("inf")]
        for campo in ("latitud", "longitud"):
            for indice, valor in enumerate(valores):
                with self.subTest(campo=campo, valor=valor):
                    ubicacion = {"latitud": 0, "longitud": 0, campo: valor}
                    respuesta = self.cliente.post("/api/alertas", json={
                        "dispositivo": "validaciones",
                        "evento_id": f"{campo}-{indice}",
                        "ubicacion": ubicacion
                    })
                    self.assertEqual(respuesta.status_code, 201)
                    alerta = respuesta.get_json()
                    self.assertEqual(alerta["advertencia"], "Coordenadas inválidas")
                    for clave in ("latitud", "longitud", "precision_m",
                                  "fecha_ubicacion", "origen_ubicacion"):
                        self.assertIsNone(alerta[clave])

    def test_limites_coordenadas_y_precision_valida(self):
        for indice, (latitud, longitud, precision) in enumerate([
            (-90, -180, 0), (90, 180, 15), (0, 0, 0.25)
        ]):
            with self.subTest(latitud=latitud, longitud=longitud):
                respuesta = self.cliente.post("/api/alertas", json={
                    "dispositivo": "limites", "evento_id": f"limite-{indice}",
                    "ubicacion": {"latitud": latitud, "longitud": longitud,
                                  "precision_m": precision}
                })
                self.assertEqual(respuesta.status_code, 201)
                alerta = respuesta.get_json()
                self.assertIsNone(alerta["advertencia"])
                self.assertEqual(alerta["latitud"], latitud)
                self.assertEqual(alerta["longitud"], longitud)
                self.assertEqual(alerta["precision_m"], precision)

    def test_precision_invalida_conserva_coordenadas(self):
        for valor in (True, False, None, "15", [], {}, -1,
                      float("nan"), float("inf"), -float("inf")):
            with self.subTest(precision=valor):
                respuesta = self.cliente.post("/api/alertas", json={
                    "dispositivo": "precision",
                    "ubicacion": {"latitud": -31.54, "longitud": -68.53,
                                  "precision_m": valor}
                })
                self.assertEqual(respuesta.status_code, 201)
                alerta = respuesta.get_json()
                self.assertIsNone(alerta["precision_m"])
                self.assertEqual(alerta["latitud"], -31.54)
                self.assertEqual(alerta["longitud"], -68.53)
                self.assertIsNone(alerta["advertencia"])
                self.assertEqual(database.listar_alertas()[0]["id"], alerta["id"])
                self.assertIsNone(database.listar_alertas()[0]["precision_m"])

    def test_formato_ubicacion_invalido(self):
        self.verificar_respuestas({
            "dispositivo": "formato", "evento_id": "formato-1",
            "ubicacion": []
        }, advertencia="Formato de ubicación inválido")

    def test_reintento_conserva_datos_y_seguimiento_registrados(self):
        datos = {
            "dispositivo": "seguimiento", "evento_id": "seguimiento-1",
            "ubicacion": {"latitud": 10, "longitud": 20, "precision_m": 5}
        }
        primera = self.cliente.post("/api/alertas", json=datos)
        self.assertEqual(primera.status_code, 201)
        id_alerta = primera.get_json()["id"]
        contacto = self.cliente.post("/api/contactos", json={
            "dispositivo": "seguimiento", "nombre": "Ana",
            "telefono": "+5491112345678"
        })
        self.assertEqual(contacto.status_code, 201)
        id_contacto = contacto.get_json()["id"]
        respuesta = self.cliente.patch(f"/api/alertas/{id_alerta}/atender",
                                      json={"contacto_id": id_contacto})
        self.assertEqual(respuesta.status_code, 200)
        for estado in ("en_camino", "resuelta"):
            respuesta = self.cliente.patch(f"/api/alertas/{id_alerta}/estado",
                                          json={"contacto_id": id_contacto,
                                                "estado": estado})
            self.assertEqual(respuesta.status_code, 200)
        original = database.listar_alertas()[0]
        for ubicacion, advertencia in [
            ({"latitud": 30, "longitud": 40}, None),
            ({"latitud": 999, "longitud": 40}, "Coordenadas inválidas")
        ]:
            with self.subTest(ubicacion=ubicacion):
                repetida = self.cliente.post("/api/alertas", json={
                    **datos, "ubicacion": ubicacion
                })
                self.assertEqual(repetida.status_code, 200)
                self.assertEqual(repetida.get_json(), {
                    **original, "repetida": True, "advertencia": advertencia
                })
                self.assertEqual(database.listar_alertas(), [original])

    def test_contactos_campos_invalidos(self):
        datos = {"dispositivo": "contactos", "nombre": "Ana",
                 "telefono": "+5491112345678"}
        for campo in datos:
            for valor in (None, True, 123, [], {}, "", "   "):
                with self.subTest(campo=campo, valor=valor):
                    respuesta = self.cliente.post("/api/contactos", json={
                        **datos, campo: valor
                    })
                    self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(database.listar_contactos("contactos"), [])

    def test_contactos_telefono_normalizacion_y_duplicados(self):
        datos = {"dispositivo": " contactos ", "nombre": " Ana ",
                 "telefono": " +5491112345678 "}
        primera = self.cliente.post("/api/contactos", json=datos)
        self.assertEqual(primera.status_code, 201)
        self.assertEqual(primera.get_json(), {
            "id": primera.get_json()["id"], "dispositivo": "contactos",
            "nombre": "Ana", "telefono": "+5491112345678"
        })
        self.assertEqual(self.cliente.post("/api/contactos", json=datos).status_code, 409)
        for telefono in ("12345678", "+012345678", "+1234567",
                         "+1234567890123456", "+54 91112345678", "+abcdefgh"):
            with self.subTest(telefono=telefono):
                respuesta = self.cliente.post("/api/contactos", json={
                    **datos, "telefono": telefono
                })
                self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(database.listar_contactos("contactos"), [primera.get_json()])

    def test_contacto_id_rechaza_booleanos_y_no_enteros_positivos(self):
        for accion in ("atender", "estado"):
            for valor in (True, False, None, 0, -1, 1.0, "1", [], {}):
                with self.subTest(accion=accion, contacto_id=valor):
                    respuesta = self.cliente.patch(f"/api/alertas/1/{accion}",
                                                  json={"contacto_id": valor,
                                                        "estado": "resuelta"})
                    self.assertEqual(respuesta.status_code, 400)
                    self.assertEqual(respuesta.get_json(), {"error": "Contacto obligatorio"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
