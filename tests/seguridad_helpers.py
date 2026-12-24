"""Credenciales exclusivamente ficticias; login real para todas las regresiones."""
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

from werkzeug.security import generate_password_hash
from security import configurar_seguridad

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "simulador"))
import pulsera

PASSWORD = "password-ficticio-solo-pruebas"
DEVICE = "pulsera-demo-001"
TOKEN = "token-ficticio-pulsera-demo-001-solo-pruebas"
DISPOSITIVOS = (DEVICE, "otra-pulsera", "validaciones", "limites", "precision",
                "formato", "seguimiento", "contactos")
HASH_PASSWORD = generate_password_hash(PASSWORD)
HASHES = {d: generate_password_hash(
    TOKEN if d == DEVICE else "token-ficticio-" + d + "-solo-pruebas"
) for d in DISPOSITIVOS}


def configurar(test, app):
    for parche in (
        patch.dict(os.environ, {
            "SOS_ENV": "development", "SOS_SECRET_KEY": "secreto-ficticio-solo-pruebas-1234567890",
            "SOS_USERS_JSON": json.dumps({
                "familia": {"password_hash": HASH_PASSWORD,
                            "dispositivos": {d: 1 for d in DISPOSITIVOS if d != "otra-pulsera"}},
                "otra": {"password_hash": HASH_PASSWORD, "dispositivos": {"otra-pulsera": 2}},
            }),
            "SOS_DEVICES_JSON": json.dumps(HASHES),
            "SOS_SESSION_SECONDS": "1800", "SOS_DEVICE_TOKEN": TOKEN,
        }),
        patch.dict(app.config), patch.dict(app.extensions),
        patch.object(pulsera, "DISPOSITIVO", DEVICE),
        patch.object(pulsera, "API_URL", "http://127.0.0.1:5000/api/alertas"),
    ):
        parche.start()
        test.addCleanup(parche.stop)
    configurar_seguridad(app)
    test.assertTrue(app.config["SECURITY_READY"])


def cliente_autenticado(app, usuario="familia"):
    cliente = app.test_client()
    csrf = cliente.get("/api/sesion").get_json()["csrf"]
    respuesta = cliente.post("/api/login", json={"usuario": usuario, "password": PASSWORD},
                             headers={"X-CSRF-Token": csrf})
    assert respuesta.status_code == 200
    csrf = cliente.get("/api/sesion").get_json()["csrf"]
    cliente.environ_base["HTTP_X_CSRF_TOKEN"] = csrf
    return cliente


def autenticar_navegador(contexto, url):
    csrf = contexto.request.get(url + "/api/sesion").json()["csrf"]
    respuesta = contexto.request.post(url + "/api/login",
                                      data={"usuario": "familia", "password": PASSWORD},
                                      headers={"X-CSRF-Token": csrf})
    assert respuesta.status == 200
