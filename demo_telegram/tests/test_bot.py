"""Pruebas del bot con llamadas a Telegram y a Gemini simuladas.

Ejecutar desde la carpeta demo_telegram:
    python3 -m unittest discover -s tests -v
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bot  # noqa: E402
import db  # noqa: E402

ADVISOR = "-100123"
CLIENT = 555


class BotTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False)
        self.tmp.close()
        bot.CONN = db.connect(self.tmp.name)
        bot._CHAT_CTX.clear()
        self.saved = (bot.ADVISOR_CHAT_ID, bot.GEMINI_KEY)
        bot.ADVISOR_CHAT_ID = ADVISOR
        bot.GEMINI_KEY = ""  # por defecto sin IA; cada prueba la activa si la necesita
        self.sent = []  # (método, payload) de todo lo que el bot intentaría enviar
        patcher = mock.patch.object(bot, "api_call", side_effect=self._fake_api)
        self.api = patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        bot.CONN.close()
        bot.ADVISOR_CHAT_ID, bot.GEMINI_KEY = self.saved
        os.unlink(self.tmp.name)

    def _fake_api(self, method, payload):
        self.sent.append((method, payload))
        return True

    def message(self, text, chat_id=CLIENT, first_name="Laura", username="laura"):
        return {
            "chat": {"id": chat_id},
            "text": text,
            "from": {"first_name": first_name, "username": username},
        }

    def sent_texts(self, chat_id=None):
        out = []
        for method, payload in self.sent:
            if method == "sendMessage" and (chat_id is None or str(payload["chat_id"]) == str(chat_id)):
                out.append(payload["text"])
        return out


class Clasificacion(BotTestCase):
    def test_reglas_reconocen_intenciones_basicas(self):
        casos = {
            "Ya me aprobaron el crédito del Samsung": "credito_aprobado",
            "Quiero comprar el iPad hoy": "compra_directa",
            "Quiero financiar el MacBook Air": "credito_consulta",
            "Mi Xiaomi tiene una falla": "soporte",
            "¿Tienen la HP 14 disponible?": "disponibilidad",
            "¿Cuánto cuesta el iPhone 13?": "consulta_precio",
            "¿A qué hora abren?": "horario",
            "hola": "saludo_despedida",
        }
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(bot.classify_rules(texto), esperado)

    def test_producto_se_detecta_por_palabra_completa(self):
        self.assertEqual(bot.find_product("quiero el hp 14")["key"], "hp")
        self.assertIsNone(bot.find_product("shp no es producto"))

    def test_sin_clave_gemini_no_llama_a_la_red(self):
        with mock.patch.object(bot.requests, "post") as post:
            self.assertIsNone(bot.ai_classify("hola"))
            post.assert_not_called()

    def test_respuesta_de_gemini_se_usa_si_es_valida(self):
        bot.GEMINI_KEY = "clave-de-prueba"
        respuesta = {"intent": "credito_aprobado", "product": "samsung", "probability": 90, "summary": "Aprobado"}
        with mock.patch.object(bot, "gemini_request", return_value=json.dumps(respuesta)):
            resultado = bot.ai_classify("ya me aprobaron")
        self.assertEqual(resultado["intent"], "credito_aprobado")

    def test_intencion_inventada_por_gemini_se_descarta(self):
        bot.GEMINI_KEY = "clave-de-prueba"
        with mock.patch.object(bot, "gemini_request", return_value=json.dumps({"intent": "inventada"})):
            self.assertIsNone(bot.ai_classify("hola"))

    def test_json_invalido_de_gemini_no_rompe(self):
        bot.GEMINI_KEY = "clave-de-prueba"
        with mock.patch.object(bot, "gemini_request", return_value="no es json"):
            self.assertIsNone(bot.ai_classify("hola"))


class Conversacion(BotTestCase):
    def test_precio_responde_desde_catalogo(self):
        bot.handle_message(self.message("¿Cuánto cuesta el iPhone 13?"))
        texto = self.sent_texts(CLIENT)[-1]
        self.assertIn("$2.890.000", texto)
        self.assertIn("$129.000", texto)

    def test_disponibilidad_sin_stock_sugiere_solo_nombres_parecidos(self):
        bot.handle_message(self.message("¿Tienen la HP 14 disponible?"))
        texto = self.sent_texts(CLIENT)[-1]
        self.assertIn("agotó el HP 14 Ryzen 5", texto)
        self.assertIn("opciones parecidas", texto)
        self.assertIn("ASUS VivoBook 15", texto)
        self.assertIn("Lenovo IdeaPad 15", texto)
        self.assertNotIn("$", texto)  # solo sugiere los nombres, sin precios ni ficha

    def test_referencia_inexistente_sugiere_opciones_de_la_categoria(self):
        bot.handle_message(self.message("¿Tienen portátiles Dell disponibles?"))
        texto = self.sent_texts(CLIENT)[-1]
        self.assertIn("opciones parecidas", texto)
        self.assertIn("ASUS VivoBook 15", texto)
        self.assertNotIn("$", texto)

    def test_ficha_tecnica_sale_de_la_base_de_datos(self):
        bot.handle_message(self.message("¿Me das la ficha técnica del Lenovo IdeaPad 15?"))
        texto = self.sent_texts(CLIENT)[-1]
        self.assertIn("Lenovo IdeaPad 15 (Portátil)", texto)
        self.assertIn("AMD Ryzen 5 7520U", texto)
        self.assertIn("16 GB", texto)
        self.assertIn("512 GB", texto)
        self.assertEqual(self.sent_texts(ADVISOR), [])
        fila = bot.CONN.execute("SELECT intencion, atendido_por_asistente FROM eventos ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual((fila["intencion"], fila["atendido_por_asistente"]), ("ficha_tecnica", 1))

    def test_celular_agotado_sugiere_celulares_parecidos(self):
        bot.handle_message(self.message("¿Tienen el S23 disponible?"))
        texto = self.sent_texts(CLIENT)[-1]
        self.assertIn("agotó el Samsung Galaxy S23 FE", texto)
        self.assertIn("iPhone 13 128GB", texto)
        self.assertNotIn("Lenovo IdeaPad", texto)

    def test_horario_usa_variable(self):
        bot.handle_message(self.message("¿A qué hora abren?"))
        self.assertIn(bot.HORARIO, self.sent_texts(CLIENT)[-1])

    def test_saludo_y_gracias_no_pasan_al_asesor(self):
        bot.handle_message(self.message("Buenas tardes, una pregunta"))
        self.assertIn("Laura", self.sent_texts(CLIENT)[-1])
        bot.handle_message(self.message("Gracias"))
        self.assertIn("gusto", self.sent_texts(CLIENT)[-1].lower())
        self.assertEqual(self.sent_texts(ADVISOR), [])
        filas = bot.CONN.execute("SELECT intencion, atendido_por_asistente FROM eventos ORDER BY id").fetchall()
        self.assertEqual([(f["intencion"], f["atendido_por_asistente"]) for f in filas],
                         [("saludo_despedida", 1), ("saludo_despedida", 1)])

    def test_envios_y_ubicacion_responde_el_asistente(self):
        bot.handle_message(self.message("¿Hacen envíos a Piedecuesta o solo en tienda?"))
        texto = self.sent_texts(CLIENT)[-1]
        self.assertIn("Piedecuesta", texto)
        self.assertIn("Cabecera", texto)
        self.assertEqual(self.sent_texts(ADVISOR), [])
        fila = bot.CONN.execute("SELECT intencion, atendido_por_asistente FROM eventos ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual((fila["intencion"], fila["atendido_por_asistente"]), ("envios_ubicacion", 1))

    def test_exploracion_de_catalogo_y_presupuesto_con_contexto(self):
        bot.handle_message(self.message("Me gustaría preguntar acerca de un celular, qué opciones tiene?"))
        resp1 = self.sent_texts(CLIENT)[-1]
        self.assertIn("Xiaomi Redmi Note 13", resp1)
        self.assertIn("Motorola G84", resp1)
        self.assertNotIn("MacBook", resp1)

        bot.handle_message(self.message("Tengo un presupuesto de 700000"))
        resp2 = self.sent_texts(CLIENT)[-1]
        self.assertIn("$700.000", resp2)
        self.assertIn("Xiaomi Redmi Note 13", resp2)
        self.assertNotIn("MacBook", resp2)
        self.assertEqual(self.sent_texts(ADVISOR), [])

    def test_otro_no_escala_al_asesor_y_pide_aclaracion(self):
        bot.handle_message(self.message("asdfghjkl"))
        texto = self.sent_texts(CLIENT)[-1]
        self.assertNotIn("asesor de La Digital te responde", texto)
        self.assertIn("entenderte", texto.lower())
        self.assertEqual(self.sent_texts(ADVISOR), [])
        fila = bot.CONN.execute("SELECT intencion, atendido_por_asistente FROM eventos ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual((fila["intencion"], fila["atendido_por_asistente"]), ("otro", 0))

    def test_asistente_no_envia_alerta_al_asesor(self):
        bot.handle_message(self.message("¿Cuánto cuesta el iPhone 13?"))
        self.assertEqual(self.sent_texts(ADVISOR), [])

    def test_mensaje_de_compra_queda_en_panel_sin_alerta_en_telegram(self):
        bot.handle_message(self.message("Quiero comprar el iPad hoy"))
        self.assertIn("asesor", self.sent_texts(CLIENT)[-1].lower())
        self.assertEqual(self.sent_texts(ADVISOR), [])
        fila = bot.CONN.execute("SELECT intencion, prioridad, producto FROM eventos ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual((fila["intencion"], fila["prioridad"], fila["producto"]),
                         ("compra_directa", 1, "iPad 10 generación"))

    def test_credito_aprobado_queda_en_panel_sin_alerta_en_telegram(self):
        bot.handle_message(self.message("Ya me aprobaron el crédito del Samsung"))
        self.assertIn("asesor de La Digital te escribe directamente", self.sent_texts(CLIENT)[-1])
        self.assertEqual(self.sent_texts(ADVISOR), [])
        fila = bot.CONN.execute("SELECT intencion, prioridad, producto FROM eventos ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual((fila["intencion"], fila["prioridad"], fila["producto"]),
                         ("credito_aprobado", 1, "Samsung Galaxy A35"))

    def test_mensaje_del_chat_del_asesor_se_ignora(self):
        bot.handle_message(self.message("Hola", chat_id=int(ADVISOR)))
        self.assertEqual(self.sent, [])

    def test_cada_mensaje_queda_registrado_en_la_base(self):
        bot.handle_message(self.message("¿A qué hora abren?"))
        bot.handle_message(self.message("Quiero comprar el iPad"))
        filas = bot.CONN.execute("SELECT intencion, atendido_por_asistente FROM eventos ORDER BY id").fetchall()
        self.assertEqual([(f["intencion"], f["atendido_por_asistente"]) for f in filas],
                         [("horario", 1), ("compra_directa", 0)])


class BotonesAntiguos(BotTestCase):
    def test_botones_viejos_en_telegram_indican_usar_el_panel(self):
        bot.handle_callback({"id": "1", "data": f"send:{CLIENT}", "message": {"chat": {"id": int(ADVISOR)}}})
        bot.handle_callback({"id": "2", "data": "cita:ok:1", "message": {"chat": {"id": int(ADVISOR)}}})
        self.assertEqual(self.sent_texts(CLIENT), [])
        respuesta = [p for m, p in self.sent if m == "answerCallbackQuery"][-1]
        self.assertIn("ya no se usa", respuesta["text"])
        self.assertIn("panel", respuesta["text"])


class Telegram(unittest.TestCase):
    def test_api_call_devuelve_false_si_telegram_responde_error(self):
        respuesta = mock.Mock()
        respuesta.json.return_value = {"ok": False, "description": "Forbidden: bot was blocked by the user"}
        with mock.patch.object(bot.requests, "post", return_value=respuesta), \
                mock.patch.object(bot, "log") as log:
            self.assertFalse(bot.api_call("sendMessage", {"chat_id": 1, "text": "x"}))
            self.assertIn("Forbidden", log.call_args[0][0])

    def test_api_call_devuelve_false_si_no_hay_red(self):
        import requests
        with mock.patch.object(bot.requests, "post", side_effect=requests.ConnectionError("sin red")), \
                mock.patch.object(bot, "log"):
            self.assertFalse(bot.api_call("sendMessage", {"chat_id": 1, "text": "x"}))


class Citas(BotTestCase):
    def crear_visita(self, texto="¿Puedo pasar mañana a ver el iPhone 13?"):
        bot.handle_message(self.message(texto))
        return bot.CONN.execute("SELECT * FROM citas ORDER BY id DESC LIMIT 1").fetchone()

    def test_propuesta_de_visita_se_detecta(self):
        self.assertEqual(bot.classify_rules("¿Puedo pasar mañana a ver el iPhone 13?"), "cita_visita")
        self.assertEqual(bot.classify_rules("¿A qué hora abren?"), "horario")

    def test_visita_se_guarda_para_el_panel_sin_botones_en_telegram(self):
        cita = self.crear_visita()
        self.assertEqual(cita["estado"], "por_confirmar")
        self.assertEqual(cita["producto"], "iPhone 13 128GB")
        self.assertIn("anotamos tu solicitud de visita", self.sent_texts(CLIENT)[-1].lower())
        self.assertEqual(self.sent_texts(ADVISOR), [])

    def test_hora_propuesta_por_gemini_se_guarda(self):
        bot.GEMINI_KEY = "clave-de-prueba"
        respuesta = {"intent": "cita_visita", "product": "iphone", "probability": 70,
                     "summary": "Quiere ver el iPhone", "visita_cuando": "2026-12-01T15:00"}
        with mock.patch.object(bot, "gemini_request", return_value=json.dumps(respuesta)):
            cita = self.crear_visita("hola, ¿puedo ir el martes a las 3?")
        self.assertEqual(cita["cuando"], "2026-12-01T15:00")

    def test_hora_que_no_es_fecha_se_descarta(self):
        self.assertIsNone(bot.valid_cuando("mañana en la tarde"))
        self.assertIsNone(bot.valid_cuando(None))
        self.assertEqual(bot.valid_cuando("2026-12-01T15:00"), "2026-12-01T15:00")


class Avisos(BotTestCase):
    def cita(self):
        cid = db.create_cita(bot.CONN, chat_id=CLIENT, cliente="Laura", producto="iPad 10",
                             propuesta="mañana a las 3", cuando="2026-12-01T15:00")
        return cid

    def test_confirmar_desde_el_panel_envia_confirmacion_al_cliente(self):
        cid = self.cita()
        db.confirmar_cita(bot.CONN, cid)
        self.sent.clear()
        bot.process_notifications()
        texto = self.sent_texts(CLIENT)[-1]
        self.assertIn("quedó confirmada", texto)
        self.assertIn("iPad 10", texto)
        self.assertIn("01/12 a las 15:00", texto)
        self.assertIn("Cabecera, Bucaramanga", texto)
        self.assertEqual(db.get_cita(bot.CONN, cid)["estado"], "confirmada")
        bot.process_notifications()
        self.assertEqual(len(self.sent_texts(CLIENT)), 1)

    def test_cancelar_deja_aviso_y_el_bot_lo_envia_una_vez(self):
        cid = self.cita()
        db.cancelar_cita(bot.CONN, cid, "se dañó el equipo de exhibición")
        self.sent.clear()
        bot.process_notifications()
        texto = self.sent_texts(CLIENT)[-1]
        self.assertIn("cancelar tu visita", texto)
        self.assertIn("iPad 10", texto)
        self.assertIn("se dañó el equipo", texto)
        bot.process_notifications()  # segunda pasada: ya no hay nada pendiente
        self.assertEqual(len(self.sent_texts(CLIENT)), 1)

    def test_aplazar_avisa_la_nueva_fecha(self):
        cid = self.cita()
        db.aplazar_cita(bot.CONN, cid, "2026-12-02T10:30")
        bot.process_notifications()
        texto = self.sent_texts(CLIENT)[-1]
        self.assertIn("se movió", texto)
        self.assertIn("iPad 10", texto)
        self.assertIn("02/12 a las 10:30", texto)
        self.assertEqual(db.get_cita(bot.CONN, cid)["estado"], "confirmada")

    def test_aviso_distingue_dispositivos_en_visitas_diferentes_del_mismo_usuario(self):
        c1 = db.create_cita(bot.CONN, chat_id=CLIENT, cliente="Laura", producto="iPhone 13 128GB",
                            propuesta="martes a las 3", cuando="2026-12-01T15:00")
        c2 = db.create_cita(bot.CONN, chat_id=CLIENT, cliente="Laura", producto="MacBook Air M2",
                            propuesta="viernes a las 10", cuando="2026-12-04T10:00")
        db.confirmar_cita(bot.CONN, c1)
        db.cancelar_cita(bot.CONN, c2, "unidad agotada")
        self.sent.clear()
        bot.process_notifications()
        textos = self.sent_texts(CLIENT)
        self.assertEqual(len(textos), 2)
        # Aviso de confirmación menciona explícitamente el iPhone 13
        self.assertIn("iPhone 13 128GB", textos[0])
        self.assertIn("quedó confirmada", textos[0])
        # Aviso de cancelación menciona explícitamente la MacBook Air
        self.assertIn("MacBook Air M2", textos[1])
        self.assertIn("cancelar tu visita", textos[1])

    def test_si_telegram_no_recibe_el_aviso_queda_pendiente(self):
        cid = self.cita()
        db.cancelar_cita(bot.CONN, cid)
        self.api.side_effect = lambda m, p: False
        bot.process_notifications()
        self.assertEqual(db.get_cita(bot.CONN, cid)["notificacion"], "cancelada")

    def test_la_base_antigua_recibe_las_columnas_nuevas(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False)
        tmp.close()
        self.addCleanup(os.unlink, tmp.name)
        import sqlite3
        viejo = sqlite3.connect(tmp.name)
        viejo.execute("CREATE TABLE citas (id INTEGER PRIMARY KEY AUTOINCREMENT, creado REAL NOT NULL, "
                      "chat_id TEXT NOT NULL, cliente TEXT, producto TEXT, propuesta TEXT, cuando TEXT, "
                      "estado TEXT NOT NULL DEFAULT 'por_confirmar', cambiado REAL)")
        viejo.commit()
        viejo.close()
        conn = db.connect(tmp.name)
        columnas = {r["name"] for r in conn.execute("PRAGMA table_info(citas)")}
        total_productos = conn.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
        conn.close()
        self.assertTrue({"motivo", "notificacion"} <= columnas)
        self.assertGreater(total_productos, 0)


class HorarioOcupado(BotTestCase):
    def confirmar(self, cuando):
        cid = db.create_cita(bot.CONN, chat_id=999, cliente="Otro", producto=None,
                             propuesta="x", cuando=cuando)
        db.set_cita_estado(bot.CONN, cid, "confirmada")

    def test_hora_llena_avisa_al_cliente_y_sugiere_horas_libres(self):
        self.confirmar("2026-12-01T15:00")
        bot.handoff_cita(CLIENT, "Laura", "laura", "el martes a las 3", None, "resumen", "2026-12-01T15:00")
        texto = self.sent_texts(CLIENT)[-1]
        self.assertIn("ya está ocupado", texto)
        self.assertIn("01/12 a las 14:00", texto)
        self.assertIn("01/12 a las 16:00", texto)
        estado = bot.CONN.execute("SELECT estado FROM citas WHERE chat_id = ?", (str(CLIENT),)).fetchone()[0]
        self.assertEqual(estado, "ocupada")

    def test_hora_llena_no_envia_alerta_a_telegram(self):
        self.confirmar("2026-12-01T15:00")
        bot.handoff_cita(CLIENT, "Laura", "laura", "el martes a las 3", None, "resumen", "2026-12-01T15:00")
        self.assertEqual(self.sent_texts(ADVISOR), [])

    def test_las_horas_ocupadas_no_se_sugieren(self):
        self.confirmar("2026-12-01T14:00")
        self.confirmar("2026-12-01T15:00")
        self.confirmar("2026-12-01T16:00")
        self.assertEqual(bot.horas_libres(bot.CONN, "2026-12-01T15:00"),
                         ["2026-12-01T13:00", "2026-12-01T17:00"])

    def test_hora_libre_sigue_el_flujo_normal(self):
        bot.handoff_cita(CLIENT, "Laura", "laura", "el sábado a las 10", None, "resumen", "2026-12-05T10:00")
        estado = bot.CONN.execute("SELECT estado FROM citas WHERE chat_id = ?", (str(CLIENT),)).fetchone()[0]
        self.assertEqual(estado, "por_confirmar")
        self.assertIn("anotamos tu solicitud de visita", self.sent_texts(CLIENT)[-1].lower())


class MetodosPago(BotTestCase):
    def test_preguntas_de_pago_se_detectan(self):
        for texto in ["¿Cómo puedo pagar?", "¿Aceptan Nequi para pagar?", "¿Tienen Bancolombia?", "¿Me pasan la llave Bre-b?"]:
            with self.subTest(texto=texto):
                self.assertEqual(bot.classify_rules(texto), "metodos_pago")

    def test_respuesta_menciona_las_opciones_sin_datos_de_cuenta(self):
        bot.handle_message(self.message("¿Aceptan Nequi para pagar?"))
        texto = self.sent_texts(CLIENT)[-1]
        self.assertIn("Nequi", texto)
        self.assertIn("Bancolombia", texto)
        self.assertIn("Llaves Bre-b", texto)
        self.assertIn("facilidades de pago", texto)

    def test_respuesta_automatica_no_avisa_al_asesor(self):
        bot.handle_message(self.message("¿Cómo puedo pagar?"))
        self.assertEqual(self.sent_texts(ADVISOR), [])
        self.assertEqual(bot.CONN.execute("SELECT atendido_por_asistente FROM eventos").fetchone()[0], 1)

    def test_gemini_redacta_si_menciona_las_opciones(self):
        bot.GEMINI_KEY = "clave-de-prueba"
        redactado = ("¡Qué bueno que preguntas! Puedes pagar con Nequi, Bancolombia o Llaves Bre-b, "
                     "y también tenemos facilidades de pago. La Digital")
        with mock.patch.object(bot, "gemini_request", return_value=redactado):
            self.assertEqual(bot.respuesta_pagos(), redactado)

    def test_si_gemini_omite_una_opcion_se_usa_el_texto_fijo(self):
        bot.GEMINI_KEY = "clave-de-prueba"
        with mock.patch.object(bot, "gemini_request", return_value="Paga por Nequi, listo."):
            texto = bot.respuesta_pagos()
        self.assertIn("Bancolombia", texto)
        self.assertIn("Llaves Bre-b", texto)


class UnaSolaCopia(unittest.TestCase):
    def test_segunda_copia_se_niega_a_arrancar(self):
        # Un lock temporal: la prueba no debe tocar el bot.lock del bot real
        lock = tempfile.NamedTemporaryFile(suffix=".lock", delete=False)
        lock.close()
        self.addCleanup(os.unlink, lock.name)
        codigo = (
            "import sys, bot;"
            f"bot.LOCK_PATH = {lock.name!r};"
            "bot.acquire_lock();"
            "import time; time.sleep(3)"
        )
        primera = subprocess.Popen(
            [sys.executable, "-c", codigo],
            cwd=ROOT,
            env={**os.environ, "TELEGRAM_BOT_TOKEN": "prueba"},
        )
        try:
            import time
            time.sleep(1)
            segunda = subprocess.run(
                [sys.executable, "-c", codigo],
                cwd=ROOT,
                env={**os.environ, "TELEGRAM_BOT_TOKEN": "prueba"},
                capture_output=True, text=True, timeout=10,
            )
            self.assertNotEqual(segunda.returncode, 0)
            self.assertIn("Ya hay otra copia", segunda.stderr)
        finally:
            primera.wait(timeout=10)


if __name__ == "__main__":
    unittest.main()
