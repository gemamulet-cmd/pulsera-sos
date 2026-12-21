import re
from sqlite3 import IntegrityError
from flask import Flask, jsonify, request, render_template
from datetime import datetime, timezone
from database import (
    crear_tabla,
    registrar_alerta,
    listar_alertas,
    crear_tabla_contactos,
    registrar_contacto,
    listar_contactos
)

app = Flask(__name__)
@app.route("/")
def inicio():
    return render_template("index.html")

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
    fecha = datetime.now(timezone.utc).isoformat()

    id_alerta = registrar_alerta(dispositivo, fecha)

    return jsonify({
        "id": id_alerta,
        "dispositivo": dispositivo,
        "fecha": fecha,
        "estado": "registrada"
    }), 201


@app.route("/api/alertas", methods=["GET"])
def obtener_alertas():
    return jsonify(listar_alertas())

@app.route("/api/contactos", methods=["POST"])
def crear_contacto():
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({"error": "JSON inválido"}), 400

    dispositivo = datos.get("dispositivo")
    nombre = datos.get("nombre")
    telefono = datos.get("telefono")

    if not all(
        isinstance(valor, str) and valor.strip()
        for valor in (dispositivo, nombre, telefono)
    ):
        return jsonify({
            "error": "Todos los campos son obligatorios"
        }), 400

    dispositivo = dispositivo.strip()
    nombre = nombre.strip()
    telefono = telefono.strip()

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

    return jsonify(listar_contactos(dispositivo))

@app.route("/contactos")
def contactos():
    return render_template("contactos.html")

@app.route("/panel")
def panel():
    return render_template("panel.html")

if __name__ == "__main__":
    crear_tabla()
    crear_tabla_contactos()
    app.run(host="127.0.0.1", port=5000)