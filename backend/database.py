
import sqlite3
import os
from pathlib import Path
from contextlib import closing

DB_PATH = Path(os.environ.get("SOS_DB_PATH", str(Path(__file__).parent / "pulsera_sos.db")))


def conectar():
    conexion = sqlite3.connect(DB_PATH)
    conexion.row_factory = sqlite3.Row
    return conexion


def crear_tabla():
    with closing(conectar()) as conexion:
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS alertas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dispositivo TEXT NOT NULL,
                fecha TEXT NOT NULL,
                estado TEXT NOT NULL
            )
        """)

        columnas = {
            "latitud": "REAL",
            "longitud": "REAL",
            "fecha_ubicacion": "TEXT",
            "precision_m": "REAL",
            "origen_ubicacion": "TEXT",
            "responsable_id": "INTEGER",
            "responsable_nombre": "TEXT",
            "fecha_atencion": "TEXT",
            "fecha_en_camino": "TEXT",
            "fecha_resolucion": "TEXT",
            "evento_id": "TEXT",
            "fecha_evento": "TEXT"
        }

        existentes = {
            fila["name"]
            for fila in conexion.execute(
                "PRAGMA table_info(alertas)"
            )
        }

        for nombre, tipo in columnas.items():
            if nombre not in existentes:
                conexion.execute(
                    f"ALTER TABLE alertas "
                    f"ADD COLUMN {nombre} {tipo}"
                )
        conexion.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_alerta_evento
            ON alertas (dispositivo, evento_id)
        """)
        conexion.commit()


def registrar_alerta(dispositivo, fecha, ubicacion=None,
                     evento_id=None, fecha_evento=None):

    ubicacion = ubicacion or {}

    with closing(conectar()) as conexion:
        with conexion:
            conexion.execute("BEGIN IMMEDIATE")

            if evento_id is not None:
                existente = conexion.execute("""
                    SELECT * FROM alertas
                    WHERE dispositivo = ? AND evento_id = ?
                """, (dispositivo, evento_id)).fetchone()

                if existente is not None:
                    return dict(existente), False

            cursor = conexion.execute("""
                INSERT INTO alertas (
                    dispositivo,
                    fecha,
                    estado,
                    latitud,
                    longitud,
                    fecha_ubicacion,
                    precision_m,
                    origen_ubicacion,
                    evento_id,
                    fecha_evento
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                dispositivo,
                fecha,
                "registrada",
                ubicacion.get("latitud"),
                ubicacion.get("longitud"),
                ubicacion.get("fecha_ubicacion"),
                ubicacion.get("precision_m"),
                ubicacion.get("origen_ubicacion"),
                evento_id,
                fecha_evento
            ))

            alerta = conexion.execute("""
                SELECT * FROM alertas
                WHERE id = ?
            """, (cursor.lastrowid,)).fetchone()

            return dict(alerta), True

def listar_alertas(dispositivos=None):
    with closing(conectar()) as conexion:
        if dispositivos is None:
            cursor = conexion.execute("SELECT * FROM alertas ORDER BY id DESC")
        else:
            marcas = ",".join("?" for _ in dispositivos)
            cursor = conexion.execute(
                f"SELECT * FROM alertas WHERE dispositivo IN ({marcas}) ORDER BY id DESC",
                tuple(dispositivos),
            )

        return [dict(fila) for fila in cursor.fetchall()]


def obtener_alerta(id_alerta):
    with closing(conectar()) as conexion:
        fila = conexion.execute("SELECT * FROM alertas WHERE id = ?", (id_alerta,)).fetchone()
        return dict(fila) if fila else None

def crear_tabla_contactos():
    with closing(conectar()) as conexion:
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS contactos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dispositivo TEXT NOT NULL,
                nombre TEXT NOT NULL,
                telefono TEXT NOT NULL,
                UNIQUE(dispositivo, telefono)
            )
        """)
        conexion.commit()


def registrar_contacto(dispositivo, nombre, telefono):
    with closing(conectar()) as conexion:
        cursor = conexion.execute("""
            INSERT INTO contactos
            (dispositivo, nombre, telefono)
            VALUES (?, ?, ?)
        """, (dispositivo, nombre, telefono))

        conexion.commit()
        return cursor.lastrowid


def listar_contactos(dispositivo):
    with closing(conectar()) as conexion:
        cursor = conexion.execute("""
            SELECT * FROM contactos
            WHERE dispositivo = ?
            ORDER BY nombre
        """, (dispositivo,))

        return [dict(fila) for fila in cursor.fetchall()]

def tomar_alerta(id_alerta, id_contacto, fecha):
    with closing(conectar()) as conexion:
        with conexion:
            conexion.execute("BEGIN IMMEDIATE")

            alerta = conexion.execute("""
                SELECT * FROM alertas
                WHERE id = ?
            """, (id_alerta,)).fetchone()

            if alerta is None:
                return None, "Alerta no encontrada"

            contacto = conexion.execute("""
                SELECT * FROM contactos
                WHERE id = ? AND dispositivo = ?
            """, (
                id_contacto,
                alerta["dispositivo"]
            )).fetchone()

            if contacto is None:
                return None, "Contacto no autorizado"

            if alerta["responsable_id"] is not None:
                if alerta["responsable_id"] == id_contacto:
                    return dict(alerta), None

                return None, "La alerta ya tiene responsable"

            if alerta["estado"] != "registrada":
                return None, "Estado no válido"

            conexion.execute("""
                UPDATE alertas
                SET estado = ?,
                    responsable_id = ?,
                    responsable_nombre = ?,
                    fecha_atencion = ?
                WHERE id = ?
            """, (
                "en_atencion",
                id_contacto,
                contacto["nombre"],
                fecha,
                id_alerta
            ))

            resultado = conexion.execute("""
                SELECT * FROM alertas
                WHERE id = ?
            """, (id_alerta,)).fetchone()

            return dict(resultado), None  

def actualizar_estado_alerta(
    id_alerta, id_contacto, nuevo_estado, fecha
):
    with closing(conectar()) as conexion:
        with conexion:
            conexion.execute("BEGIN IMMEDIATE")

            alerta = conexion.execute("""
                SELECT * FROM alertas
                WHERE id = ?
            """, (id_alerta,)).fetchone()

            if alerta is None:
                return None, "Alerta no encontrada"

            if alerta["responsable_id"] != id_contacto:
                return None, "Solo el responsable puede actualizar"

            transiciones = {
                "en_atencion": ["en_camino", "resuelta"],
                "en_camino": ["resuelta"],
                "resuelta": []
            }

            if alerta["estado"] == nuevo_estado:
                return dict(alerta), None

            permitidos = transiciones.get(
                alerta["estado"], []
            )

            if nuevo_estado not in permitidos:
                return None, "Cambio de estado no permitido"

            if nuevo_estado == "en_camino":
                conexion.execute("""
                    UPDATE alertas
                    SET estado = ?, fecha_en_camino = ?
                    WHERE id = ?
                """, (nuevo_estado, fecha, id_alerta))

            elif nuevo_estado == "resuelta":
                conexion.execute("""
                    UPDATE alertas
                    SET estado = ?, fecha_resolucion = ?
                    WHERE id = ?
                """, (nuevo_estado, fecha, id_alerta))

            resultado = conexion.execute("""
                SELECT * FROM alertas
                WHERE id = ?
            """, (id_alerta,)).fetchone()

            return dict(resultado), None
