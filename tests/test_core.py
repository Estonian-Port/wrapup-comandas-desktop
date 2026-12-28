import tempfile
import sqlite3
import unittest
from pathlib import Path

from wrapup.core.parser import parsear_pedido_wpp
from wrapup.core.paths import resource_path
from wrapup.core.text import formatear_ars, limpiar_ascii, parsear_monto_float
from wrapup.database.repository import WrapUpDB
from wrapup.printer.ticket import nombre_para_ticket


class TextUtilitiesTests(unittest.TestCase):
    def test_parsear_monto_float_admite_formatos_argentinos(self):
        self.assertEqual(parsear_monto_float("$19.800"), 19800.0)
        self.assertEqual(parsear_monto_float("ARS 60,600.00"), 60600.0)

    def test_formatear_ars_agrega_separador_de_miles(self):
        self.assertEqual(formatear_ars(19800), "$19.800")

    def test_limpiar_ascii_elimina_tildes_y_simbolos(self):
        self.assertEqual(limpiar_ascii("Café • pedido"), "Cafe  pedido")


class ResourcePathTests(unittest.TestCase):
    def test_resuelve_recursos_desde_el_proyecto(self):
        arrow_path = Path(resource_path("arrow_down.svg"))

        self.assertEqual(arrow_path, Path(__file__).resolve().parents[1] / "arrow_down.svg")
        self.assertTrue(arrow_path.is_file())


class PedidoParserTests(unittest.TestCase):
    def test_parsea_pedido_manual(self):
        pedido = parsear_pedido_wpp("2 x Empanada\n$1000\n")

        self.assertIsNotNone(pedido)
        self.assertEqual(pedido["items"], [("2", "Empanada", "$1.000")])
        self.assertEqual(pedido["total_items"], "2")
        self.assertEqual(pedido["total_monto"], "$2.000")

    def test_devuelve_none_si_no_hay_items(self):
        self.assertIsNone(parsear_pedido_wpp("Solo escribo texto"))

    def test_parsea_abreviaturas_de_planilla(self):
        pedido = parsear_pedido_wpp("3.CP XL\n1 CS ME\n1 V ME")

        self.assertIsNotNone(pedido)
        nombres = [nombre for _cantidad, nombre, _precio in pedido["items"]]
        self.assertEqual(
            nombres,
            ["Carne Picante XL", "Carne Suave ME", "Vegetales ME"],
        )

    def test_parsea_abreviatura_actualizada_fp(self):
        pedido = parsear_pedido_wpp("1 x FV ME\n1 x FG XL\n1 x FP ME")

        self.assertEqual(
            [nombre for _cantidad, nombre, _precio in pedido["items"]],
            ["Fresh Vegetariano ME", "Fresh Vegano XL", "Fresh Original Pollo ME"],
        )

    def test_asocia_precio_en_linea_siguiente_a_abreviatura(self):
        pedido = parsear_pedido_wpp(
            "1 x CS ME\n$4.800\n"
            "1 x S XL\n$5.000\n"
            "1 x V ME\n$4.000\n"
            "1 x FG ME\n$4.000"
        )

        self.assertIsNotNone(pedido)
        self.assertEqual(
            pedido["items"],
            [
                ("1", "Carne Suave ME", "$4.800"),
                ("1", "Soja XL", "$5.000"),
                ("1", "Vegetales ME", "$4.000"),
                ("1", "Fresh Vegano ME", "$4.000"),
            ],
        )
        self.assertEqual(pedido["total_monto"], "$17.800")

    def test_parsea_precio_en_misma_linea_que_abreviatura(self):
        pedido = parsear_pedido_wpp(
            "1 x CS ME $4.800\n"
            "1 x S XL $5.000\n"
            "1 x V ME $4.000\n"
            "1 x FG ME $4.000"
        )

        self.assertIsNotNone(pedido)
        self.assertEqual(
            pedido["items"],
            [
                ("1", "Carne Suave ME", "$4.800"),
                ("1", "Soja XL", "$5.000"),
                ("1", "Vegetales ME", "$4.000"),
                ("1", "Fresh Vegano ME", "$4.000"),
            ],
        )
        self.assertEqual(pedido["total_monto"], "$17.800")


class ComandaDeletionTests(unittest.TestCase):
    def test_eliminar_comanda_tambien_elimina_items_de_venta(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db = WrapUpDB(str(Path(temp_dir) / "test.sqlite"))
            db.guardar_comanda(
                "Lidia",
                "Ana",
                "WhatsApp",
                {
                    "total_items": "1",
                    "total_monto": "$4.500",
                    "items": [("1", "Carne Suave", "$4.500")],
                },
                "1 x Carne Suave",
            )
            filas = db.obtener_comandas_rango(
                "1970-01-01 00:00:00",
                "2999-12-31 23:59:59",
            )
            comanda_id = filas[0][0]

            self.assertTrue(db.eliminar_comanda(comanda_id))
            self.assertEqual(
                db.obtener_comandas_rango("1970-01-01 00:00:00", "2999-12-31 23:59:59"),
                [],
            )
            self.assertEqual(
                db.obtener_ventas_productos("1970-01-01 00:00:00", "2999-12-31 23:59:59"),
                [],
            )
            self.assertFalse(db.eliminar_comanda(comanda_id))


class ProductSizeTests(unittest.TestCase):
    def test_guarda_tamano_separado_del_producto(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db = WrapUpDB(str(Path(temp_dir) / "test.sqlite"))
            pedido = parsear_pedido_wpp("1 x CS XL\n$4.800")
            db.guardar_comanda("Lidia", "Ana", "WhatsApp", pedido, "1 x CS XL")

            with db._connect() as conn:
                producto, tamano = conn.execute(
                    "SELECT nombre_producto, tamano FROM comanda_items"
                ).fetchone()

            self.assertEqual((producto, tamano), ("Carne Suave", "XL"))


class ProductCatalogMigrationTests(unittest.TestCase):
    def test_actualiza_abreviatura_fop_existente_a_fp(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "legacy.sqlite"
            with sqlite3.connect(db_path) as conn:
                conn.execute("""
                    CREATE TABLE productos (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        nombre TEXT UNIQUE NOT NULL,
                        abreviatura TEXT UNIQUE NOT NULL,
                        color TEXT NOT NULL DEFAULT '#607D8B',
                        activo INTEGER NOT NULL DEFAULT 1
                    )
                """)
                conn.execute(
                    "INSERT INTO productos (nombre, abreviatura, color) VALUES (?, ?, ?)",
                    ("Fresh Original Pollo", "FOP", "#8E24AA"),
                )

            db = WrapUpDB(str(db_path))
            producto = next(
                item for item in db.listar_productos()
                if item[1] == "Fresh Original Pollo"
            )
            self.assertEqual(producto[2], "FP")

    def test_edita_y_elimina_producto_sin_borrar_ventas_guardadas(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db = WrapUpDB(str(Path(temp_dir) / "products.sqlite"))
            product_id = next(
                item[0] for item in db.listar_productos()
                if item[1] == "Carne Suave"
            )
            db.guardar_comanda(
                "Lidia",
                "Ana",
                "WhatsApp",
                {
                    "total_items": "1",
                    "total_monto": "$4.500",
                    "items": [("1", "Carne Suave", "$4.500")],
                },
                "1 x Carne Suave",
            )

            self.assertTrue(db.editar_producto(product_id, "Carne", "C", "#123456")[0])
            catalogo_parser = [
                (nombre, abreviatura, color)
                for _, nombre, abreviatura, color in db.listar_productos()
            ]
            pedido_editado = parsear_pedido_wpp("2 x C ME", catalogo_parser)
            self.assertEqual(pedido_editado["items"], [("2", "Carne ME", "")])
            self.assertTrue(db.eliminar_producto(product_id))
            self.assertFalse(any(row[0] == product_id for row in db.listar_productos()))
            self.assertEqual(
                db.obtener_ventas_productos("1970-01-01 00:00:00", "2999-12-31 23:59:59"),
                [("Carne Suave", "CS", 1)],
            )


class TicketLabelTests(unittest.TestCase):
    def test_quita_wrap_de_solo_al_inicio_del_nombre(self):
        self.assertEqual(nombre_para_ticket("Wrap de Pollo"), "Pollo")
        self.assertEqual(nombre_para_ticket("All fresh Vegano"), "All fresh Vegano")


if __name__ == "__main__":
    unittest.main()
