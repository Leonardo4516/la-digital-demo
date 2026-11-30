"""Dashboard administrativo de la demo: muestra solo lo que necesita a un asesor.

Lee data.sqlite en modo solo lectura para armar el tablero, y escribe únicamente
las acciones del asesor desde el panel (confirmar, aplazar o cancelar visitas, y
gestionar créditos aprobados). Los avisos al cliente los envía el bot por Telegram.

Uso:
    python dashboard.py        y abre http://127.0.0.1:8000

Variables de entorno:
  DB_PATH         ruta del archivo SQLite (opcional, la misma que usa el bot)
  DASHBOARD_PORT  puerto local (opcional, por defecto 8000)

Solo escucha en 127.0.0.1: los datos de clientes no salen del computador.
"""
import json
import os
import sqlite3
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import db
import gerencia
from bot import CAPACIDAD_VISITAS_HORA, HORA_FIN, HORA_INICIO, INTENT_LABEL, INTENT_PRIO, LOCK_PATH

HOST = "127.0.0.1"
PORT = int(os.environ.get("DASHBOARD_PORT", "8000"))
PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard.html")
LOGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.svg")

# Intenciones que necesitan a una persona. El resto lo resuelve el asistente
# o no tiene intención clara, y solo se cuenta en los indicadores.
HUMAN_INTENTS = ("credito_aprobado", "compra_directa", "credito_consulta", "soporte")
PERIODS = {"hoy": None, "7d": 7 * 86400, "todo": 0}

# Supuestos editables. El tiempo por consulta es una estimación, no un dato medido.
AHORRO_MIN_POR_RESPUESTA = float(os.environ.get("AHORRO_MIN_POR_RESPUESTA", "3"))
SEGUIMIENTO_HORAS = 24          # crédito aprobado sin nuevo mensaje después de esto
ESPERA_ALERTA_MIN = 30          # cliente esperando a un asesor: amarillo
ESPERA_TARDE_MIN = 120          # cliente esperando a un asesor: rojo
SIN_RESPUESTA_MAX = 10          # mensajes sin intención clara que se listan

ORDEN_CREDITO = {"pendiente": 0, "contactado": 1, "agendado": 2}


def period_start(period, now=None):
    """Epoch desde el que se cuentan los eventos del periodo."""
    now = time.time() if now is None else now
    if period == "todo":
        return 0
    if period == "7d":
        return now - PERIODS["7d"]
    t = time.localtime(now)  # "hoy" es desde la medianoche local
    return time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))


def open_readonly(path):
    """Abre la base sin poder modificarla. None si todavía no existe."""
    if not os.path.exists(path):
        return None
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def bot_running(lock_path=LOCK_PATH):
    """True si el PID guardado en bot.lock corresponde a un bot.py vivo."""
    try:
        with open(lock_path) as f:
            pid = int(f.read().strip())
    except (OSError, ValueError):
        return False
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return b"bot.py" in f.read()
    except OSError:
        pass
    try:  # sistemas sin /proc
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def listar_citas(conn):
    """Todas las visitas para el calendario, también las canceladas. Vacío si la base aún no tiene la tabla."""
    try:
        rows = conn.execute(
            "SELECT * FROM citas ORDER BY cuando IS NULL, cuando, creado"
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    return [{"id": r["id"], "chat_id": r["chat_id"], "cliente": r["cliente"] or "Cliente",
             "producto": r["producto"], "propuesta": r["propuesta"], "cuando": r["cuando"],
             "estado": r["estado"], "motivo": r["motivo"], "creado": r["creado"]} for r in rows]


def accion_cita(path, cita_id, datos):
    """Confirma, cancela o aplaza una visita desde el dashboard. Devuelve (código HTTP, respuesta)."""
    conn = db.connect(path)
    try:
        cita = db.get_cita(conn, cita_id)
        if cita is None:
            return 404, {"error": "Esa visita no existe."}
        if cita["estado"] == "cancelada":
            return 409, {"error": "La visita ya está cancelada."}
        accion = datos.get("accion")
        if accion == "confirmar":
            cuando_nuevo = datos.get("cuando")
            if cita["estado"] == "confirmada" and not cuando_nuevo:
                return 409, {"error": "La visita ya está confirmada."}
            cuando = cuando_nuevo or cita["cuando"]
            try:
                datetime.fromisoformat(cuando)
            except (TypeError, ValueError):
                return 400, {"error": "Elige la fecha y hora para confirmar la visita."}
            if db.visitas_en_la_hora(conn, cuando, excepto_id=cita_id) >= CAPACIDAD_VISITAS_HORA:
                return 409, {"error": "Ese horario ya tiene una visita. Elige otra hora."}
            db.confirmar_cita(conn, cita_id, cuando)
            return 200, {"ok": True, "mensaje": "Visita confirmada. El cliente recibirá la confirmación en segundos."}
        if accion == "cancelar":
            motivo = str(datos.get("motivo") or "").strip()[:200] or None
            db.cancelar_cita(conn, cita_id, motivo)
            return 200, {"ok": True, "mensaje": "Visita cancelada. El cliente recibirá el aviso en segundos."}
        if accion == "aplazar":
            cuando = datos.get("cuando")
            try:
                datetime.fromisoformat(cuando)
            except (TypeError, ValueError):
                return 400, {"error": "Indica la nueva fecha y hora."}
            if db.visitas_en_la_hora(conn, cuando, excepto_id=cita_id) >= CAPACIDAD_VISITAS_HORA:
                return 409, {"error": "Ese horario ya tiene una visita. Elige otra hora."}
            db.aplazar_cita(conn, cita_id, cuando)
            return 200, {"ok": True, "mensaje": "Visita aplazada. El cliente recibirá el aviso en segundos."}
        return 400, {"error": "Acción no válida."}
    finally:
        conn.close()


def accion_credito(path, chat_id, datos):
    """Gestiona un crédito aprobado desde el panel: contactar, agendar o descartar."""
    chat_id = str(chat_id)
    conn = db.connect(path)
    try:
        ev = conn.execute(
            "SELECT * FROM eventos WHERE chat_id = ? AND intencion = 'credito_aprobado' ORDER BY creado DESC LIMIT 1",
            (chat_id,),
        ).fetchone()
        if ev is None:
            return 404, {"error": "Ese cliente no tiene un crédito registrado."}
        accion = datos.get("accion")
        if accion == "contactar":
            db.set_credito_estado(conn, chat_id, "contactado")
            return 200, {"ok": True, "mensaje": "Crédito marcado como contactado."}
        if accion == "agendar":
            cuando = datos.get("cuando")
            try:
                datetime.fromisoformat(cuando)
            except (TypeError, ValueError):
                return 400, {"error": "Indica la fecha y hora para agendar."}
            gestion = db.get_credito_gestion(conn, chat_id)
            cita_previa = gestion["cita_id"] if gestion else None
            if db.visitas_en_la_hora(conn, cuando, excepto_id=cita_previa) >= CAPACIDAD_VISITAS_HORA:
                return 409, {"error": "Ese horario ya tiene una visita. Elige otra hora."}
            existente = db.get_cita(conn, cita_previa) if cita_previa else None
            if existente and existente["estado"] != "cancelada":
                db.aplazar_cita(conn, cita_previa, cuando)
                cita_id = cita_previa
            else:
                cita_id = db.create_cita(
                    conn,
                    chat_id=chat_id,
                    cliente=ev["cliente"] or "Cliente",
                    producto=ev["producto"],
                    propuesta="Entrega / cierre de crédito aprobado",
                    cuando=cuando,
                )
                db.confirmar_cita(conn, cita_id, cuando)
            db.set_credito_estado(conn, chat_id, "agendado", cita_id=cita_id)
            return 200, {"ok": True, "cita_id": cita_id, "mensaje": "Cita agendada en el calendario. El cliente recibirá la confirmación en segundos."}
        if accion == "descartar":
            nota = str(datos.get("motivo") or "").strip()[:200] or None
            db.set_credito_estado(conn, chat_id, "descartado", nota=nota)
            return 200, {"ok": True, "mensaje": "Crédito descartado."}
        return 400, {"error": "Acción no válida."}
    finally:
        conn.close()


def accion_bandeja(path, chat_id, datos):
    """Marca un caso de la bandeja como atendido, reabierto o descartado."""
    chat_id = str(chat_id)
    conn = db.connect(path)
    try:
        accion = datos.get("accion")
        nota = str(datos.get("motivo") or datos.get("nota") or "").strip()[:200] or None
        if accion in ("atender", "resolver"):
            db.set_bandeja_estado(conn, chat_id, "atendido", nota=nota)
            return 200, {"ok": True, "mensaje": "Caso marcado como atendido."}
        if accion == "reabrir":
            db.set_bandeja_estado(conn, chat_id, "pendiente", nota=nota)
            return 200, {"ok": True, "mensaje": "Caso reabierto: volvió a la lista de espera."}
        if accion == "descartar":
            db.set_bandeja_estado(conn, chat_id, "descartado", nota=nota)
            return 200, {"ok": True, "mensaje": "Caso descartado."}
        return 400, {"error": "Acción no válida."}
    finally:
        conn.close()


def resumen_gerencia(conn, period):
    """Conversión, temperatura y atribución para la vista Gerencia. Vacío si la base aún no tiene las tablas."""
    vacio = {
        "conversion": {"chats": 0, "ventas": 0, "tasa": 0.0, "meta": gerencia.META_CONVERSION,
                       "base": gerencia.BASE_CONVERSION, "ventas_para_meta": 0, "valor": 0},
        "temperaturas": {"caliente": 0, "tibio": 0, "frio": 0},
        "etapas": {e: 0 for e in db.ETAPAS},
        "atribucion": [], "clientes": [], "ventas_recientes": [],
    }
    if conn is None:
        return vacio
    try:
        return gerencia.resumen(conn, period_start(period))
    except sqlite3.OperationalError:
        return vacio


def accion_venta(path, datos):
    """Registra una venta cerrada en caja."""
    chat_id = str(datos.get("chat_id") or "")
    try:
        valor = int(datos.get("valor"))
    except (TypeError, ValueError):
        return 400, {"error": "Indica el valor de la venta en pesos."}
    if valor <= 0:
        return 400, {"error": "El valor de la venta debe ser mayor que cero."}
    conn = db.connect(path)
    try:
        if db.get_ficha(conn, chat_id) is None:
            return 404, {"error": "No encuentro a ese cliente."}
        producto = str(datos.get("producto") or "").strip()[:80] or None
        db.registrar_venta(conn, chat_id, valor, producto)
        return 200, {"ok": True, "mensaje": "Venta registrada."}
    finally:
        conn.close()


def accion_campana(path, nombre, datos):
    """Guarda lo que costó una campaña, para calcular el costo por venta."""
    try:
        costo = int(datos.get("costo"))
    except (TypeError, ValueError):
        return 400, {"error": "Indica el costo en pesos."}
    if costo < 0:
        return 400, {"error": "El costo no puede ser negativo."}
    conn = db.connect(path)
    try:
        db.set_campana_costo(conn, nombre[:40], costo)
        return 200, {"ok": True, "mensaje": "Costo guardado."}
    finally:
        conn.close()


def _descartado_vigente(gestion, ultimo):
    """Un descarte solo vale para los mensajes anteriores a él. Si el cliente vuelve a escribir, reaparece."""
    return (gestion or {}).get("estado") == "descartado" and ultimo <= ((gestion or {}).get("cambiado") or 0)


def build_board(conn, period="hoy", now=None):
    """Arma los datos del tablero. conn puede ser None si la base no existe."""
    now = time.time() if now is None else now
    since = period_start(period, now)
    board = {
        "generado": now,
        "periodo": period,
        "indicadores": {"conversaciones": 0, "mensajes": 0, "automaticas": 0,
                        "pendientes": 0, "creditos_por_contactar": 0, "creditos_aprobados": 0},
        "fuera_de_bandeja": {},
        "por_intencion": [],
        "bandeja": [],
        "atendidos": [],
        "creditos": [],
        "sin_respuesta": [],
        "seguimiento": [],
        "citas": [],
        "horarios": {"inicio": HORA_INICIO, "fin": HORA_FIN, "capacidad": CAPACIDAD_VISITAS_HORA},
        "ahorro": {"minutos": 0, "minutos_por_respuesta": AHORRO_MIN_POR_RESPUESTA},
    }
    if conn is None:
        return board

    events = conn.execute(
        "SELECT * FROM eventos WHERE creado >= ? ORDER BY creado", (since,)
    ).fetchall()
    gestion_creditos = db.listar_creditos_gestion(conn)
    gestion_bandeja = db.listar_bandeja_gestion(conn)
    citas = listar_citas(conn)
    citas_por_id = {c["id"]: c for c in citas}
    citas_por_chat = {}
    for c in citas:
        if c["estado"] == "confirmada":
            cid = c["chat_id"]
            citas_por_chat.setdefault(cid, []).append(c)
            citas_por_chat.setdefault(str(cid), []).append(c)

    cards = {}
    creditos_evento = {}
    for e in events:
        chat = e["chat_id"]
        card = cards.setdefault(chat, {"principal": None, "ultimo": 0, "mensajes": 0, "intenciones": set()})
        card["ultimo"] = max(card["ultimo"], e["creado"])
        card["mensajes"] += 1
        if e["intencion"] == "credito_aprobado":
            creditos_evento[chat] = e
            g_cred = gestion_creditos.get(chat) or gestion_creditos.get(str(chat)) or {}
            if _descartado_vigente(g_cred, e["creado"]):
                continue
        if e["intencion"] in HUMAN_INTENTS:
            card["intenciones"].add(e["intencion"])
            best = card["principal"]
            # La intención más urgente manda; a igual prioridad, la más reciente
            if best is None or (e["prioridad"], -e["creado"]) <= (best["prioridad"], -best["creado"]):
                card["principal"] = e
        else:
            fuera = board["fuera_de_bandeja"]
            fuera[e["intencion"]] = fuera.get(e["intencion"], 0) + 1

    for chat, card in cards.items():
        e = card["principal"]
        if e is None:
            continue
        contacto_directo = "credito_aprobado" in card["intenciones"]
        cred_info = gestion_creditos.get(chat) or gestion_creditos.get(str(chat)) or {}
        cred_estado = cred_info.get("estado", "pendiente")
        band_info = gestion_bandeja.get(chat) or gestion_bandeja.get(str(chat)) or {}
        band_estado = band_info.get("estado", "pendiente")

        if _descartado_vigente(band_info, card["ultimo"]) or (contacto_directo and _descartado_vigente(cred_info, card["ultimo"])):
            continue
        if band_estado == "descartado":
            band_estado = "pendiente"  # descarte anterior: el cliente volvió a escribir
        if cred_estado == "descartado":
            cred_estado = "pendiente"

        reabierto_expresamente = (band_info.get("estado") == "pendiente" and band_info.get("cambiado") is not None)
        citas_cliente = citas_por_chat.get(chat) or citas_por_chat.get(str(chat)) or []
        es_atendido = False

        resuelto_en_bandeja = (band_info.get("resuelto_en") or band_info.get("cambiado") or 0) if band_estado == "atendido" else 0
        resuelto_en_credito = (cred_info.get("cambiado") or 0) if (contacto_directo and cred_estado in ("contactado", "agendado")) else 0
        citas_conf = [c for c in citas_cliente if c.get("cuando")]
        resuelto_en_cita = max([(c.get("cambiado") or c.get("creado") or 0) for c in citas_conf], default=0)

        if not reabierto_expresamente and resuelto_en_bandeja >= card["ultimo"]:
            es_atendido = True
            estado = band_info.get("nota") or "Atendido por el asesor"
        elif not reabierto_expresamente and resuelto_en_credito >= card["ultimo"]:
            es_atendido = True
            estado = "Contactado por el asesor" if cred_estado == "contactado" else "Cita de crédito agendada"
        elif not reabierto_expresamente and resuelto_en_cita >= card["ultimo"] and citas_conf:
            ultima_cita = max(citas_conf, key=lambda c: c["cuando"])
            es_atendido = True
            estado = f"Cita confirmada en agenda ({ultima_cita['cuando'][:10]} {ultima_cita['cuando'][11:16]})"
        elif contacto_directo:
            estado = "Esperando contacto directo del asesor"
        else:
            estado = "En espera de atención del asesor"

        espera_min = max(0, int((now - card["ultimo"]) // 60))
        semaforo = "tarde" if espera_min >= ESPERA_TARDE_MIN else "alerta" if espera_min >= ESPERA_ALERTA_MIN else "ok"
        cliente = e["cliente"] or "Cliente"
        if contacto_directo and cred_estado == "pendiente" and espera_min >= SEGUIMIENTO_HORAS * 60 and not es_atendido:
            board["seguimiento"].append({
                "chat_id": chat, "cliente": cliente, "producto": e["producto"],
                "horas": espera_min // 60,
            })
        target_list = board["atendidos"] if es_atendido else board["bandeja"]
        target_list.append({
            "chat_id": chat,
            "cliente": cliente,
            "usuario": e["usuario"] or "",
            "intencion": e["intencion"],
            "etiqueta": INTENT_LABEL.get(e["intencion"], e["intencion"]),
            "prioridad": e["prioridad"] or INTENT_PRIO.get(e["intencion"], 3),
            "producto": e["producto"],
            "probabilidad": e["probabilidad"],
            "resumen": e["resumen"],
            "mensaje": e["mensaje"],
            "ultimo": card["ultimo"],
            "mensajes": card["mensajes"],
            "espera_min": espera_min,
            "semaforo": semaforo,
            # Otras intenciones importantes del mismo cliente, más urgentes primero
            "tambien": [INTENT_LABEL.get(i, i) for i in sorted(
                card["intenciones"] - {e["intencion"]}, key=lambda i: (INTENT_PRIO.get(i, 3), i))],
            "contacto_directo": contacto_directo,
            "credito_estado": cred_estado if contacto_directo else None,
            "estado": estado,
            "atendido": es_atendido,
        })

    for chat, ev in creditos_evento.items():
        cred_info = gestion_creditos.get(chat, {})
        card = cards[chat]
        if _descartado_vigente(cred_info, card["ultimo"]):
            continue
        cred_estado = cred_info.get("estado", "pendiente")
        if cred_estado == "descartado":
            cred_estado = "pendiente"
        espera_min = max(0, int((now - card["ultimo"]) // 60))
        semaforo = "tarde" if espera_min >= ESPERA_TARDE_MIN else "alerta" if espera_min >= ESPERA_ALERTA_MIN else "ok"
        cita_asoc = citas_por_id.get(cred_info.get("cita_id"))
        cita_cuando = cita_asoc["cuando"] if cita_asoc and cita_asoc["estado"] != "cancelada" else None
        board["creditos"].append({
            "chat_id": chat,
            "cliente": ev["cliente"] or "Cliente",
            "usuario": ev["usuario"] or "",
            "producto": ev["producto"],
            "probabilidad": ev["probabilidad"],
            "resumen": ev["resumen"],
            "mensaje": ev["mensaje"],
            "ultimo": card["ultimo"],
            "espera_min": espera_min,
            "semaforo": semaforo,
            "credito_estado": cred_estado,
            "cita_id": cred_info.get("cita_id") if cita_cuando else None,
            "cita_cuando": cita_cuando,
        })

    # Prioridad, luego probabilidad, luego el que más espera
    board["bandeja"].sort(key=lambda c: (c["prioridad"], -(c["probabilidad"] or 0), c["ultimo"]))
    board["atendidos"].sort(key=lambda c: -c["ultimo"])
    board["creditos"].sort(key=lambda c: (ORDEN_CREDITO.get(c["credito_estado"], 9), c["ultimo"]))
    board["seguimiento"].sort(key=lambda s: -s["horas"])

    # Mensajes que el asistente no entendió: son la lista de qué automatizar después
    board["sin_respuesta"] = [
        {"cliente": e["cliente"] or "Cliente", "mensaje": e["mensaje"], "creado": e["creado"]}
        for e in reversed([e for e in events if e["intencion"] == "otro"])
    ][:SIN_RESPUESTA_MAX]

    board["fuera_de_bandeja"] = sorted(
        ({"intencion": k, "etiqueta": INTENT_LABEL.get(k, k), "total": v}
         for k, v in board["fuera_de_bandeja"].items()),
        key=lambda f: -f["total"],
    )

    counts = {}
    for e in events:
        counts[e["intencion"]] = counts.get(e["intencion"], 0) + 1
    board["por_intencion"] = sorted(
        ({"intencion": k, "etiqueta": INTENT_LABEL.get(k, k), "total": v,
          "asesor": k in HUMAN_INTENTS} for k, v in counts.items()),
        key=lambda f: -f["total"],
    )

    ind = board["indicadores"]
    ind["mensajes"] = len(events)
    ind["conversaciones"] = len({e["chat_id"] for e in events})
    ind["automaticas"] = sum(1 for e in events if e["atendido_por_asistente"])
    ind["pendientes"] = len(board["bandeja"])
    ind["atendidos_humano"] = len(board["atendidos"])
    ind["creditos_por_contactar"] = sum(1 for c in board["creditos"] if c["credito_estado"] == "pendiente")
    ind["creditos_aprobados"] = len(creditos_evento)
    board["ahorro"]["minutos"] = round(ind["automaticas"] * AHORRO_MIN_POR_RESPUESTA)
    board["citas"] = citas
    return board


CAMBIOS_COND = threading.Condition()
_MONITOR_INICIADO = False


def db_firma(path):
    """Huella rápida de los cambios en SQLite y estado del bot para empujar eventos en tiempo real."""
    vivo = bot_running()
    conn = open_readonly(path)
    if conn is None:
        return (vivo, None)
    try:
        ev = conn.execute("SELECT COUNT(*), COALESCE(MAX(id), 0) FROM eventos").fetchone()
        ci = conn.execute("SELECT COUNT(*), COALESCE(MAX(id), 0), COALESCE(MAX(cambiado), 0) FROM citas").fetchone()
        try:
            cr = conn.execute("SELECT COUNT(*), COALESCE(MAX(cambiado), 0) FROM creditos_gestion").fetchone()
            cr_t = (cr[0], cr[1])
        except sqlite3.OperationalError:
            cr_t = (0, 0)
        return (vivo, (ev[0], ev[1]), (ci[0], ci[1], ci[2]), cr_t)
    except sqlite3.Error:
        return (vivo, None)
    finally:
        conn.close()


def _notificar_cambios():
    with CAMBIOS_COND:
        CAMBIOS_COND.notify_all()


def iniciar_monitor(path=None, intervalo=0.6):
    """Hilo en segundo plano que vigila la base y avisa a los navegadores conectados."""
    global _MONITOR_INICIADO
    if _MONITOR_INICIADO:
        return
    _MONITOR_INICIADO = True
    target = path or db.DB_PATH

    def _loop():
        ultima = db_firma(target)
        while True:
            time.sleep(intervalo)
            actual = db_firma(target)
            if actual != ultima:
                ultima = actual
                _notificar_cambios()

    t = threading.Thread(target=_loop, name="db-monitor", daemon=True)
    t.start()


class Handler(BaseHTTPRequestHandler):
    db_path = db.DB_PATH

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ("/", "/index.html"):
            try:
                with open(PAGE, "rb") as f:
                    self.reply(200, "text/html; charset=utf-8", f.read())
            except OSError:
                self.reply(500, "text/plain; charset=utf-8", "Falta dashboard.html".encode())
        elif url.path == "/api/tablero":
            period = parse_qs(url.query).get("periodo", ["hoy"])[0]
            if period not in PERIODS:
                period = "hoy"
            try:
                conn = open_readonly(self.db_path)
                try:
                    board = build_board(conn, period)
                finally:
                    if conn is not None:
                        conn.close()
            except sqlite3.Error as e:
                self.reply(500, "application/json", json.dumps({"error": f"Base de datos: {e}"}).encode())
                return
            board["bot_activo"] = bot_running()
            self.reply(200, "application/json", json.dumps(board, ensure_ascii=False).encode())
        elif url.path == "/api/gerencia":
            period = parse_qs(url.query).get("periodo", ["hoy"])[0]
            if period not in PERIODS:
                period = "hoy"
            conn = open_readonly(self.db_path)
            try:
                datos = resumen_gerencia(conn, period)
            finally:
                if conn is not None:
                    conn.close()
            self.reply(200, "application/json", json.dumps(datos, ensure_ascii=False).encode())
        elif url.path in ("/logo.svg", "/favicon.ico"):
            try:
                with open(LOGO, "rb") as f:
                    self.reply(200, "image/svg+xml", f.read())
            except OSError:
                self.reply(404, "text/plain; charset=utf-8", b"No encontrado")
        elif url.path == "/api/eventos":
            self.stream_eventos()
        else:
            self.reply(404, "text/plain; charset=utf-8", b"No encontrado")

    def stream_eventos(self):
        """Mantiene abierto un canal SSE y avisa al instante cuando cambia la base."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            self.wfile.write(b": conectado\n\n")
            self.wfile.flush()
            while True:
                with CAMBIOS_COND:
                    notificado = CAMBIOS_COND.wait(timeout=25)
                if notificado:
                    self.wfile.write(b"event: cambio\ndata: {}\n\n")
                else:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    def do_POST(self):
        """Gestiona visitas (/api/citas/<id>) y créditos (/api/creditos/<chat_id>)."""
        url = urlparse(self.path)
        es_cita = url.path.startswith("/api/citas/") and url.path[len("/api/citas/"):].isdigit()
        cred_raw = unquote(url.path[len("/api/creditos/"):]) if url.path.startswith("/api/creditos/") else ""
        es_credito = bool(cred_raw) and "/" not in cred_raw
        band_raw = unquote(url.path[len("/api/bandeja/"):]) if url.path.startswith("/api/bandeja/") else ""
        es_bandeja = bool(band_raw) and "/" not in band_raw
        es_venta = url.path == "/api/ventas"
        camp_raw = unquote(url.path[len("/api/campanas/"):]) if url.path.startswith("/api/campanas/") else ""
        es_campana = bool(camp_raw) and "/" not in camp_raw
        if not (es_cita or es_credito or es_bandeja or es_venta or es_campana):
            self.reply(404, "text/plain; charset=utf-8", b"No encontrado")
            return
        try:
            largo = int(self.headers.get("Content-Length", "0"))
            datos = json.loads(self.rfile.read(largo) or b"{}")
            if not isinstance(datos, dict):
                raise ValueError("se esperaba un objeto")
        except ValueError:
            self.reply(400, "application/json", json.dumps({"error": "Datos no válidos."}).encode())
            return
        if es_venta:
            code, resp = accion_venta(self.db_path, datos)
        elif es_campana:
            code, resp = accion_campana(self.db_path, camp_raw, datos)
        elif es_cita:
            code, resp = accion_cita(self.db_path, int(url.path[len("/api/citas/"):]), datos)
        elif es_credito:
            code, resp = accion_credito(self.db_path, cred_raw, datos)
        else:
            code, resp = accion_bandeja(self.db_path, band_raw, datos)
        if code == 200:
            _notificar_cambios()
        self.reply(code, "application/json", json.dumps(resp, ensure_ascii=False).encode())

    def reply(self, status, ctype, body):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # sin una línea por cada actualización automática
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True


def main():
    try:
        server = Server((HOST, PORT), Handler)
    except OSError as e:
        sys.exit(f"No se pudo abrir el puerto {PORT}: {e}. Usa DASHBOARD_PORT para cambiarlo.")
    iniciar_monitor(Handler.db_path)
    print(f"Dashboard en http://{HOST}:{PORT} (base: {Handler.db_path}). Ctrl+C para detener.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
