"""Prueba de carga: simula cientos de conversaciones sin usar Telegram ni Gemini.

Responde la pregunta del reto: ¿el sistema aguanta 120 a 200 chats diarios sin degradarse?
El bot procesa los mensajes uno a uno (un solo proceso que lee de Telegram), así que se
simula igual. Usa una base temporal (no toca data.sqlite) y cuenta los envíos en lugar de
mandarlos. Sin Gemini mide el sistema propio, no la respuesta de Google.

Uso:
    python3 prueba_carga.py              # 200 clientes, 6 mensajes cada uno
    python3 prueba_carga.py 500 8        # 500 clientes, 8 mensajes cada uno
"""
import os
import statistics
import sys
import tempfile
import time
from unittest import mock

import bot
import dashboard
import db
import gerencia

MENSAJES = [
    "¿Cuánto cuesta el iPhone 13?",
    "¿Tienen la HP 14 disponible?",
    "¿Aceptan Nequi para pagar?",
    "Quiero financiar el MacBook Air, ¿qué requisitos piden?",
    "¿Puedo pasar el viernes a ver el iPad a las 3 de la tarde?",
    "Quiero comprar el Samsung hoy mismo",
    "Ya me aprobaron el crédito del Lenovo",
    "¿A qué hora abren?",
]


def medir(funcion, veces=5):
    """Mejor tiempo, en milisegundos, de varias ejecuciones."""
    mejor = min(_cronometrar(funcion) for _ in range(veces))
    return round(mejor * 1000, 2)


def _cronometrar(funcion):
    t0 = time.perf_counter()
    funcion()
    return time.perf_counter() - t0


def correr(clientes=200, por_cliente=6):
    ruta = tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False).name
    enviados = []
    tiempos, errores = [], []

    conn = db.connect(ruta)
    bot.CONN = conn
    guardado = (bot.GEMINI_KEY, bot.ADVISOR_CHAT_ID, bot.GERENCIA_CHAT_ID)
    bot.GEMINI_KEY, bot.ADVISOR_CHAT_ID, bot.GERENCIA_CHAT_ID = "", "-100", ""
    try:
        with mock.patch.object(bot, "api_call", side_effect=lambda m, p: enviados.append(m) or True), \
                mock.patch.object(bot, "log", lambda m: None):
            inicio = time.perf_counter()
            for n in range(clientes):
                for k in range(por_cliente):
                    texto = MENSAJES[(n + k) % len(MENSAJES)]
                    msg = {"chat": {"id": 1000 + n}, "text": texto,
                           "from": {"first_name": f"Cliente{n}", "username": f"c{n}"}}
                    t0 = time.perf_counter()
                    try:
                        bot.handle_message(msg)
                    except Exception as e:  # noqa: BLE001
                        errores.append(f"{type(e).__name__}: {e}")
                    tiempos.append(time.perf_counter() - t0)
            total = time.perf_counter() - inicio

        fichas = conn.execute("SELECT count(*) FROM fichas").fetchone()[0]
        eventos = conn.execute("SELECT count(*) FROM eventos").fetchone()[0]
        tablero_ms = medir(lambda: dashboard.build_board(conn, "todo"))
        gerencia_ms = medir(lambda: gerencia.resumen(conn, 0))
        informe = gerencia.informe_texto(conn)
    finally:
        bot.GEMINI_KEY, bot.ADVISOR_CHAT_ID, bot.GERENCIA_CHAT_ID = guardado
        conn.close()
        os.unlink(ruta)

    tiempos.sort()
    n = len(tiempos)
    return {
        "clientes": clientes, "mensajes": n, "total_s": round(total, 2), "fichas": fichas, "eventos": eventos,
        "mensajes_por_s": round(n / total) if total else 0,
        "media_ms": round(statistics.mean(tiempos) * 1000, 2),
        "p95_ms": round(tiempos[max(0, int(n * 0.95) - 1)] * 1000, 2),
        "max_ms": round(tiempos[-1] * 1000, 2),
        "tablero_ms": tablero_ms, "gerencia_ms": gerencia_ms,
        "errores": len(errores), "ejemplo_error": errores[0] if errores else None,
        "respuestas_enviadas": len(enviados), "informe_ok": "Informe del día" in informe,
    }


if __name__ == "__main__":
    clientes = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    por_cliente = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    r = correr(clientes, por_cliente)
    print(f"Clientes simulados:   {r['clientes']} ({r['mensajes']} mensajes, {r['fichas']} fichas)")
    print(f"Tiempo total:         {r['total_s']} s ({r['mensajes_por_s']} mensajes por segundo)")
    print(f"Tiempo por mensaje:   media {r['media_ms']} ms · p95 {r['p95_ms']} ms · máximo {r['max_ms']} ms")
    print(f"Dashboard:            tablero {r['tablero_ms']} ms · gerencia {r['gerencia_ms']} ms con {r['eventos']} eventos")
    print(f"Errores:              {r['errores']}" + (f" ({r['ejemplo_error']})" if r["ejemplo_error"] else ""))
    print(f"Informe de gerencia:  {'se genera bien' if r['informe_ok'] else 'FALLÓ'}")
    sys.exit(1 if r["errores"] or not r["informe_ok"] else 0)
