import json
import time
import os
from uuid import uuid4
from datetime import datetime, timezone
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError
from cola import (
    crear_cola,
    guardar_pendiente,
    listar_pendientes,
    eliminar_pendiente,
    marcar_rechazada,
    listar_rechazadas
)

API_URL = os.environ.get("SOS_API_URL", "http://127.0.0.1:5000/api/alertas")
DISPOSITIVO = os.environ.get("SOS_DEVICE_ID", "pulsera-demo-001")


class SinRedirecciones(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Nunca reenviar una credencial a otro destino.
        return None


urlopen = build_opener(SinRedirecciones()).open


def enviar_alerta(datos):
    token = os.environ.get("SOS_DEVICE_TOKEN", "")
    destino = urlsplit(API_URL)
    local = destino.hostname in ("127.0.0.1", "localhost", "::1")
    if (not token or destino.username or destino.password or destino.query or destino.fragment
            or destino.scheme not in ("http", "https")
            or (destino.scheme != "https" and not (
                local and os.environ.get("SOS_ENV") == "development"))):
        print("Configuración de autenticación o transporte inválida. Pendiente conservado.")
        return "autenticacion"
    solicitud = Request(
        API_URL,
        data=json.dumps(datos).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Device-ID": DISPOSITIVO,
                 "Authorization": "Bearer " + token},
        method="POST"
    )

    try:
        with urlopen(solicitud, timeout=10) as respuesta:
            resultado = json.loads(respuesta.read())

            if (
                respuesta.status not in (200, 201)
                or not isinstance(resultado, dict)
                or resultado.get("evento_id") != datos["evento_id"]
                or resultado.get("dispositivo") != datos["dispositivo"]
                or type(resultado.get("id")) is not int
                or resultado["id"] <= 0
            ):
                print("Confirmación inválida.")
                return "pendiente"

            print("Alerta confirmada por el servidor.")
            print("ID de alerta:", resultado["id"])
            print("Repetida:", resultado.get("repetida"))

            return "confirmada"

    except HTTPError as error:
        codigo = error.code
        error.close()

        print("Error del servidor:", codigo)

        if codigo in (401, 403):
            return "autenticacion"

        if 400 <= codigo < 500 and codigo not in (408, 429):
            return "rechazada"
    except (URLError, OSError, ValueError):
        print("No se pudo confirmar el envío.")

    return "pendiente"


def activar_sos():
    evento_id = str(uuid4())

    datos = {
        "dispositivo": DISPOSITIVO,
        "evento_id": evento_id,
        "fecha_evento": datetime.now(timezone.utc).isoformat(),
        "ubicacion": {
            "latitud": -31.54,
            "longitud": -68.53,
            "precision_m": 15
        }
    }

    print("\n[PULSERA] Botón SOS presionado.")
    print("[BLUETOOTH SIMULADO] Señal recibida.")
    print("Evento:", evento_id)

    guardar_pendiente(datos)
    print("Alerta guardada localmente.")


def procesar_cola():
    for intento in range(3):
        pendientes = listar_pendientes()

        if not pendientes:
            print("No quedan alertas pendientes.")
            break

        print("\nAlertas pendientes:", len(pendientes))

        for datos in pendientes:
            resultado = enviar_alerta(datos)

            if resultado == "autenticacion":
                print("Envío detenido. Corregí las credenciales y ejecutá nuevamente; pendientes conservados.")
                return

            if resultado == "confirmada":
                eliminar_pendiente(datos["evento_id"])

            elif resultado == "rechazada":
                marcar_rechazada(datos["evento_id"])
                print("Alerta rechazada. Requiere revisión.")
                print("Evento:", datos["evento_id"])

        if listar_pendientes() and intento < 2:
            print("Reintentando en 5 segundos...")
            time.sleep(5)

    if listar_pendientes():
        print("Límite de reintentos alcanzado. Pendientes conservados para la próxima ejecución.")

    rechazadas = listar_rechazadas()

    if rechazadas:
        print("Alertas que requieren revisión:", len(rechazadas))

if __name__ == "__main__":
    try:
        crear_cola()

        print("=== SIMULADOR PULSERA SOS ===")
        print("Modo demostración")

        if not listar_pendientes():
            input("Presioná ENTER para activar SOS...")
            activar_sos()

        procesar_cola()

    except KeyboardInterrupt:
        print("\nSimulador detenido.")
        print("Las alertas guardadas y no confirmadas se conservan.")
