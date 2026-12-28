import csv
import sqlite3
from datetime import datetime

from wrapup.core.paths import app_data_path
from wrapup.core.catalog import separar_tamano

class WrapUpDB:
    """Maneja la base de datos local SQLite (comandas, encargados y configuración persistente)."""

    def __init__(self, db_name="wrapup_db.sqlite"):
        self.db_path = app_data_path(db_name)
        self.init_db()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def init_db(self):
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS encargados (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT UNIQUE NOT NULL,
                    activo INTEGER NOT NULL DEFAULT 1
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS comandas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fecha_hora TEXT NOT NULL,
                    encargado TEXT,
                    cliente TEXT,
                    plataforma TEXT DEFAULT 'WhatsApp',
                    nro_pedido TEXT,
                    total_items TEXT,
                    detalle_items TEXT,
                    total_monto TEXT,
                    texto_original TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS productos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT UNIQUE NOT NULL,
                    abreviatura TEXT UNIQUE NOT NULL,
                    color TEXT NOT NULL DEFAULT '#607D8B',
                    activo INTEGER NOT NULL DEFAULT 1
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS comanda_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    comanda_id INTEGER NOT NULL,
                    producto_id INTEGER,
                    cantidad INTEGER NOT NULL DEFAULT 1,
                    nombre_producto TEXT NOT NULL,
                    abreviatura TEXT,
                    tamano TEXT,
                    FOREIGN KEY (comanda_id) REFERENCES comandas(id)
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS configuracion (
                    clave TEXT PRIMARY KEY,
                    valor TEXT NOT NULL
                )
            """)

            # Migraciones suaves para bases existentes
            cols_enc = [r[1] for r in cursor.execute("PRAGMA table_info(encargados)").fetchall()]
            if "activo" not in cols_enc:
                cursor.execute("ALTER TABLE encargados ADD COLUMN activo INTEGER NOT NULL DEFAULT 1")

            cols_com = [r[1] for r in cursor.execute("PRAGMA table_info(comandas)").fetchall()]
            if "plataforma" not in cols_com:
                cursor.execute("ALTER TABLE comandas ADD COLUMN plataforma TEXT DEFAULT 'WhatsApp'")
            if "nro_pedido" not in cols_com:
                cursor.execute("ALTER TABLE comandas ADD COLUMN nro_pedido TEXT")

            productos_iniciales = [
                ("Carne Suave", "CS", "#B71C1C"),
                ("Carne Picante", "CP", "#D32F2F"),
                ("Pollo Suave", "PS", "#F9A825"),
                ("Pollo Mostaza", "PM", "#FBC02D"),
                ("Soja", "S", "#1A1A1A"),
                ("Cerdo BBQ", "CB", "#FB8C00"),
                ("Tofu", "T", "#42A5F5"),
                ("Vegetales", "V", "#2E7D32"),
                ("Fresh Vegetariano", "FV", "#66BB6A"),
                ("Fresh Vegano", "FG", "#43A047"),
                ("Fresh Original Pollo", "FP", "#8E24AA"),
            ]
            cursor.executemany(
                "INSERT OR IGNORE INTO productos (nombre, abreviatura, color, activo) VALUES (?, ?, ?, 1)",
                productos_iniciales
            )
            cursor.execute("""
                UPDATE productos
                SET abreviatura = 'FP'
                WHERE nombre = 'Fresh Original Pollo' AND abreviatura = 'FOP'
            """)

            # Encargados iniciales si la tabla está vacía
            cursor.execute("SELECT COUNT(*) FROM encargados")
            if cursor.fetchone()[0] == 0:
                iniciales = ["Facundo", "Leandro", "Lidia", "Ezequiel"]
                cursor.executemany(
                    "INSERT OR IGNORE INTO encargados (nombre, activo) VALUES (?, 1)",
                    [(n,) for n in iniciales]
                )

            # Configuración por defecto
            cursor.execute(
                "INSERT OR IGNORE INTO configuracion (clave, valor) VALUES (?, ?)",
                ("ip_impresora", "192.168.100.126")
            )
            cursor.execute(
                "INSERT OR IGNORE INTO configuracion (clave, valor) VALUES (?, ?)",
                ("encargado_actual", "Ezequiel")
            )
            cursor.execute(
                "INSERT OR IGNORE INTO configuracion (clave, valor) VALUES (?, ?)",
                ("conectar_impresora", "1")
            )
            conn.commit()

    def get_config(self, clave, default=""):
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT valor FROM configuracion WHERE clave = ?", (clave,))
            row = cursor.fetchone()
            return row[0] if row else default

    def set_config(self, clave, valor):
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO configuracion (clave, valor) VALUES (?, ?)
                ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor
            """, (clave, str(valor).strip()))
            conn.commit()

    def listar_encargados(self):
        """Solo devuelve encargados activos (activo = 1)."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT nombre FROM encargados WHERE activo = 1 ORDER BY nombre ASC")
            return [row[0] for row in cursor.fetchall()]

    def agregar_encargado(self, nombre):
        """Agrega un encargado nuevo o reactiva uno dado de baja."""
        nombre = nombre.strip()
        if not nombre:
            return False, "El nombre no puede estar vacío."
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, activo FROM encargados WHERE LOWER(nombre) = LOWER(?)", (nombre,))
            row = cursor.fetchone()
            if row:
                if row[1] == 1:
                    return False, "Ese encargado ya existe y está activo."
                cursor.execute("UPDATE encargados SET activo = 1, nombre = ? WHERE id = ?", (nombre, row[0]))
                conn.commit()
                return True, f"Se reactivó a '{nombre}'."
            cursor.execute("INSERT INTO encargados (nombre, activo) VALUES (?, 1)", (nombre,))
            conn.commit()
            return True, f"Se agregó a '{nombre}'."

    def dar_de_baja_encargado(self, nombre):
        """Baja lógica (activo = 0) para mantener trazabilidad en el historial."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE encargados SET activo = 0 WHERE nombre = ?", (nombre,))
            conn.commit()
            return cursor.rowcount > 0

    def guardar_comanda(self, encargado, cliente, plataforma, pedido, texto_original, nro_pedido=""):
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if pedido:
            total_items = pedido.get("total_items") or ""
            total_monto = pedido.get("total_monto") or ""
            detalle_items = " | ".join(
                f"{cant}x {nombre}" + (f" ({precio})" if precio else "")
                for cant, nombre, precio in pedido.get("items", [])
            )
        else:
            total_items = ""
            total_monto = ""
            detalle_items = " | ".join(l.strip() for l in texto_original.split('\n') if l.strip())

        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO comandas
                (fecha_hora, encargado, cliente, plataforma, nro_pedido, total_items, detalle_items, total_monto, texto_original)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (ahora, encargado, cliente, plataforma, nro_pedido.strip(), total_items, detalle_items, total_monto, texto_original))
            comanda_id = cursor.lastrowid

            if pedido:
                for cant, nombre, _precio in pedido.get("items", []):
                    nombre_base, tamano = separar_tamano(nombre)
                    cursor.execute(
                        """
                        SELECT id, abreviatura FROM productos
                        WHERE activo = 1 AND (nombre = ? OR abreviatura = ?)
                        """,
                        (nombre_base, nombre_base)
                    )
                    producto = cursor.fetchone()
                    cursor.execute("""
                        INSERT INTO comanda_items
                        (comanda_id, producto_id, cantidad, nombre_producto, abreviatura, tamano)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        comanda_id,
                        producto[0] if producto else None,
                        int(cant),
                        nombre_base,
                        producto[1] if producto else "",
                        tamano
                    ))
            conn.commit()

    def obtener_comandas_rango(self, desde_str, hasta_str):
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, fecha_hora, encargado, cliente, plataforma, nro_pedido,
                       total_items, detalle_items, total_monto, texto_original
                FROM comandas
                WHERE fecha_hora >= ? AND fecha_hora < ?
                ORDER BY id DESC
            """, (desde_str, hasta_str))
            return cursor.fetchall()

    def eliminar_comanda(self, comanda_id):
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM comanda_items WHERE comanda_id = ?", (comanda_id,))
            cursor.execute("DELETE FROM comandas WHERE id = ?", (comanda_id,))
            return cursor.rowcount > 0

    def listar_productos(self, incluir_inactivos=False):
        with self._connect() as conn:
            cursor = conn.cursor()
            filtro_activos = "" if incluir_inactivos else "WHERE activo = 1"
            cursor.execute(
                f"""
                SELECT id, nombre, abreviatura, color
                FROM productos
                {filtro_activos}
                ORDER BY nombre ASC
                """
            )
            return cursor.fetchall()

    def agregar_producto(self, nombre, abreviatura, color="#607D8B"):
        nombre = nombre.strip()
        abreviatura = abreviatura.strip().upper().replace(".", "")
        if not nombre or not abreviatura:
            return False, "El nombre y la abreviatura son obligatorios."
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO productos (nombre, abreviatura, color, activo)
                VALUES (?, ?, ?, 1)
                ON CONFLICT(nombre) DO UPDATE SET
                    abreviatura = excluded.abreviatura,
                    color = excluded.color,
                    activo = 1
            """, (nombre, abreviatura, color))
            conn.commit()
        return True, f"Se registró '{nombre}' ({abreviatura})."

    def editar_producto(self, producto_id, nombre, abreviatura, color):
        nombre = nombre.strip()
        abreviatura = abreviatura.strip().upper().replace(".", "")
        if not nombre or not abreviatura:
            return False, "El nombre y la abreviatura son obligatorios."
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE productos
                SET nombre = ?, abreviatura = ?, color = ?
                WHERE id = ? AND activo = 1
            """, (nombre, abreviatura, color, producto_id))
            if cursor.rowcount == 0:
                return False, "El producto ya no está disponible en el catálogo."
        return True, f"Se actualizaron los datos de '{nombre}'."

    def eliminar_producto(self, producto_id):
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE productos SET activo = 0 WHERE id = ? AND activo = 1",
                (producto_id,)
            )
            return cursor.rowcount > 0

    def obtener_ventas_productos(self, desde_str, hasta_str):
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT ci.nombre_producto, ci.abreviatura, SUM(ci.cantidad)
                FROM comanda_items ci
                JOIN comandas c ON c.id = ci.comanda_id
                WHERE c.fecha_hora >= ? AND c.fecha_hora < ?
                GROUP BY ci.nombre_producto, ci.abreviatura
                ORDER BY SUM(ci.cantidad) DESC, ci.nombre_producto ASC
            """, (desde_str, hasta_str))
            return cursor.fetchall()

    def exportar_csv(self, ruta_archivo, filas=None):
        if filas is None:
            filas = self.obtener_comandas_rango("1970-01-01 00:00:00", "2999-12-31 23:59:59")
        with open(ruta_archivo, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["ID", "Fecha y Hora", "Encargado", "Cliente", "Plataforma", "Nro. Pedido", "Cant. Items", "Detalle Pedido", "Total"])
            for fila in filas:
                writer.writerow([
                    fila[0], fila[1], fila[2], fila[3], fila[4], fila[5],
                    fila[6], fila[7], fila[8]
                ])
        return len(filas)
