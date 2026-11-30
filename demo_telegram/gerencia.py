"""Métricas para gerencia: conversión contra la meta del 12 %, temperatura, atribución e informe diario.

Las usan el dashboard (vista Gerencia) y el asistente gerencial del bot (informe diario y descuentos).
"""
import math
import re
import time

import db

META_CONVERSION = 12.0   # hito obligatorio de la Fase 1 (%)
BASE_CONVERSION = 7.0    # conversión actual de La Digital (%)
CAMPANA_DIRECTA = "directo"  # clientes que llegaron sin campaña conocida


def inicio_de_hoy(now=None):
    now = time.time() if now is None else now
    t = time.localtime(now)
    return time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))


def resumen(conn, since, now=None):
    """Conversión, temperatura y atribución desde `since` (epoch)."""
    # Cuentan los clientes que escribieron en el periodo (no solo los que empezaron en él)
    fichas = conn.execute("SELECT * FROM fichas WHERE actualizado >= ?", (since,)).fetchall()
    ventas = conn.execute("SELECT * FROM ventas WHERE creado >= ? ORDER BY creado DESC", (since,)).fetchall()
    chats, n_ventas = len(fichas), len(ventas)
    tasa = round(n_ventas / chats * 100, 1) if chats else 0.0
    para_meta = max(0, math.ceil(chats * META_CONVERSION / 100) - n_ventas)

    temperaturas = {"caliente": 0, "tibio": 0, "frio": 0}
    etapas = {e: 0 for e in db.ETAPAS}
    for f in fichas:
        temperaturas[f["temperatura"]] = temperaturas.get(f["temperatura"], 0) + 1
        etapas[f["etapa"]] = etapas.get(f["etapa"], 0) + 1

    costos = {r["nombre"]: r["costo"] for r in conn.execute("SELECT * FROM campanas")}
    grupos = {}
    for f in fichas:
        g = grupos.setdefault(f["origen"] or CAMPANA_DIRECTA, {"chats": 0, "ventas": 0, "valor": 0})
        g["chats"] += 1
    for v in ventas:
        g = grupos.setdefault(v["origen"] or CAMPANA_DIRECTA, {"chats": 0, "ventas": 0, "valor": 0})
        g["ventas"] += 1
        g["valor"] += v["valor"]
    for nombre in costos:
        grupos.setdefault(nombre, {"chats": 0, "ventas": 0, "valor": 0})
    atribucion = []
    for nombre, g in grupos.items():
        costo = costos.get(nombre, 0)
        atribucion.append({
            "campana": nombre, "chats": g["chats"], "ventas": g["ventas"], "valor": g["valor"],
            "conversion": round(g["ventas"] / g["chats"] * 100, 1) if g["chats"] else 0.0,
            "costo": costo,
            "cac": round(costo / g["ventas"]) if costo and g["ventas"] else None,
        })
    atribucion.sort(key=lambda a: (-a["ventas"], -a["chats"], a["campana"]))

    clientes = conn.execute(
        "SELECT chat_id, cliente, producto, etapa, temperatura FROM fichas "
        "WHERE etapa != 'cerrado' ORDER BY actualizado DESC LIMIT 30"
    ).fetchall()
    return {
        "conversion": {"chats": chats, "ventas": n_ventas, "tasa": tasa, "meta": META_CONVERSION,
                       "base": BASE_CONVERSION, "ventas_para_meta": para_meta,
                       "valor": sum(v["valor"] for v in ventas)},
        "temperaturas": temperaturas,
        "etapas": etapas,
        "atribucion": atribucion,
        "clientes": [dict(c) for c in clientes],
        "ventas_recientes": [dict(v) for v in ventas[:10]],
    }


def informe_texto(conn, now=None):
    """Informe diario para gerencia, en lenguaje claro."""
    now = time.time() if now is None else now
    since = inicio_de_hoy(now)
    r = resumen(conn, since, now)
    c = r["conversion"]
    por_confirmar = conn.execute("SELECT count(*) FROM citas WHERE estado = 'por_confirmar'").fetchone()[0]
    confirmadas = conn.execute("SELECT count(*) FROM citas WHERE estado = 'confirmada'").fetchone()[0]
    try:
        creditos = conn.execute("SELECT count(*) FROM creditos_gestion WHERE estado = 'pendiente'").fetchone()[0]
    except Exception:
        creditos = 0
    t = r["temperaturas"]
    estado = "vamos por encima de la meta" if c["tasa"] >= c["meta"] else (
        f"faltan {c['ventas_para_meta']} ventas para llegar al {c['meta']:.0f} %" if c["chats"] else "aún no hay conversaciones")
    lineas = [
        "📊 Informe del día",
        f"• Clientes que escribieron: {c['chats']}",
        f"• Ventas registradas: {c['ventas']} (${c['valor']:,.0f})".replace(",", "."),
        f"• Conversión: {c['tasa']} % (meta {c['meta']:.0f} %, base {c['base']:.0f} %): {estado}",
        f"• Clientes calientes: {t['caliente']}, tibios: {t['tibio']}, fríos: {t['frio']}",
        f"• Visitas: {confirmadas} confirmadas, {por_confirmar} por confirmar",
        f"• Créditos por contactar: {creditos}",
    ]
    if r["atribucion"] and r["atribucion"][0]["chats"]:
        mejor = r["atribucion"][0]
        lineas.append(f"• Campaña con más ventas: {mejor['campana']} ({mejor['ventas']} ventas, {mejor['chats']} chats)")
    return "\n".join(lineas)


def leer_descuento(text):
    """Interpreta '/descuento 10% iPhone 13 para Laura, paga de contado'. Devuelve (porcentaje, solicitud) o None."""
    cuerpo = re.sub(r"^/descuento\S*\s*", "", text.strip(), flags=re.IGNORECASE)
    m = re.search(r"(\d{1,2})\s*%", cuerpo)
    if not m or not cuerpo:
        return None
    porcentaje = int(m.group(1))
    if not 1 <= porcentaje <= 50:
        return None
    return porcentaje, cuerpo
