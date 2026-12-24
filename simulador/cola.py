import sqlite3
import os
import json
from pathlib import Path
from contextlib import closing

DB_PATH = Path(os.environ.get("SOS_QUEUE_DB_PATH", str(Path(__file__).parent / "pendientes.db")))


def crear_cola():
    with closing(sqlite3.connect(DB_PATH)) as conexion:
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS pendientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                evento_id TEXT NOT NULL UNIQUE,
                datos TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'pendiente'
            )
        """)

        columnas = {
            fila[1]
            for fila in conexion.execute(
                "PRAGMA table_info(pendientes)"
            )
        }

        if "estado" not in columnas:
            conexion.execute("""
                ALTER TABLE pendientes
                ADD COLUMN estado TEXT NOT NULL
                DEFAULT 'pendiente'
            """)

        conexion.commit()


def guardar_pendiente(datos):
    with closing(sqlite3.connect(DB_PATH)) as conexion:
        conexion.execute("""
            INSERT INTO pendientes (evento_id, datos)
            VALUES (?, ?)
        """, (
            datos["evento_id"],
            json.dumps(datos)
        ))
        conexion.commit()


def listar_pendientes():
    with closing(sqlite3.connect(DB_PATH)) as conexion:
        filas = conexion.execute("""
            SELECT datos FROM pendientes
            WHERE estado = 'pendiente'
            ORDER BY id
        """).fetchall()

        return [json.loads(fila[0]) for fila in filas]


def marcar_rechazada(evento_id):
    with closing(sqlite3.connect(DB_PATH)) as conexion:
        conexion.execute("""
            UPDATE pendientes
            SET estado = 'rechazada'
            WHERE evento_id = ?
        """, (evento_id,))
        conexion.commit()


def listar_rechazadas():
    with closing(sqlite3.connect(DB_PATH)) as conexion:
        filas = conexion.execute("""
            SELECT datos FROM pendientes
            WHERE estado = 'rechazada'
            ORDER BY id
        """).fetchall()

        return [json.loads(fila[0]) for fila in filas]


def eliminar_pendiente(evento_id):
    with closing(sqlite3.connect(DB_PATH)) as conexion:
        conexion.execute("""
            DELETE FROM pendientes
            WHERE evento_id = ?
        """, (evento_id,))
        conexion.commit()
