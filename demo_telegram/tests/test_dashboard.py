"""Pruebas del dashboard con una base temporal.

Ejecutar desde la carpeta demo_telegram:
    python3 -m unittest discover -s tests -v
"""
import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import dashboard  # noqa: E402
import db  # noqa: E402

NOW = time.time()


def event(conn, chat, intent, prio, minutes_ago=5, asistente=False, cliente="Laura", **extra):
    db.log_event(conn, chat_id=chat, cliente=cliente, usuario="", mensaje=extra.get("mensaje", "hola"),
                 intencion=intent, prioridad=prio, producto=extra.get("producto"),
                 probabilidad=extra.get("probabilidad"), resumen=extra.get("resumen", "resumen"),
                 atendido_por_asistente=asistente)
    conn.execute("UPDATE eventos SET creado = ? WHERE id = last_insert_rowid()", (NOW - minutes_ago * 60,))
    conn.commit()


class DashboardTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False)
        self.tmp.close()
        self.conn = db.connect(self.tmp.name)

    def tearDown(self):
        self.conn.close()
        os.unlink(self.tmp.name)

    def board(self, period="todo"):
        return dashboard.build_board(self.conn, period, now=NOW)


class Filtro(DashboardTestCase):
    def test_consulta_de_precio_no_entra_a_la_bandeja_pero_se_cuenta(self):
        event(self.conn, 1, "consulta_precio", 3, asistente=True)
        b = self.board()
        self.assertEqual(b["bandeja"], [])
        self.assertEqual(b["indicadores"]["automaticas"], 1)
        self.assertEqual(b["fuera_de_bandeja"][0]["intencion"], "consulta_precio")

    def test_mensaje_sin_intencion_clara_no_entra_a_la_bandeja(self):
        event(self.conn, 1, "otro", 3)
        self.assertEqual(self.board()["bandeja"], [])

    def test_credito_aprobado_aparece_con_prioridad_alta_y_contacto_directo(self):
        event(self.conn, 1, "credito_aprobado", 1, probabilidad=95)
        c = self.board()["bandeja"][0]
        self.assertEqual(c["prioridad"], 1)
        self.assertTrue(c["contacto_directo"])
        self.assertIn("contacto directo", c["estado"])

    def test_un_cliente_es_una_sola_tarjeta_con_su_intencion_mas_urgente(self):
        event(self.conn, 1, "credito_consulta", 2, minutes_ago=30)
        event(self.conn, 1, "compra_directa", 1, minutes_ago=20)
        event(self.conn, 1, "consulta_precio", 3, minutes_ago=10, asistente=True)
        b = self.board()
        self.assertEqual(len(b["bandeja"]), 1)
        c = b["bandeja"][0]
        self.assertEqual(c["intencion"], "compra_directa")
        self.assertEqual(c["mensajes"], 3)
        self.assertAlmostEqual(c["ultimo"], NOW - 600, delta=1)
        self.assertEqual(c["tambien"], ["Consulta de crédito"])

    def test_compra_despues_de_credito_aprobado_conserva_el_contacto_directo(self):
        event(self.conn, 1, "credito_aprobado", 1, minutes_ago=20)
        event(self.conn, 1, "compra_directa", 1, minutes_ago=10)
        c = self.board()["bandeja"][0]
        self.assertEqual(c["intencion"], "compra_directa")
        self.assertEqual(c["tambien"], ["Crédito aprobado"])
        self.assertTrue(c["contacto_directo"])

    def test_orden_prioridad_luego_probabilidad(self):
        event(self.conn, 1, "credito_consulta", 2, probabilidad=90, cliente="Media")
        event(self.conn, 2, "compra_directa", 1, probabilidad=60, cliente="Compra")
        event(self.conn, 3, "credito_aprobado", 1, probabilidad=50, cliente="Credito")
        event(self.conn, 4, "compra_directa", 1, probabilidad=80, cliente="Compra alta")
        orden = [c["cliente"] for c in self.board()["bandeja"]]
        self.assertEqual(orden, ["Compra alta", "Compra", "Credito", "Media"])


class Periodo(DashboardTestCase):
    def test_hoy_excluye_eventos_de_dias_anteriores(self):
        event(self.conn, 1, "compra_directa", 1, minutes_ago=3 * 24 * 60)
        self.assertEqual(self.board("hoy")["bandeja"], [])
        self.assertEqual(len(self.board("7d")["bandeja"]), 1)

    def test_credito_de_otro_dia_solo_aparece_en_7_dias(self):
        event(self.conn, 1, "credito_aprobado", 1, minutes_ago=3 * 24 * 60)
        self.assertEqual(self.board("hoy")["bandeja"], [])
        self.assertEqual(len(self.board("7d")["bandeja"]), 1)


class Indicadores(DashboardTestCase):
    def test_conteos(self):
        event(self.conn, 1, "consulta_precio", 3, asistente=True)
        event(self.conn, 1, "credito_aprobado", 1)
        event(self.conn, 2, "horario", 3, asistente=True)
        i = self.board()["indicadores"]
        self.assertEqual(i, {"conversaciones": 2, "mensajes": 3, "automaticas": 2,
                             "pendientes": 1, "creditos_por_contactar": 1, "creditos_aprobados": 1,
                             "atendidos_humano": 0})
        por = {f["intencion"]: (f["total"], f["asesor"]) for f in self.board()["por_intencion"]}
        self.assertEqual(por, {"consulta_precio": (1, False), "credito_aprobado": (1, True),
                               "horario": (1, False)})

    def test_sin_base_devuelve_tablero_vacio(self):
        b = dashboard.build_board(None, "hoy", now=NOW)
        self.assertEqual(b["bandeja"], [])
        self.assertEqual(b["indicadores"]["mensajes"], 0)

    def test_base_vacia_devuelve_tablero_vacio(self):
        self.assertEqual(self.board()["bandeja"], [])


class SoloLectura(DashboardTestCase):
    def test_la_conexion_del_dashboard_no_puede_escribir(self):
        ro = dashboard.open_readonly(self.tmp.name)
        with self.assertRaises(sqlite3.OperationalError):
            ro.execute("DELETE FROM eventos")
        ro.close()

    def test_base_inexistente_no_se_crea(self):
        path = self.tmp.name + ".no-existe"
        self.assertIsNone(dashboard.open_readonly(path))
        self.assertFalse(os.path.exists(path))


class FuncionesDeAutomatizacion(DashboardTestCase):
    def test_ahorro_es_minutos_por_respuestas_automaticas(self):
        for _ in range(4):
            event(self.conn, 1, "horario", 3, asistente=True)
        b = self.board()
        self.assertEqual(b["ahorro"]["minutos"], round(4 * dashboard.AHORRO_MIN_POR_RESPUESTA))
        self.assertEqual(b["ahorro"]["minutos_por_respuesta"], dashboard.AHORRO_MIN_POR_RESPUESTA)

    def test_preguntas_sin_intencion_clara_se_listan_de_la_mas_reciente(self):
        event(self.conn, 1, "otro", 3, minutes_ago=30, mensaje="¿Hacen envíos a Piedecuesta?")
        event(self.conn, 2, "otro", 3, minutes_ago=5, mensaje="¿Aceptan Nequi?")
        event(self.conn, 3, "consulta_precio", 3, asistente=True, mensaje="¿Cuánto?")
        sin = self.board()["sin_respuesta"]
        self.assertEqual([s["mensaje"] for s in sin], ["¿Aceptan Nequi?", "¿Hacen envíos a Piedecuesta?"])

    def test_preguntas_sin_respuesta_tienen_limite(self):
        for n in range(dashboard.SIN_RESPUESTA_MAX + 3):
            event(self.conn, n, "otro", 3, minutes_ago=n + 1, mensaje=f"pregunta {n}")
        self.assertEqual(len(self.board()["sin_respuesta"]), dashboard.SIN_RESPUESTA_MAX)

    def test_credito_sin_contacto_por_mas_de_24_horas_va_a_seguimiento(self):
        event(self.conn, 1, "credito_aprobado", 1, minutes_ago=25 * 60, cliente="Laura", producto="Samsung")
        event(self.conn, 2, "credito_aprobado", 1, minutes_ago=2 * 60, cliente="Andrés")
        seg = self.board()["seguimiento"]
        self.assertEqual([s["cliente"] for s in seg], ["Laura"])
        self.assertEqual(seg[0]["horas"], 25)

    def test_compra_directa_vieja_no_es_seguimiento_de_credito(self):
        event(self.conn, 1, "compra_directa", 1, minutes_ago=30 * 60)
        self.assertEqual(self.board()["seguimiento"], [])

    def test_semaforo_de_espera(self):
        event(self.conn, 1, "compra_directa", 1, minutes_ago=5)
        event(self.conn, 2, "compra_directa", 1, minutes_ago=dashboard.ESPERA_ALERTA_MIN)
        event(self.conn, 3, "compra_directa", 1, minutes_ago=dashboard.ESPERA_TARDE_MIN)
        por_chat = {c["chat_id"]: c["semaforo"] for c in self.board()["bandeja"]}
        self.assertEqual(por_chat, {"1": "ok", "2": "alerta", "3": "tarde"})

    def test_espera_en_minutos(self):
        event(self.conn, 1, "compra_directa", 1, minutes_ago=45)
        self.assertEqual(self.board()["bandeja"][0]["espera_min"], 45)


class Calendario(DashboardTestCase):
    def test_visitas_aparecen_en_el_tablero(self):
        db.create_cita(self.conn, chat_id=1, cliente="Laura", producto="iPhone 13",
                       propuesta="mañana a las 3", cuando="2026-12-01T15:00")
        citas = self.board()["citas"]
        self.assertEqual(len(citas), 1)
        self.assertEqual((citas[0]["cliente"], citas[0]["estado"]), ("Laura", "por_confirmar"))

    def test_visitas_canceladas_siguen_en_el_calendario_marcadas(self):
        cid = db.create_cita(self.conn, chat_id=1, cliente="Laura", producto=None, propuesta="x", cuando=None)
        db.set_cita_estado(self.conn, cid, "cancelada")
        self.assertEqual([c["estado"] for c in self.board()["citas"]], ["cancelada"])

    def test_visitas_con_fecha_van_antes_que_las_sin_fecha(self):
        db.create_cita(self.conn, chat_id=1, cliente="Sin fecha", producto=None, propuesta="pronto", cuando=None)
        db.create_cita(self.conn, chat_id=2, cliente="Con fecha", producto=None, propuesta="x",
                       cuando="2026-12-02T10:00")
        self.assertEqual([c["cliente"] for c in self.board()["citas"]], ["Con fecha", "Sin fecha"])

    def test_base_sin_tabla_de_citas_no_falla(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE eventos (id INTEGER)")
        self.assertEqual(dashboard.listar_citas(conn), [])
        conn.close()


class AccionesDeVisita(DashboardTestCase):
    def cita(self, cuando="2026-12-01T15:00"):
        return db.create_cita(self.conn, chat_id=1, cliente="Laura", producto="iPad",
                              propuesta="mañana", cuando=cuando)

    def test_confirmar_desde_el_dashboard(self):
        cid = self.cita()
        code, _ = dashboard.accion_cita(self.tmp.name, cid, {"accion": "confirmar"})
        self.assertEqual(code, 200)
        cita = db.get_cita(self.conn, cid)
        self.assertEqual((cita["estado"], cita["notificacion"]), ("confirmada", "confirmada"))

    def test_confirmar_visita_sin_fecha_asignando_horario(self):
        cid = self.cita(cuando=None)
        code, _ = dashboard.accion_cita(self.tmp.name, cid, {"accion": "confirmar"})
        self.assertEqual(code, 400)
        code2, _ = dashboard.accion_cita(self.tmp.name, cid, {"accion": "confirmar", "cuando": "2026-12-04T11:00"})
        self.assertEqual(code2, 200)
        cita = db.get_cita(self.conn, cid)
        self.assertEqual((cita["estado"], cita["cuando"], cita["notificacion"]),
                         ("confirmada", "2026-12-04T11:00", "confirmada"))

    def test_visita_ya_confirmada_no_se_confirma_dos_veces_sin_nueva_hora(self):
        cid = self.cita()
        dashboard.accion_cita(self.tmp.name, cid, {"accion": "confirmar"})
        code, _ = dashboard.accion_cita(self.tmp.name, cid, {"accion": "confirmar"})
        self.assertEqual(code, 409)

    def test_cancelar_desde_el_dashboard(self):
        cid = self.cita()
        code, resp = dashboard.accion_cita(self.tmp.name, cid, {"accion": "cancelar", "motivo": "  se dañó  "})
        self.assertEqual(code, 200)
        cita = db.get_cita(self.conn, cid)
        self.assertEqual((cita["estado"], cita["motivo"], cita["notificacion"]), ("cancelada", "se dañó", "cancelada"))

    def test_aplazar_desde_el_dashboard(self):
        cid = self.cita()
        code, _ = dashboard.accion_cita(self.tmp.name, cid, {"accion": "aplazar", "cuando": "2026-12-03T09:00:00"})
        self.assertEqual(code, 200)
        cita = db.get_cita(self.conn, cid)
        self.assertEqual((cita["cuando"], cita["notificacion"]), ("2026-12-03T09:00:00", "aplazada"))

    def test_fecha_invalida_no_cambia_nada(self):
        cid = self.cita()
        code, _ = dashboard.accion_cita(self.tmp.name, cid, {"accion": "aplazar", "cuando": "mañana"})
        self.assertEqual(code, 400)
        self.assertEqual(db.get_cita(self.conn, cid)["cuando"], "2026-12-01T15:00")

    def test_visita_cancelada_no_se_vuelve_a_cancelar(self):
        cid = self.cita()
        dashboard.accion_cita(self.tmp.name, cid, {"accion": "cancelar"})
        code, _ = dashboard.accion_cita(self.tmp.name, cid, {"accion": "aplazar", "cuando": "2026-12-03T09:00"})
        self.assertEqual(code, 409)

    def test_visita_inexistente(self):
        code, _ = dashboard.accion_cita(self.tmp.name, 999, {"accion": "cancelar"})
        self.assertEqual(code, 404)

    def test_no_se_aplaza_a_una_hora_ocupada(self):
        db.create_cita(self.conn, chat_id=2, cliente="Otro", producto=None, propuesta="x", cuando="2026-12-03T09:00")
        ocupada = db.create_cita(self.conn, chat_id=3, cliente="Ana", producto=None, propuesta="x",
                                 cuando="2026-12-03T09:30")
        db.set_cita_estado(self.conn, ocupada, "confirmada")
        cid = self.cita()
        code, resp = dashboard.accion_cita(self.tmp.name, cid, {"accion": "aplazar", "cuando": "2026-12-03T09:45:00"})
        self.assertEqual(code, 409)
        self.assertIn("Elige otra hora", resp["error"])

    def test_accion_desconocida(self):
        code, _ = dashboard.accion_cita(self.tmp.name, self.cita(), {"accion": "borrar"})
        self.assertEqual(code, 400)


class AccionesDeCredito(DashboardTestCase):
    def test_contactar_actualiza_estado_y_quita_de_seguimiento(self):
        event(self.conn, 10, "credito_aprobado", 1, minutes_ago=26 * 60, cliente="Andrés", producto="Lenovo IdeaPad 15")
        self.assertEqual(len(self.board()["seguimiento"]), 1)
        code, _ = dashboard.accion_credito(self.tmp.name, 10, {"accion": "contactar"})
        self.assertEqual(code, 200)
        b = self.board()
        self.assertEqual(b["creditos"][0]["credito_estado"], "contactado")
        self.assertEqual(b["indicadores"]["creditos_por_contactar"], 0)
        self.assertEqual(b["seguimiento"], [])

    def test_agendar_credito_crea_cita_confirmada_y_encola_aviso(self):
        event(self.conn, 10, "credito_aprobado", 1, cliente="Andrés", producto="Lenovo IdeaPad 15")
        code, resp = dashboard.accion_credito(self.tmp.name, 10, {"accion": "agendar", "cuando": "2026-12-02T14:00"})
        self.assertEqual(code, 200)
        cita = db.get_cita(self.conn, resp["cita_id"])
        self.assertEqual((cita["estado"], cita["notificacion"], cita["cuando"]),
                         ("confirmada", "confirmada", "2026-12-02T14:00"))
        b = self.board()
        self.assertEqual(b["creditos"][0]["credito_estado"], "agendado")
        self.assertEqual(b["creditos"][0]["cita_cuando"], "2026-12-02T14:00")

    def test_descartar_credito_lo_saca_de_pendientes_y_bandeja(self):
        event(self.conn, 10, "credito_aprobado", 1, cliente="Andrés", producto="Lenovo IdeaPad 15")
        code, _ = dashboard.accion_credito(self.tmp.name, 10, {"accion": "descartar", "motivo": "desistió"})
        self.assertEqual(code, 200)
        b = self.board()
        self.assertEqual(b["creditos"], [])
        self.assertEqual(b["bandeja"], [])
        self.assertEqual(b["indicadores"]["creditos_aprobados"], 1)

    def test_cliente_sin_credito_da_404(self):
        event(self.conn, 10, "compra_directa", 1, cliente="Daniela")
        code, _ = dashboard.accion_credito(self.tmp.name, 10, {"accion": "contactar"})
        self.assertEqual(code, 404)


class AccionesDeBandeja(DashboardTestCase):
    def test_marcar_atendido_mueve_de_bandeja_a_atendidos(self):
        event(self.conn, 50, "compra_directa", 1, cliente="Carlos", producto="iPhone 13")
        self.assertEqual(len(self.board()["bandeja"]), 1)
        self.assertEqual(len(self.board()["atendidos"]), 0)

        code, resp = dashboard.accion_bandeja(self.tmp.name, 50, {"accion": "atender"})
        self.assertEqual(code, 200)

        b = self.board()
        self.assertEqual(len(b["bandeja"]), 0)
        self.assertEqual(len(b["atendidos"]), 1)
        self.assertEqual(str(b["atendidos"][0]["chat_id"]), "50")
        self.assertEqual(b["atendidos"][0]["estado"], "Atendido por el asesor")
        self.assertEqual(b["indicadores"]["atendidos_humano"], 1)

    def test_reabrir_caso_atendido_vuelve_a_bandeja(self):
        event(self.conn, 50, "compra_directa", 1, cliente="Carlos")
        dashboard.accion_bandeja(self.tmp.name, 50, {"accion": "atender"})
        self.assertEqual(len(self.board()["bandeja"]), 0)

        code, resp = dashboard.accion_bandeja(self.tmp.name, 50, {"accion": "reabrir"})
        self.assertEqual(code, 200)

        b = self.board()
        self.assertEqual(len(b["bandeja"]), 1)
        self.assertEqual(len(b["atendidos"]), 0)

    def test_descartar_caso_lo_elimina_de_ambas_listas(self):
        event(self.conn, 50, "compra_directa", 1, cliente="Carlos")
        code, resp = dashboard.accion_bandeja(self.tmp.name, 50, {"accion": "descartar"})
        self.assertEqual(code, 200)

        b = self.board()
        self.assertEqual(len(b["bandeja"]), 0)
        self.assertEqual(len(b["atendidos"]), 0)

    def test_cita_confirmada_mueve_automaticamente_a_atendidos(self):
        event(self.conn, 60, "credito_consulta", 1, cliente="Laura", producto="Xiaomi")
        cid = db.create_cita(self.conn, chat_id=60, cliente="Laura", producto="Xiaomi", propuesta="mañana", cuando="2026-12-05T10:00")
        db.set_cita_estado(self.conn, cid, "confirmada")

        b = self.board()
        self.assertEqual(len(b["bandeja"]), 0)
        self.assertEqual(len(b["atendidos"]), 1)
        self.assertIn("Cita confirmada en agenda", b["atendidos"][0]["estado"])


class DescarteQueSeReabre(DashboardTestCase):
    def preparar(self, descarto_en):
        db.set_bandeja_estado(self.conn, "1", "descartado")
        self.conn.execute("UPDATE bandeja_gestion SET cambiado = ? WHERE chat_id = '1'", (descarto_en,))
        self.conn.commit()

    def test_descarte_se_mantiene_sin_mensajes_nuevos(self):
        event(self.conn, 1, "compra_directa", 1, minutes_ago=30)
        self.preparar(NOW - 60 * 10)
        self.assertEqual(self.board()["bandeja"], [])

    def test_cliente_que_vuelve_a_escribir_reaparece(self):
        event(self.conn, 1, "compra_directa", 1, minutes_ago=30)
        self.preparar(NOW - 60 * 10)
        event(self.conn, 1, "compra_directa", 1, minutes_ago=2)
        self.assertEqual([c["cliente"] for c in self.board()["bandeja"]], ["Laura"])

    def test_credito_descartado_reaparece_con_mensaje_nuevo(self):
        event(self.conn, 1, "credito_aprobado", 1, minutes_ago=30)
        db.set_credito_estado(self.conn, "1", "descartado")
        self.conn.execute("UPDATE creditos_gestion SET cambiado = ? WHERE chat_id = '1'", (NOW - 600,))
        self.conn.commit()
        self.assertEqual(self.board()["bandeja"], [])
        event(self.conn, 1, "credito_aprobado", 1, minutes_ago=1)
        self.assertEqual(len(self.board()["bandeja"]), 1)


class EstadoDelBot(unittest.TestCase):
    def test_lock_inexistente_o_pid_muerto_es_bot_detenido(self):
        self.assertFalse(dashboard.bot_running("/ruta/que/no/existe"))
        with tempfile.NamedTemporaryFile("w", delete=False) as f:
            f.write("999999999")
        self.addCleanup(os.unlink, f.name)
        self.assertFalse(dashboard.bot_running(f.name))

    def test_pid_vivo_de_otro_programa_no_cuenta_como_bot(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as f:
            f.write(str(os.getpid()))  # este proceso es unittest, no bot.py
        self.addCleanup(os.unlink, f.name)
        self.assertFalse(dashboard.bot_running(f.name))


class Servidor(DashboardTestCase):
    def setUp(self):
        super().setUp()
        handler = type("H", (dashboard.Handler,), {"db_path": self.tmp.name})
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=5) as r:
            return r.status, r.headers.get("Content-Type"), r.read()

    def post(self, path, payload):
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())

    def test_api_devuelve_json_con_la_bandeja(self):
        event(self.conn, 1, "compra_directa", 1, minutes_ago=1, mensaje="<script>x</script>")
        status, ctype, body = self.get("/api/tablero?periodo=hoy")
        self.assertEqual(status, 200)
        self.assertIn("application/json", ctype)
        data = json.loads(body)
        self.assertEqual(data["bandeja"][0]["mensaje"], "<script>x</script>")  # la página lo escapa
        self.assertIn("bot_activo", data)

    def test_post_credito_y_cita_por_http(self):
        event(self.conn, 77, "credito_aprobado", 1, minutes_ago=1, cliente="Andrés")
        status, data = self.post("/api/creditos/77", {"accion": "agendar", "cuando": "2026-12-05T10:00"})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        status2, _ = self.post(f"/api/citas/{data['cita_id']}", {"accion": "cancelar", "motivo": "cambio"})
        self.assertEqual(status2, 200)

    def test_periodo_invalido_usa_hoy(self):
        _, _, body = self.get("/api/tablero?periodo=xyz")
        self.assertEqual(json.loads(body)["periodo"], "hoy")

    def test_pagina_principal(self):
        status, ctype, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"/api/tablero", body)

    def test_ruta_desconocida_da_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/../data.sqlite")
        self.assertEqual(ctx.exception.code, 404)
        ctx.exception.close()


if __name__ == "__main__":
    unittest.main()
