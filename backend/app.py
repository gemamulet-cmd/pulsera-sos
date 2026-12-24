import re
from sqlite3 import IntegrityError
from flask import Flask, jsonify, request, render_template, g
from security import instalar_seguridad, dispositivo_permitido
from datetime import datetime, timezone
from database import (
    crear_tabla,
    registrar_alerta,
    listar_alertas,
    crear_tabla_contactos,
    registrar_contacto,
    listar_contactos,
    tomar_alerta,
    actualizar_estado_alerta,
    obtener_alerta
)
app = Flask(__name__)
instalar_seguridad(app)


@app.get("/login")
def login():
    return render_template("login.html")


def pagina_privada(plantilla):
    dispositivos = g.usuario["dispositivos"]
    dispositivo = request.args.get("dispositivo", next(iter(dispositivos)))
    if dispositivo not in dispositivos:
        return jsonify(error="Dispositivo no autorizado"), 403
    return render_template(plantilla, dispositivo=dispositivo,
                           dispositivos=dispositivos,
                           contacto_id=dispositivos[dispositivo])


@app.route("/")
def inicio():
    return pagina_privada("index.html")

@app.route("/api/salud", methods=["GET"])
def verificar_servidor():
    return jsonify({
        "proyecto": "Pulsera SOS",
        "estado": "activo",
        "version": "0.1"
    })


@app.route("/api/alertas", methods=["POST"])
def crear_alerta():
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({"error": "JSON inválido"}), 400

    dispositivo = datos.get("dispositivo")

    if not isinstance(dispositivo, str) or not dispositivo.strip():
        return jsonify({"error": "Dispositivo obligatorio"}), 400

    dispositivo = dispositivo.strip()
    if not dispositivo_permitido(dispositivo):
        return jsonify(error="Dispositivo no autorizado"), 403
    fecha = datetime.now(timezone.utc).isoformat()

    evento_id = datos.get("evento_id")

    if "evento_id" in datos:
        if (
            not isinstance(evento_id, str)
            or not re.fullmatch(
                r"[A-Za-z0-9_-]{1,100}", evento_id
            )
        ):
            return jsonify({
                "error": "Identificador de evento inválido"
            }), 400

    ubicacion = {}
    advertencia = None

    recibida = datos.get("ubicacion")

    if recibida is not None:

        if isinstance(recibida, dict):
            latitud = recibida.get("latitud")
            longitud = recibida.get("longitud")
            precision = recibida.get("precision_m")

            if (
                isinstance(latitud, (int, float))
                and not isinstance(latitud, bool)
                and isinstance(longitud, (int, float))
                and not isinstance(longitud, bool)
                and -90 <= latitud <= 90
                and -180 <= longitud <= 180
            ):
                ubicacion = {
                    "latitud": latitud,
                    "longitud": longitud,
                    "fecha_ubicacion": fecha,
                    "precision_m": (
                        precision
                        if isinstance(precision, (int, float))
                        and not isinstance(precision, bool)
                        and 0 <= precision < float("inf")
                        else None
                    ),
                    "origen_ubicacion": "simulada"
                }

            else:
                advertencia = "Coordenadas inválidas"

        else:
            advertencia = "Formato de ubicación inválido"

    fecha_evento = None
    recibida_fecha = datos.get("fecha_evento")
    if recibida_fecha is not None:
        try:
            # ISO 8601: fecha calendario y hora con zona explícita.
            if not isinstance(recibida_fecha, str) or not re.fullmatch(
                r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"
                r"(?::[0-9]{2}(?:[.,][0-9]+)?)?"
                r"(?:Z|[+-][0-9]{2}:[0-5][0-9])",
                recibida_fecha
            ):
                raise ValueError("Fecha sin formato ISO 8601 con zona")
            fecha_evento = datetime.fromisoformat(recibida_fecha).astimezone(
                timezone.utc
            ).isoformat()
        except (ValueError, OverflowError):
            aviso_fecha = "Fecha de evento inválida: se requiere ISO 8601 con zona horaria"
            advertencia = (
                f"{advertencia}; {aviso_fecha}" if advertencia else aviso_fecha
            )

    alerta, creada = registrar_alerta(
        dispositivo,
        fecha,
        ubicacion,
        evento_id,
        fecha_evento
    )

    respuesta = {
        **alerta,
        "repetida": not creada,
        "advertencia": advertencia
    }

    if g.dispositivo:
        # Un reintento de dispositivo no debe revelar el seguimiento familiar.
        campos = ("id", "dispositivo", "evento_id", "fecha", "fecha_evento",
                  "latitud", "longitud", "precision_m", "fecha_ubicacion",
                  "origen_ubicacion", "repetida", "advertencia")
        respuesta = {campo: respuesta[campo] for campo in campos}

    return jsonify(respuesta), 201 if creada else 200

@app.route("/api/alertas", methods=["GET"])
def obtener_alertas():
    return jsonify(listar_alertas(tuple(g.usuario["dispositivos"])))


def autorizar_seguimiento(id_alerta, id_contacto):
    alerta = obtener_alerta(id_alerta)
    if alerta is None or not dispositivo_permitido(alerta["dispositivo"]):
        return jsonify(error="Alerta no encontrada"), 404
    if g.usuario["dispositivos"][alerta["dispositivo"]] != id_contacto:
        return jsonify(error="Contacto no autorizado para esta sesión"), 403
    return None
@app.route("/api/alertas/<int:id_alerta>/atender",
           methods=["PATCH"])
def atender_alerta(id_alerta):
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({"error": "JSON inválido"}), 400

    id_contacto = datos.get("contacto_id")

    if type(id_contacto) is not int or id_contacto <= 0:
        return jsonify({
            "error": "Contacto obligatorio"
        }), 400

    error_acceso = autorizar_seguimiento(id_alerta, id_contacto)
    if error_acceso is not None:
        return error_acceso

    fecha = datetime.now(timezone.utc).isoformat()

    alerta, error = tomar_alerta(
        id_alerta, id_contacto, fecha
    )

    if error:
        codigos = {
            "Alerta no encontrada": 404,
            "Contacto no autorizado": 403,
            "La alerta ya tiene responsable": 409,
            "Estado no válido": 409
        }

        return jsonify({"error": error}), codigos.get(error, 400)

    return jsonify(alerta), 200
@app.route("/api/alertas/<int:id_alerta>/estado",
           methods=["PATCH"])
def cambiar_estado_alerta(id_alerta):
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({"error": "JSON inválido"}), 400

    id_contacto = datos.get("contacto_id")
    nuevo_estado = datos.get("estado")

    if type(id_contacto) is not int or id_contacto <= 0:
        return jsonify({"error": "Contacto obligatorio"}), 400

    if nuevo_estado not in ("en_camino", "resuelta"):
        return jsonify({"error": "Estado inválido"}), 400

    error_acceso = autorizar_seguimiento(id_alerta, id_contacto)
    if error_acceso is not None:
        return error_acceso

    fecha = datetime.now(timezone.utc).isoformat()

    alerta, error = actualizar_estado_alerta(
        id_alerta,
        id_contacto,
        nuevo_estado,
        fecha
    )

    if error:
        codigos = {
            "Alerta no encontrada": 404,
            "Solo el responsable puede actualizar": 403,
            "Cambio de estado no permitido": 409
        }

        return jsonify({
            "error": error
        }), codigos.get(error, 400)

    return jsonify(alerta), 200
@app.route("/api/contactos", methods=["POST"])
def crear_contacto():
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({"error": "JSON inválido"}), 400

    dispositivo = datos.get("dispositivo")
    nombre = datos.get("nombre")
    telefono = datos.get("telefono")

    if (
        not isinstance(dispositivo, str)
        or not dispositivo.strip()
        or not isinstance(nombre, str)
        or not nombre.strip()
        or not isinstance(telefono, str)
        or not telefono.strip()
    ):
        return jsonify({
            "error": "Todos los campos son obligatorios"
        }), 400

    dispositivo = dispositivo.strip()
    nombre = nombre.strip()
    telefono = telefono.strip()

    if not dispositivo_permitido(dispositivo):
        return jsonify(error="Dispositivo no autorizado"), 403

    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", telefono):
        return jsonify({
            "error": "Formato de teléfono inválido"
        }), 400

    try:
        id_contacto = registrar_contacto(
            dispositivo, nombre, telefono
        )

    except IntegrityError:
        return jsonify({
            "error": "El contacto ya existe"
        }), 409

    return jsonify({
        "id": id_contacto,
        "dispositivo": dispositivo,
        "nombre": nombre,
        "telefono": telefono
    }), 201


@app.route("/api/contactos", methods=["GET"])
def obtener_contactos():
    dispositivo = request.args.get(
        "dispositivo", ""
    ).strip()

    if not dispositivo:
        return jsonify({
            "error": "Dispositivo obligatorio"
        }), 400

    if not dispositivo_permitido(dispositivo):
        return jsonify(error="Dispositivo no autorizado"), 403
    return jsonify(listar_contactos(dispositivo))

@app.route("/contactos")
def contactos():
    return pagina_privada("contactos.html")

@app.route("/panel")
def panel():
    return pagina_privada("panel.html")

if __name__ == "__main__":
    if not app.config["SECURITY_READY"]:
        raise SystemExit("Configurá las variables SOS antes de iniciar el servidor.")
    crear_tabla()
    crear_tabla_contactos()
    app.run(host="127.0.0.1", port=5000)
