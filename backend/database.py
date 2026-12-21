
import sqlite3
from pathlib import Path
from contextlib import closing

DB_PATH = Path(__file__).parent / "pulsera_sos.db"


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
        conexion.commit()


def registrar_alerta(dispositivo, fecha):
    with closing(conectar()) as conexion:
        cursor = conexion.execute("""
            INSERT INTO alertas (dispositivo, fecha, estado)
            VALUES (?, ?, ?)
        """, (dispositivo, fecha, "registrada"))

        conexion.commit()
        return cursor.lastrowid


def listar_alertas():
    with closing(conectar()) as conexion:
        cursor = conexion.execute("""
            SELECT * FROM alertas ORDER BY id DESC
        """)

        return [dict(fila) for fila in cursor.fetchall()]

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