
from flask import Flask, jsonify, request, render_template
from datetime import datetime, timezone
from database import crear_tabla, registrar_alerta, listar_alertas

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


if __name__ == "__main__":
    crear_tabla()
    app.run(host="127.0.0.1", port=5000)
