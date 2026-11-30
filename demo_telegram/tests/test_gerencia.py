"""Pruebas de lo nuevo del reto actualizado: etapa y temperatura, ventas y conversión,
atribución de campañas, informe diario, escalación a gerencia y descuentos."""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bot  # noqa: E402
import dashboard  # noqa: E402
import db  # noqa: E402
import gerencia  # noqa: E402

ADVISOR = "-100123"
CLIENT = 555


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False)
        self.tmp.close()
        self.conn = db.connect(self.tmp.name)
        bot.CONN = self.conn
        self.saved = (bot.ADVISOR_CHAT_ID, bot.GEMINI_KEY, bot.GERENCIA_CHAT_ID)
        bot.ADVISOR_CHAT_ID, bot.GEMINI_KEY, bot.GERENCIA_CHAT_ID = ADVISOR, "", ""
        self.sent = []
        patcher = mock.patch.object(bot, "api_call", side_effect=lambda m, p: self.sent.append((m, p)) or True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.conn.close()
        bot.ADVISOR_CHAT_ID, bot.GEMINI_KEY, bot.GERENCIA_CHAT_ID = self.saved
        os.unlink(self.tmp.name)

    def message(self, text, chat_id=CLIENT, name="Laura", username="laura"):
        return {"chat": {"id": chat_id}, "text": text, "from": {"first_name": name, "username": username}}

    def textos(self, chat_id):
        return [p["text"] for m, p in self.sent if m == "sendMessage" and str(p["chat_id"]) == str(chat_id)]


class EtapaYTemperatura(BaseTest):
    def test_cotizacion_es_fria(self):
        db.upsert_ficha(self.conn, 1, "Ana", "ana", intencion="consulta_precio")
        f = db.get_ficha(self.conn, 1)
        self.assertEqual((f["etapa"], f["temperatura"]), ("cotizacion", "frio"))

    def test_credito_o_visita_es_decision_y_tibia(self):
        db.upsert_ficha(self.conn, 1, "Ana", "ana", intencion="cita_visita")
        f = db.get_ficha(self.conn, 1)
        self.assertEqual((f["etapa"], f["temperatura"]), ("decision", "tibio"))

    def test_compra_es_caliente(self):
        db.upsert_ficha(self.conn, 1, "Ana", "ana", intencion="compra_directa")
        self.assertEqual(db.get_ficha(self.conn, 1)["temperatura"], "caliente")

    def test_la_etapa_nunca_retrocede(self):
        db.upsert_ficha(self.conn, 1, "Ana", "ana", intencion="compra_directa")
        db.upsert_ficha(self.conn, 1, "Ana", "ana", intencion="horario")
        self.assertEqual(db.get_ficha(self.conn, 1)["etapa"], "compra")

    def test_varios_mensajes_calientan_a_un_cliente_frio(self):
        for _ in range(db.MENSAJES_TIBIO):
            db.upsert_ficha(self.conn, 1, "Ana", "ana", intencion="consulta_precio")
        self.assertEqual(db.get_ficha(self.conn, 1)["temperatura"], "tibio")

    def test_el_bot_actualiza_la_ficha_con_cada_mensaje(self):
        bot.handle_message(self.message("Quiero comprar el iPad hoy"))
        f = db.get_ficha(self.conn, CLIENT)
        self.assertEqual((f["etapa"], f["temperatura"]), ("compra", "caliente"))


class CampanaDeOrigen(BaseTest):
    def test_start_con_campana_guarda_el_origen(self):
        bot.handle_message(self.message("/start campana_marzo"))
        self.assertEqual(db.get_ficha(self.conn, CLIENT)["origen"], "campana_marzo")

    def test_el_origen_no_se_pisa_despues(self):
        bot.handle_message(self.message("/start campana_marzo"))
        bot.handle_message(self.message("/start otra_campana"))
        self.assertEqual(db.get_ficha(self.conn, CLIENT)["origen"], "campana_marzo")

    def test_start_sin_campana_no_crea_ficha(self):
        bot.handle_message(self.message("/start"))
        self.assertIsNone(db.get_ficha(self.conn, CLIENT))


class VentasYConversion(BaseTest):
    def test_registrar_venta_cierra_la_ficha(self):
        db.upsert_ficha(self.conn, 1, "Ana", "ana", intencion="compra_directa", producto="iPad")
        db.registrar_venta(self.conn, 1, 2190000)
        self.assertEqual(db.get_ficha(self.conn, 1)["etapa"], "cerrado")

    def test_venta_de_cliente_inexistente_falla(self):
        with self.assertRaises(ValueError):
            db.registrar_venta(self.conn, 99, 1000)

    def test_conversion_contra_la_meta(self):
        for n in range(10):
            db.upsert_ficha(self.conn, n, f"C{n}", "", intencion="consulta_precio")
        db.registrar_venta(self.conn, 0, 1000000)
        c = gerencia.resumen(self.conn, 0)["conversion"]
        self.assertEqual((c["chats"], c["ventas"], c["tasa"]), (10, 1, 10.0))
        self.assertEqual(c["ventas_para_meta"], 1)   # el 12 % de 10 chats es 2 ventas, ya hay 1
        self.assertEqual((c["meta"], c["base"]), (12.0, 7.0))

    def test_sin_chats_la_conversion_es_cero(self):
        self.assertEqual(gerencia.resumen(self.conn, 0)["conversion"]["tasa"], 0.0)

    def test_atribucion_por_campana_con_costo_por_venta(self):
        db.upsert_ficha(self.conn, 1, "Ana", "", intencion="compra_directa", origen="camp_a")
        db.upsert_ficha(self.conn, 2, "Beto", "", intencion="consulta_precio", origen="camp_a")
        db.upsert_ficha(self.conn, 3, "Caro", "", intencion="consulta_precio")
        db.registrar_venta(self.conn, 1, 1000000)
        db.set_campana_costo(self.conn, "camp_a", 400000)
        por = {a["campana"]: a for a in gerencia.resumen(self.conn, 0)["atribucion"]}
        self.assertEqual((por["camp_a"]["chats"], por["camp_a"]["ventas"], por["camp_a"]["cac"]), (2, 1, 400000))
        self.assertEqual(por["directo"]["chats"], 1)

    def test_conteo_por_temperatura(self):
        db.upsert_ficha(self.conn, 1, "A", "", intencion="compra_directa")
        db.upsert_ficha(self.conn, 2, "B", "", intencion="cita_visita")
        db.upsert_ficha(self.conn, 3, "C", "", intencion="horario")
        self.assertEqual(gerencia.resumen(self.conn, 0)["temperaturas"], {"caliente": 1, "tibio": 1, "frio": 1})


class AccionesDelDashboard(BaseTest):
    def test_registrar_venta_desde_el_panel(self):
        db.upsert_ficha(self.conn, 1, "Ana", "ana", intencion="compra_directa")
        code, _ = dashboard.accion_venta(self.tmp.name, {"chat_id": "1", "valor": 2890000, "producto": "iPhone 13"})
        self.assertEqual(code, 200)
        self.assertEqual(self.conn.execute("SELECT valor, producto FROM ventas").fetchone()[:], (2890000, "iPhone 13"))

    def test_venta_con_valor_invalido(self):
        db.upsert_ficha(self.conn, 1, "Ana", "ana", intencion="compra_directa")
        for valor in (None, "abc", 0, -5):
            with self.subTest(valor=valor):
                self.assertEqual(dashboard.accion_venta(self.tmp.name, {"chat_id": "1", "valor": valor})[0], 400)

    def test_venta_de_cliente_que_no_existe(self):
        self.assertEqual(dashboard.accion_venta(self.tmp.name, {"chat_id": "9", "valor": 1000})[0], 404)

    def test_guardar_costo_de_campana(self):
        self.assertEqual(dashboard.accion_campana(self.tmp.name, "camp_a", {"costo": 500000})[0], 200)
        self.assertEqual(self.conn.execute("SELECT costo FROM campanas WHERE nombre = 'camp_a'").fetchone()[0], 500000)
        self.assertEqual(dashboard.accion_campana(self.tmp.name, "camp_a", {"costo": -1})[0], 400)

    def test_resumen_vacio_si_no_hay_base(self):
        self.assertEqual(dashboard.resumen_gerencia(None, "hoy")["conversion"]["tasa"], 0.0)


class AsistenteGerencial(BaseTest):
    def test_cliente_que_pide_al_gerente_dispara_la_escalacion(self):
        bot.handle_message(self.message("Quiero hablar con el gerente por favor"))
        self.assertIn("le aviso a gerencia", self.textos(CLIENT)[-1])
        alerta = [p for m, p in self.sent if str(p.get("chat_id")) == ADVISOR][-1]
        botones = alerta["reply_markup"]["inline_keyboard"][0]
        self.assertEqual(botones[0]["callback_data"], f"esc:yo:{CLIENT}")
        self.assertEqual(botones[1]["callback_data"], f"esc:asesora:{CLIENT}")

    def test_gerencia_decide_quien_atiende(self):
        bot.handle_callback({"id": "1", "data": f"esc:yo:{CLIENT}", "message": {"chat": {"id": int(ADVISOR)}}})
        self.assertIn("El gerente te escribe", self.textos(CLIENT)[-1])
        bot.handle_callback({"id": "2", "data": f"esc:asesora:{CLIENT}", "message": {"chat": {"id": int(ADVISOR)}}})
        self.assertIn("asesora comercial", self.textos(CLIENT)[-1])

    def test_un_cliente_no_puede_usar_los_botones_de_gerencia(self):
        bot.handle_callback({"id": "3", "data": f"esc:yo:{CLIENT}", "message": {"chat": {"id": CLIENT}}})
        self.assertEqual(self.textos(CLIENT), [])

    def test_solicitud_de_descuento_llega_a_gerencia_con_botones(self):
        bot.handle_message(self.message("/descuento 10% iPhone 13 para Laura, paga de contado", chat_id=int(ADVISOR)))
        alerta = [p for m, p in self.sent if "Solicitud de descuento" in p.get("text", "")][-1]
        did = self.conn.execute("SELECT id FROM descuentos").fetchone()[0]
        botones = alerta["reply_markup"]["inline_keyboard"][0]
        self.assertEqual(botones[0]["callback_data"], f"desc:ok:{did}")

    def test_gerencia_aprueba_y_no_se_puede_decidir_dos_veces(self):
        did = db.crear_descuento(self.conn, "10% iPhone 13", 10)
        cb = {"id": "4", "data": f"desc:ok:{did}", "message": {"chat": {"id": int(ADVISOR)}}}
        bot.handle_callback(cb)
        self.assertEqual(db.get_descuento(self.conn, did)["estado"], "aprobado")
        self.sent.clear()
        bot.handle_callback({**cb, "data": f"desc:no:{did}"})
        self.assertEqual(db.get_descuento(self.conn, did)["estado"], "aprobado")
        self.assertEqual(self.textos(ADVISOR), [])

    def test_descuento_mal_escrito_explica_el_formato(self):
        bot.handle_message(self.message("/descuento mucho", chat_id=int(ADVISOR)))
        self.assertIn("Escríbelo así", self.textos(ADVISOR)[-1])

    def test_leer_descuento_limites(self):
        self.assertEqual(gerencia.leer_descuento("/descuento 15% MacBook")[0], 15)
        self.assertIsNone(gerencia.leer_descuento("/descuento 80% MacBook"))
        self.assertIsNone(gerencia.leer_descuento("/descuento"))

    def test_informe_a_demanda(self):
        db.upsert_ficha(self.conn, 1, "Ana", "", intencion="compra_directa")
        bot.handle_message(self.message("/informe", chat_id=int(ADVISOR)))
        texto = self.textos(ADVISOR)[-1]
        self.assertIn("Informe del día", texto)
        self.assertIn("Conversión", texto)

    def test_informe_diario_sale_una_sola_vez_al_dia(self):
        with mock.patch.object(bot, "HORA_INFORME", 0), mock.patch.object(bot, "_INFORME_DIA", ""):
            bot.process_informe()
            bot.process_informe()
        self.assertEqual(sum("Informe del día" in t for t in self.textos(ADVISOR)), 1)

    def test_informe_diario_espera_a_su_hora(self):
        with mock.patch.object(bot, "HORA_INFORME", 24), mock.patch.object(bot, "_INFORME_DIA", ""):
            bot.process_informe()
        self.assertEqual(self.textos(ADVISOR), [])

    def test_los_mensajes_del_chat_interno_no_crean_fichas(self):
        bot.handle_message(self.message("hola", chat_id=int(ADVISOR)))
        self.assertIsNone(db.get_ficha(self.conn, ADVISOR))


class RellenoDeFichas(BaseTest):
    def test_clientes_con_historial_reciben_su_ficha(self):
        db.log_event(self.conn, chat_id=7, cliente="Ana", usuario="ana", mensaje="hola", intencion="consulta_precio",
                     prioridad=3, producto="iPad", probabilidad=10, resumen="x")
        db.log_event(self.conn, chat_id=7, cliente="Ana", usuario="ana", mensaje="lo compro", intencion="compra_directa",
                     prioridad=1, producto=None, probabilidad=80, resumen="x")
        db.rellenar_fichas(self.conn)
        f = db.get_ficha(self.conn, 7)
        self.assertEqual((f["etapa"], f["temperatura"], f["producto"], f["mensajes"]), ("compra", "caliente", "iPad", 2))

    def test_el_relleno_no_duplica_ni_pisa_fichas(self):
        db.log_event(self.conn, chat_id=8, cliente="Beto", usuario="", mensaje="hola", intencion="horario",
                     prioridad=3, producto=None, probabilidad=10, resumen="x")
        db.rellenar_fichas(self.conn)
        db.rellenar_fichas(self.conn)
        self.assertEqual(self.conn.execute("SELECT count(*) FROM fichas WHERE chat_id = '8'").fetchone()[0], 1)


class SeguimientoAutomatico(BaseTest):
    def ficha(self, chat=1, intencion="consulta_precio", producto="iPad 10", minutos_atras=0):
        db.upsert_ficha(self.conn, chat, "Ana Gómez", "ana", intencion=intencion, producto=producto)
        self.conn.execute("UPDATE fichas SET actualizado = ? WHERE chat_id = ?", (time.time() - minutos_atras * 60, str(chat)))
        self.conn.commit()

    def test_no_toca_seguimiento_antes_de_las_dos_horas(self):
        self.ficha(minutos_atras=60)
        self.assertEqual(db.fichas_para_seguimiento(self.conn, time.time(), [120, 1440, 4320]), [])

    def test_primer_seguimiento_a_las_dos_horas(self):
        self.ficha(minutos_atras=130)
        bot.process_seguimientos()
        texto = self.textos(1)[-1]
        self.assertIn("iPad 10", texto)
        self.assertEqual(db.get_ficha(self.conn, 1)["seguimiento_n"], 1)

    def test_una_pasada_no_envia_el_mismo_seguimiento_dos_veces(self):
        self.ficha(minutos_atras=130)
        bot.process_seguimientos()
        bot.process_seguimientos()
        self.assertEqual(len(self.textos(1)), 1)

    def test_el_segundo_seguimiento_espera_las_24_horas(self):
        self.ficha(minutos_atras=130)
        bot.process_seguimientos()
        self.sent.clear()
        bot.process_seguimientos()
        self.assertEqual(self.textos(1), [])
        self.conn.execute("UPDATE fichas SET actualizado = ? WHERE chat_id = '1'", (time.time() - 1500 * 60,))
        self.conn.commit()
        bot.process_seguimientos()
        self.assertEqual(len(self.textos(1)), 1)

    def test_son_maximo_tres_seguimientos(self):
        self.ficha(minutos_atras=10000)
        for _ in range(6):
            bot.process_seguimientos()
        self.assertEqual(len(self.textos(1)), 3)

    def test_si_el_cliente_responde_el_conteo_se_reinicia(self):
        self.ficha(minutos_atras=130)
        bot.process_seguimientos()
        db.upsert_ficha(self.conn, 1, "Ana Gómez", "ana", intencion="consulta_precio")
        self.assertEqual(db.get_ficha(self.conn, 1)["seguimiento_n"], 0)

    def test_no_se_hace_seguimiento_en_etapa_de_compra(self):
        self.ficha(intencion="compra_directa", minutos_atras=500)
        bot.process_seguimientos()
        self.assertEqual(self.textos(1), [])

    def test_no_se_hace_seguimiento_si_hay_una_visita_agendada(self):
        self.ficha(minutos_atras=500)
        db.create_cita(self.conn, chat_id=1, cliente="Ana", producto=None, propuesta="x", cuando="2026-12-04T15:00")
        bot.process_seguimientos()
        self.assertEqual(self.textos(1), [])

    def test_si_el_chat_no_existe_se_detiene_sin_reintentar(self):
        self.ficha(minutos_atras=130)
        with mock.patch.object(bot, "api_call", return_value=False):
            bot.process_seguimientos()
        self.assertEqual(db.get_ficha(self.conn, 1)["seguimiento_n"], len(bot.SEGUIMIENTO_MINUTOS))

    def test_el_mensaje_es_corto_y_con_una_sola_pregunta(self):
        self.ficha(minutos_atras=130)
        for n in range(3):
            texto = bot.mensaje_seguimiento(db.get_ficha(self.conn, 1), n)
            self.assertLessEqual(texto.count("?"), 1)
            self.assertLess(len(texto.split()), 45)


class PeriodoPorActividad(BaseTest):
    def test_cliente_que_empezo_ayer_y_escribio_hoy_cuenta_en_hoy(self):
        ayer = time.time() - 86400
        db.upsert_ficha(self.conn, 1, "Ana", "", intencion="consulta_precio")
        self.conn.execute("UPDATE fichas SET creado = ?, actualizado = ? WHERE chat_id = '1'", (ayer, time.time()))
        self.conn.commit()
        r = gerencia.resumen(self.conn, gerencia.inicio_de_hoy())
        self.assertEqual(r["conversion"]["chats"], 1)

    def test_cliente_que_no_escribio_hoy_no_cuenta_en_hoy(self):
        ayer = time.time() - 2 * 86400
        db.upsert_ficha(self.conn, 1, "Ana", "", intencion="consulta_precio")
        self.conn.execute("UPDATE fichas SET creado = ?, actualizado = ? WHERE chat_id = '1'", (ayer, ayer))
        self.conn.commit()
        self.assertEqual(gerencia.resumen(self.conn, gerencia.inicio_de_hoy())["conversion"]["chats"], 0)


class AvisosImposibles(BaseTest):
    def test_un_aviso_que_telegram_no_entrega_se_descarta_tras_tres_intentos(self):
        cid = db.create_cita(self.conn, chat_id=900009, cliente="Laura", producto=None, propuesta="x", cuando=None)
        db.cancelar_cita(self.conn, cid)
        with mock.patch.object(bot, "api_call", return_value=False), mock.patch.object(bot, "_FALLOS_AVISO", {}):
            for _ in range(bot.MAX_FALLOS_AVISO):
                bot.process_notifications()
        self.assertIsNone(db.get_cita(self.conn, cid)["notificacion"])

    def test_antes_del_limite_el_aviso_sigue_pendiente(self):
        cid = db.create_cita(self.conn, chat_id=900009, cliente="Laura", producto=None, propuesta="x", cuando=None)
        db.cancelar_cita(self.conn, cid)
        with mock.patch.object(bot, "api_call", return_value=False), mock.patch.object(bot, "_FALLOS_AVISO", {}):
            bot.process_notifications()
        self.assertEqual(db.get_cita(self.conn, cid)["notificacion"], "cancelada")


if __name__ == "__main__":
    unittest.main()
