"""Demo de asistente comercial para La Digital en Telegram, con Gemini.

Datos ficticios. Usa long polling, así que no necesita URL pública.

Variables de entorno:
  TELEGRAM_BOT_TOKEN  token que entrega BotFather
  ADVISOR_CHAT_ID     chat ID del asesor (escribe /id al bot desde ese chat para verlo)
  GEMINI_API_KEY      clave de Google AI Studio
  GEMINI_MODEL        modelo de Gemini (opcional, por defecto gemini-3.5-flash-lite)
  HORARIO             texto de horario de atención (opcional)
  DB_PATH             ruta del archivo SQLite (opcional)

Si Gemini no responde, el bot usa reglas de palabras clave como respaldo.
Solo puede correr una copia a la vez: un archivo bot.lock lo impide.
"""
import fcntl
import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime

import requests

import db
import gerencia

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
ADVISOR_CHAT_ID = os.environ.get("ADVISOR_CHAT_ID", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
GEMINI_TIMEOUT = 10
# Asistente gerencial: si no hay chat de gerencia propio, se usa el del asesor
GERENCIA_CHAT_ID = os.environ.get("GERENCIA_CHAT_ID", "")
HORA_INFORME = int(os.environ.get("HORA_INFORME", "19"))  # hora local del informe diario
GERENCIA_PALABRAS = ["gerente", "gerencia", "dueno", "propietario", "el jefe", "administrador"]
_INFORME_DIA = ""  # día en que ya se envió el informe diario
_FALLOS_AVISO = {}  # intentos fallidos por aviso de visita
# Minutos de silencio antes de cada seguimiento automático (2 h, 24 h y 72 h)
SEGUIMIENTO_MINUTOS = [int(m) for m in os.environ.get("SEGUIMIENTO_MINUTOS", "120,1440,4320").split(",") if m.strip()]
MAX_FALLOS_AVISO = 3
POLL_TIMEOUT = 5  # segundos que Telegram espera mensajes; también es cada cuánto se revisan los avisos
CAPACIDAD_VISITAS_HORA = int(os.environ.get("CAPACIDAD_VISITAS_HORA", "1"))  # visitas que caben en una misma hora
HORA_INICIO, HORA_FIN = 9, 19  # horas de visita posibles, de 9:00 a 18:59

# Opciones de pago que el bot menciona. Los datos exactos los da un asesor (es una demo)
OPCIONES_PAGO = ["Nequi", "Bancolombia", "Llaves Bre-b"]
HORARIO = os.environ.get("HORARIO", "Lunes a sábado, 9:00 a. m. a 7:00 p. m. (por confirmar con La Digital)")
API = f"https://api.telegram.org/bot{TOKEN}"
LOCK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot.lock")

# Compatibilidad: el catálogo vive en la tabla `productos` de SQLite (db.listar_productos)
CATALOG = db.listar_productos(None)

UBICACION_ENVIOS = os.environ.get(
    "UBICACION_ENVIOS",
    "Estamos en Cabecera, Bucaramanga. Puedes recoger en tienda o te enviamos en Bucaramanga, Floridablanca, Girón, Piedecuesta y a todo el país.",
)

INTENTS = [
    "credito_aprobado", "compra_directa", "cita_visita", "credito_consulta", "soporte",
    "ficha_tecnica", "explorar_catalogo", "disponibilidad", "consulta_precio", "horario",
    "metodos_pago", "envios_ubicacion", "saludo_despedida", "escalar_gerencia", "otro",
]
INTENT_LABEL = {
    "credito_aprobado": "Crédito aprobado",
    "compra_directa": "Intención de compra",
    "credito_consulta": "Consulta de crédito",
    "soporte": "Garantía / soporte",
    "ficha_tecnica": "Ficha técnica",
    "explorar_catalogo": "Exploración de catálogo",
    "disponibilidad": "Disponibilidad",
    "consulta_precio": "Consulta de precio",
    "horario": "Horario",
    "envios_ubicacion": "Envíos y ubicación",
    "saludo_despedida": "Saludo / despedida",
    "otro": "Consulta general",
    "cita_visita": "Visita para ver el equipo",
    "metodos_pago": "Métodos de pago",
    "escalar_gerencia": "Pide hablar con gerencia",
}
INTENT_PRIO = {
    "credito_aprobado": 1, "compra_directa": 1, "credito_consulta": 2, "soporte": 2,
    "cita_visita": 1, "ficha_tecnica": 3, "explorar_catalogo": 3, "disponibilidad": 3,
    "consulta_precio": 3, "horario": 3, "metodos_pago": 3, "envios_ubicacion": 3,
    "saludo_despedida": 3, "escalar_gerencia": 1, "otro": 3,
}
# Probabilidad de cierre de respaldo, si Gemini no la devuelve
INTENT_PROB = {
    "credito_aprobado": 80, "compra_directa": 75, "cita_visita": 70,
    "credito_consulta": 45, "explorar_catalogo": 40, "ficha_tecnica": 35,
    "envios_ubicacion": 30, "escalar_gerencia": 60, "soporte": 5, "saludo_despedida": 10, "otro": 15,
}
PRIO_LABEL = {1: "ALTA", 2: "MEDIA", 3: "BAJA"}

CONN = None      # conexión SQLite, se abre en main()
_lock_file = None  # se mantiene abierto para conservar el bloqueo
_CHAT_CTX = {}     # memoria corta de conversación por chat_id: categoria, producto, presupuesto


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def norm(text):
    """Minúsculas y sin tildes, para comparar palabras."""
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def has(text, words):
    return any(w in text for w in words)


def money(n):
    return "$" + f"{n:,}".replace(",", ".")


def catalog_items():
    return db.listar_productos(CONN)


def _clean_words(text):
    limpio = norm(text)
    for ch in "?,.;:¡!()\"'":
        limpio = limpio.replace(ch, " ")
    return " ".join(limpio.split())


def find_product(text):
    frase = f" {_clean_words(text)} "
    tokens = set(frase.split())
    items = catalog_items()
    # Primero frases/aliases exactos por palabras completas (ej. "tab m11", "s23 fe")
    for item in items:
        for alias in item.get("aliases", []):
            a = _clean_words(alias)
            if a and f" {a} " in frase:
                return item
        if item["key"] in tokens:
            return item
    return None


def find_category(text):
    tokens = set(_clean_words(text).split())
    if tokens & {"portatil", "portatiles", "computador", "computadores", "computadora", "laptop", "laptops", "pc"}:
        return "portatil"
    if tokens & {"celular", "celulares", "telefono", "telefonos", "smartphone", "cel"}:
        return "celular"
    if tokens & {"tablet", "tablets", "tableta", "tabletas"}:
        return "tablet"
    return None


def find_budget(text):
    """Extrae un presupuesto en pesos colombianos (ej. '700000', '700.000', '700 mil', '1.5 millones')."""
    t = norm(text)
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(millones|millon|palos|palo|m)\b", t)
    if m:
        val = float(m.group(1).replace(",", "."))
        return int(val * 1_000_000)
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(mil|lucas|luquitas|k)\b", t)
    if m:
        val = float(m.group(1).replace(",", "."))
        return int(val * 1_000)
    for num in re.findall(r"\d[\d.,]{4,}", t):
        digitos = re.sub(r"[.,]", "", num)
        if digitos.isdigit():
            val = int(digitos)
            if val >= 100_000:
                return val
    return None


def classify_rules(text):
    """Respaldo sin IA: palabras clave. Devuelve solo la intención."""
    t = norm(text)
    if has(t, GERENCIA_PALABRAS):
        return "escalar_gerencia"
    if has(t, ["aprob"]) and has(t, ["credito", "financ"]):
        return "credito_aprobado"
    if has(t, ["comprar", "reserv", "lo quiero", "me lo llevo", "lo compro"]):
        return "compra_directa"
    if has(t, ["visitar", "pasar a", "ver el", "ver la", "ver el equipo", "cita", "agendar", "agenda"]):
        return "cita_visita"
    if has(t, ["credito", "financ", "requisito"]):
        return "credito_consulta"
    if has(t, ["garantia", "falla", "dano", "no enciende"]):
        return "soporte"
    if has(t, ["pagar", "pago", "nequi", "bancolombia", "transferencia", "bre-b", "breb", "llave", "medio de pago", "medios de pago", "efectivo", "tarjeta"]):
        return "metodos_pago"
    if has(t, ["envio", "envios", "domicilio", "donde quedan", "ubicacion", "direccion", "tienda fisica", "solo en tienda", "piedecuesta", "floridablanca", "giron"]):
        return "envios_ubicacion"
    if has(t, ["ficha tecnica", "ficha", "especificac", "caracteristica", "procesador", "cuanta ram", "memoria ram", "almacenamiento", "que pantalla", "que camara", "que trae"]):
        return "ficha_tecnica"
    if find_budget(text) or has(t, ["presupuesto", "opciones", "catalogo", "que tienen", "que manejan", "recomiend", "busco un", "buscando un", "quiero ver"]):
        return "explorar_catalogo"
    if has(t, ["disponible", "tienen", "stock", "hay"]):
        return "disponibilidad"
    if has(t, ["cuanto", "precio", "vale", "cuesta"]):
        return "consulta_precio"
    if has(t, ["horario", "abren", "cierran", "a que hora"]):
        return "horario"
    if find_category(text) and len(_clean_words(t).split()) <= 4:
        return "explorar_catalogo"
    palabras = set(_clean_words(t).split())
    if palabras and palabras <= {
        "hola", "buenas", "buenos", "dias", "tardes", "noches", "una", "pregunta",
        "consulta", "gracias", "muchas", "mil", "listo", "vale", "ok", "perfecto",
        "chao", "adios", "hasta", "luego", "feliz", "dia", "tarde", "noche",
    }:
        return "saludo_despedida"
    return "otro"


def gemini_request(body):
    """Llama a Gemini. Devuelve el texto de la respuesta o None si falla."""
    if not GEMINI_KEY:
        return None
    try:
        r = requests.post(GEMINI_URL, headers={"x-goog-api-key": GEMINI_KEY}, json=body, timeout=GEMINI_TIMEOUT)
        if r.status_code != 200:
            log(f"[gemini] HTTP {r.status_code}: {r.text[:200]}")
            return None
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (requests.RequestException, KeyError, IndexError, ValueError) as e:
        log(f"[gemini] fallo, se usa el respaldo: {e}")
        return None


def gemini_json(prompt):
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }
    text = gemini_request(body)
    if text is None:
        return None
    try:
        return json.loads(text)
    except ValueError:
        log(f"[gemini] respuesta no es JSON válido: {text[:200]}")
        return None


def gemini_text(prompt):
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.4}}
    return gemini_request(body)


def ai_classify(text, historial=None):
    """Clasifica el mensaje con Gemini usando el historial reciente. Devuelve dict o None."""
    items = catalog_items()
    catalog_desc = ", ".join(f'{i["key"]} ({i["name"]})' for i in items)
    hist_txt = ""
    if historial:
        lineas = [f'- "{h["mensaje"]}" (intención: {h["intencion"]}, producto: {h["producto"] or "ninguno"})' for h in historial]
        hist_txt = "Mensajes recientes del mismo cliente (del más viejo al más reciente):\n" + "\n".join(lineas) + "\n\n"
    prompt = (
        "Eres el clasificador de mensajes de un comercio de celulares, portátiles y tablets en Colombia. "
        "Lee el último mensaje del cliente (teniendo en cuenta sus mensajes recientes si los hay) y responde solo con JSON:\n"
        f'- "intent": una de {INTENTS}\n'
        f'- "product": la clave exacta de [{catalog_desc}] si menciona uno de esos productos, o null\n'
        '- "category": una de ["celular", "portatil", "tablet"] si habla de una categoría (o la arrastra del mensaje anterior), o null\n'
        '- "budget": entero en pesos colombianos si da un presupuesto (ej. 700000), o null\n'
        '- "probability": entero de 0 a 100 con la probabilidad de cierre de venta\n'
        '- "summary": resumen de máximo 25 palabras de lo que quiere el cliente\n'
        f'- "visita_cuando": si propone día y hora para ver el equipo, en formato AAAA-MM-DDTHH:MM '
        f'(hoy es {datetime.now().strftime("%Y-%m-%d")}), o null\n'
        "Reglas: 'credito_aprobado' solo si dice que ya le aprobaron el crédito. "
        "'compra_directa' si quiere comprar o reservar hoy. "
        "'cita_visita' si quiere pasar a ver un equipo o acordar una hora para verlo. "
        "'explorar_catalogo' si pregunta qué opciones tienen de una categoría (ej. 'qué celulares tiene?'), da un presupuesto ('tengo 700000') o responde qué tipo de equipo busca ('un celular'). "
        "'ficha_tecnica' si pregunta por ficha técnica, características, especificaciones, procesador, RAM, pantalla o almacenamiento. "
        "'metodos_pago' si pregunta cómo puede pagar, por Nequi, Bancolombia, Bre-b o financiación. "
        "'envios_ubicacion' si pregunta por envíos, domicilios, cobertura (ej. Piedecuesta) o ubicación. "
        "'saludo_despedida' si solo saluda ('hola', 'buenas tardes'), agradece ('gracias') o se despide.\n\n"
        f"{hist_txt}"
        f'Último mensaje del cliente: "{text}"'
    )
    result = gemini_json(prompt)
    if not isinstance(result, dict) or result.get("intent") not in INTENTS:
        return None
    return result


def api_call(method, payload):
    """Llama a la API de Telegram. Devuelve True si Telegram aceptó la petición."""
    try:
        r = requests.post(f"{API}/{method}", json=payload, timeout=15)
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        log(f"[telegram] {method} falló de red: {e}")
        return False
    if not data.get("ok"):
        log(f"[telegram] {method} rechazado: {data.get('description', data)}")
        return False
    return True


def send(chat_id, text, markup=None):
    data = {"chat_id": chat_id, "text": text}
    if markup:
        data["reply_markup"] = markup
    return api_call("sendMessage", data)


def answer_callback(callback_id, text):
    return api_call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})


def product_list():
    disponibles = [item["name"] for item in catalog_items() if item["stock"] > 0]
    return ", ".join(disponibles or [item["name"] for item in catalog_items()])


def _nombres_opciones(items):
    nombres = [i["name"] for i in items]
    if not nombres:
        return ""
    if len(nombres) == 1:
        return nombres[0]
    return ", ".join(nombres[:-1]) + " o " + nombres[-1]


def humanizar_texto(objetivo, respaldo, saludar=False):
    """Si Gemini está disponible, redacta la respuesta con tono cercano de asesor colombiano."""
    if not GEMINI_KEY:
        return respaldo
    regla_saludo = (
        "Puedes saludar brevemente una sola vez."
        if saludar else
        "NO saludes ni digas '¡Hola!', 'Qué gusto saludarte' ni nada parecido; ve directo al punto."
    )
    prompt = (
        "Eres parte del equipo de La Digital, una tienda de celulares, portátiles y tablets en Cabecera, "
        "Bucaramanga, Colombia. Escribe una respuesta breve para Telegram (máximo 45 palabras), natural, "
        "cercana y cálida en español de Colombia, sin sonar robótica ni usar frases de contestadora.\n"
        f"{regla_saludo}\n"
        f"Objetivo: {objetivo}\n"
        "No inventes precios, especificaciones, direcciones ni políticas que no estén en el objetivo. "
        "Solo entrega el texto final del mensaje."
    )
    redactado = gemini_text(prompt)
    return redactado.strip() if redactado else respaldo


def respuesta_catalogo(categoria=None, presupuesto=None):
    """Muestra opciones reales disponibles de la base de datos según categoría y presupuesto."""
    dentro, cercanos = db.productos_por_criterio(CONN, categoria=categoria, presupuesto=presupuesto)
    cat_nombre = {
        "celular": "celulares",
        "portatil": "portátiles",
        "tablet": "tablets",
    }.get(categoria, "equipos")

    if not cercanos:
        return f"Por ahora no tenemos {cat_nombre} en stock. Si quieres te aviso apenas lleguen o miramos otra categoría."

    def _fmt(p):
        return f"• {p['name']}: {money(p['price'])} de contado (o desde {money(p['cuota'])}/mes a cuotas)"

    if presupuesto is not None:
        if dentro:
            lineas = "\n".join(_fmt(p) for p in dentro[:4])
            return f"Con un presupuesto de {money(presupuesto)}, en {cat_nombre} disponibles tenemos:\n{lineas}\n\n¿Te cuento la ficha técnica de alguno?"
        mas_cercano = cercanos[:2]
        lineas = "\n".join(_fmt(p) for p in mas_cercano)
        return (
            f"En {cat_nombre} disponibles ahora mismo no tenemos uno por {money(presupuesto)} o menos, "
            f"pero los más cercanos son:\n{lineas}\n\n"
            "Si te sirve, puedes llevártelo a cuotas o te muestro la ficha técnica de alguno."
        )

    lineas = "\n".join(_fmt(p) for p in cercanos[:4])
    return f"En {cat_nombre} disponibles ahora mismo tenemos:\n{lineas}\n\n¿Cuál te llama la atención para pasarte la ficha técnica?"


def price_reply(item):
    base = (
        f"El {item['name']} está en {money(item['price'])} de contado, "
        f"o si prefieres a cuotas, te queda desde {money(item['cuota'])} al mes."
    )
    if item["stock"] <= 0:
        similares = db.productos_similares(CONN, item)
        if similares:
            return f"{base} Eso sí, justo ahora se nos agotó; si quieres te muestro opciones parecidas como {_nombres_opciones(similares)}."
        return f"{base} Por el momento lo tenemos agotado."
    return f"{base} ¿Te cuento la ficha técnica, los requisitos del crédito o te ayudamos a separarlo?"


def ficha_reply(item):
    """Entrega la ficha técnica del equipo desde la base de datos."""
    cat = db.CATEGORIA_LABEL.get(item["categoria"], item["categoria"])
    estado_stock = (
        f"Tenemos {item['stock']} disponibles" if item["stock"] > 0
        else "Agotado por ahora"
    )
    texto = (
        f"Aquí tienes lo que trae el {item['name']} ({cat}):\n"
        f"• Pantalla: {item['pantalla']}\n"
        f"• Procesador: {item['procesador']}\n"
        f"• RAM: {item['ram_gb']} GB · Almacenamiento: {item['almacenamiento_gb']} GB\n"
        f"• Además: {item['detalles']}\n"
        f"• Disponibilidad: {estado_stock}"
    )
    if item["stock"] <= 0:
        similares = db.productos_similares(CONN, item)
        if similares:
            return f"{texto}\n\nComo está agotado, ¿te gustaría ver opciones parecidas como {_nombres_opciones(similares)}?"
    return f"{texto}\n\n¿Quieres saber el precio o te gustaría pasar a verlo?"


def respuesta_pagos():
    """Informa las opciones de pago. El detalle exacto lo da un asesor."""
    texto = ("Puedes pagar por transferencia con Nequi, Bancolombia o Llaves Bre-b, "
             "y también manejamos facilidades de pago. Si quieres, un asesor te pasa los datos exactos cuando vayas a hacer la compra.")
    if GEMINI_KEY:
        prompt = (
            "Eres parte del equipo de La Digital, una tienda de celulares y computadores en Cabecera, "
            "Bucaramanga, Colombia. Escribe un mensaje corto (máximo 45 palabras), amable y natural, "
            "en español de Colombia, para un cliente que pregunta cómo puede pagar. "
            "Dile que puede pagar por transferencia con Nequi, Bancolombia o Llaves Bre-b, y que "
            "también hay facilidades de pago. No saludes ni digas '¡Hola!'. Di que un asesor le da los datos exactos. "
            "No des números de cuenta. Solo el texto del mensaje."
        )
        redactado = gemini_text(prompt)
        if redactado and all(opcion in redactado for opcion in OPCIONES_PAGO):
            return redactado.strip()
    return texto


def respuesta_envios(text):
    respaldo = f"¡Claro! {UBICACION_ENVIOS} ¿Buscas algún equipo en especial?"
    return humanizar_texto(
        f"El cliente preguntó: '{text}'. Responde usando exactamente esta información: {UBICACION_ENVIOS} "
        "Termina preguntando de forma amable en qué equipo está interesado.",
        respaldo,
    )


def respuesta_saludo_despedida(client_name, text):
    t = norm(text)
    if has(t, ["gracias", "chao", "adios", "hasta luego", "listo", "perfecto", "vale"]):
        respaldo = f"¡Con mucho gusto, {client_name}! Cualquier otra duda que tengas por aquí estoy pendiente."
        return humanizar_texto(
            f"El cliente ({client_name}) dijo: '{text}'. Responde con un cierre muy cordial, corto y humano.",
            respaldo,
        )
    respaldo = (
        f"¡Hola {client_name}! Claro que sí, cuéntame en qué te puedo ayudar. "
        "Te puedo dar precios, disponibilidad, fichas técnicas, horarios, envíos o agendar una visita."
    )
    return humanizar_texto(
        f"El cliente ({client_name}) saludó diciendo: '{text}'. Salúdalo por su nombre de forma natural y pregúntale en qué equipo o duda le puedes ayudar hoy.",
        respaldo,
        saludar=True,
    )


def respuesta_no_entendido(client_name, text):
    respaldo = (
        f"Perdona {client_name}, no alcancé a entenderte del todo. ¿Me cuentas un poco más o me dices qué equipo buscas? "
        "Puedo ayudarte con precios, disponibilidad, fichas técnicas, pagos, envíos o agendar una visita."
    )
    return humanizar_texto(
        f"El cliente ({client_name}) escribió '{text}' y no quedó claro qué necesita. "
        "Pídele aclaración de forma amable y cercana, mencionando brevemente que puedes ayudarle con equipos, precios, disponibilidad, características, pagos, envíos o visitas.",
        respaldo,
    )


def availability_reply(item, categoria=None):
    """Responde disponibilidad; si no hay stock o no existe esa referencia, sugiere solo nombres similares."""
    if item is not None:
        if item["stock"] > 0:
            return f"Sí, tenemos {item['stock']} disponibles de {item['name']}. ¿Quieres que te cuente su ficha técnica o lo apartamos?"
        similares = db.productos_similares(CONN, item)
        if similares:
            return (
                f"Por ahora se nos agotó el {item['name']}. "
                f"¿Te gustaría conocer opciones parecidas como {_nombres_opciones(similares)}?"
            )
        return f"Por ahora no tenemos {item['name']} en stock. Si quieres, dime qué buscas y miramos qué otra opción te sirve."

    if categoria:
        similares = db.productos_similares(CONN, categoria=categoria, limite=3)
        if similares:
            return (
                "Esa referencia puntual no la tenemos en stock ahora mismo, "
                f"pero sí manejamos opciones parecidas como {_nombres_opciones(similares)}. ¿Te interesa alguna?"
            )
    return f"¿De qué equipo quieres revisar disponibilidad? Ahora mismo tenemos: {product_list()}."


def valid_cuando(value):
    """Devuelve la fecha y hora propuesta si tiene formato ISO válido, o None."""
    if not isinstance(value, str):
        return None
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return None
    return value


def cuando_texto(cuando):
    if not cuando:
        return "por definir"
    try:
        return datetime.fromisoformat(cuando).strftime("%d/%m a las %H:%M")
    except ValueError:
        return cuando


def texto_equipo_visita(producto):
    """Devuelve el fragmento con el dispositivo para que el cliente identifique de qué visita se trata."""
    if not producto:
        return ""
    p = str(producto).strip()
    if p.lower().startswith(("el ", "la ", "los ", "las ")):
        return f" para {p}"
    return f" para el {p}"


def handoff_cita(chat_id, client_name, username, text, item, summary, cuando):
    """Guarda la visita propuesta para que el asesor la confirme desde el panel."""
    product = item["name"] if item else None
    if cuando and db.visitas_en_la_hora(CONN, cuando) >= CAPACIDAD_VISITAS_HORA:
        return handoff_cita_ocupada(chat_id, client_name, username, text, product, summary, cuando)
    db.create_cita(CONN, chat_id=chat_id, cliente=client_name, producto=product,
                   propuesta=text, cuando=cuando)
    equipo = texto_equipo_visita(product)
    send(chat_id, f"¡Listo! Ya anotamos tu solicitud de visita{equipo}; apenas confirmemos el horario en agenda te avisamos por aquí.")


def horas_libres(conn, cuando, cantidad=2):
    """Horas libres del mismo día, las más cercanas a la que pidió el cliente."""
    pedida = datetime.fromisoformat(cuando)
    libres = []
    for hora in sorted(range(HORA_INICIO, HORA_FIN), key=lambda h: abs(h - pedida.hour)):
        if hora == pedida.hour:
            continue
        candidata = pedida.replace(hour=hora, minute=0).isoformat(timespec="minutes")
        if db.visitas_en_la_hora(conn, candidata) < CAPACIDAD_VISITAS_HORA:
            libres.append(candidata)
        if len(libres) == cantidad:
            break
    return sorted(libres)


def handoff_cita_ocupada(chat_id, client_name, username, text, product, summary, cuando):
    """La hora pedida ya está llena: se avisa al cliente y se sugieren horas libres."""
    db.create_cita(CONN, chat_id=chat_id, cliente=client_name, producto=product,
                   propuesta=text, cuando=cuando, estado="ocupada")
    libres = horas_libres(CONN, cuando)
    equipo = texto_equipo_visita(product)
    if libres:
        opciones = " o ".join(cuando_texto(h) for h in libres)
        send(chat_id, f"Ese horario ya está ocupado para tu visita{equipo}. Ese día nos queda libre {opciones}, ¿te sirve alguno?")
    else:
        send(chat_id, f"Ese horario ya está ocupado para tu visita{equipo} y no nos quedan más espacios ese día. ¿Qué otro día te queda bien?")


def handoff(chat_id, client_name, username, text, intent, item, prob, summary, cuando=None):
    """Deja la conversación en el panel para atención de un asesor y responde de forma cercana al cliente."""
    if intent == "cita_visita":
        return handoff_cita(chat_id, client_name, username, text, item, summary, cuando)
    if intent == "credito_aprobado":
        return handoff_credito(chat_id, client_name, username, text, item, prob, summary)
    if intent == "compra_directa":
        equipo = f" del {item['name']}" if item else ""
        send(chat_id, f"¡De una, {client_name}! Ya le pasé tu pedido{equipo} a un asesor para apartarlo y coordinar contigo en un momento.")
        return
    if intent == "credito_consulta":
        send(chat_id, f"Con gusto, {client_name}. Ya le pasé tu consulta a un asesor para que te cuente los requisitos y las cuotas exactas en un momento.")
        return
    if intent == "soporte":
        send(chat_id, f"Entendido, {client_name}. Ya dejé tu caso con soporte para que un asesor lo revise y te escriba pronto.")
        return


def handoff_credito(chat_id, client_name, username, text, item, prob, summary):
    """El bot no puede verificar la aprobación: el caso queda en el panel para contacto directo."""
    send(chat_id, f"¡Qué buena noticia, {client_name}! Para validar tu crédito y coordinar la entrega, "
                  "un asesor de La Digital te escribe directamente en un momento.")


def gerencia_chat():
    return GERENCIA_CHAT_ID or ADVISOR_CHAT_ID


def es_chat_interno(chat_id):
    """Chats del asesor y de gerencia: no son clientes."""
    internos = {str(c) for c in (ADVISOR_CHAT_ID, GERENCIA_CHAT_ID) if c}
    return str(chat_id) in internos


def escalar_gerencia(chat_id, client_name, username, text):
    """El cliente pidió hablar con gerencia: se avisa y gerencia decide quién lo atiende."""
    send(chat_id, "Claro, le aviso a gerencia ahora mismo para que te atiendan como mereces. Dame un momento.")
    destino = gerencia_chat()
    if not destino:
        log("[aviso] no hay chat de gerencia ni de asesor configurado: no se envió la escalación.")
        return
    markup = {"inline_keyboard": [[
        {"text": "🙋 Lo atiendo yo", "callback_data": f"esc:yo:{chat_id}"},
        {"text": "👩‍💼 Que lo atienda la asesora", "callback_data": f"esc:asesora:{chat_id}"},
    ]]}
    send(destino,
         f"⭐ Un cliente pide hablar con gerencia · {client_name} ({'@' + username if username else 'sin usuario'})\n"
         f"Mensaje: \"{text}\"\n¿Quién lo atiende?", markup)


def solicitar_descuento(chat_id, porcentaje, solicitud):
    """Una asesora pide aprobar un descuento: gerencia decide con un botón."""
    did = db.crear_descuento(CONN, solicitud, porcentaje)
    send(chat_id, "Listo, envié tu solicitud de descuento a gerencia. Te aviso apenas respondan.")
    destino = gerencia_chat()
    if not destino:
        return
    markup = {"inline_keyboard": [[
        {"text": f"✅ Aprobar {porcentaje} %", "callback_data": f"desc:ok:{did}"},
        {"text": "❌ Rechazar", "callback_data": f"desc:no:{did}"},
    ]]}
    send(destino, f"💸 Solicitud de descuento ({porcentaje} %)\n{solicitud}", markup)


def comando_interno(chat_id, text):
    """Comandos de asesores y gerencia. Devuelve True si el mensaje era un comando."""
    if text.startswith("/informe"):
        send(chat_id, gerencia.informe_texto(CONN))
        return True
    if text.startswith("/descuento"):
        leido = gerencia.leer_descuento(text)
        if leido is None:
            send(chat_id, "Escríbelo así: /descuento 10% iPhone 13 para Laura, paga de contado (entre 1 y 50 %).")
        else:
            solicitar_descuento(chat_id, *leido)
        return True
    return False


def process_informe():
    """Envía el informe diario a gerencia una vez al día, desde HORA_INFORME."""
    global _INFORME_DIA
    destino = gerencia_chat()
    if CONN is None or not destino:
        return
    ahora = time.localtime()
    hoy = time.strftime("%Y-%m-%d", ahora)
    if ahora.tm_hour >= HORA_INFORME and _INFORME_DIA != hoy:
        _INFORME_DIA = hoy
        send(destino, gerencia.informe_texto(CONN))
        log("[gerencia] informe diario enviado")


def handle_message(msg):
    chat_id = msg["chat"]["id"]
    text = msg["text"].strip()
    sender = msg.get("from", {})
    client_name = sender.get("first_name", "Cliente")
    username = sender.get("username", "")

    if text.startswith("/start"):
        partes = text.split(maxsplit=1)
        if len(partes) > 1 and not es_chat_interno(chat_id):  # /start campana_x: origen del anuncio
            db.upsert_ficha(CONN, chat_id, client_name, username, intencion="saludo_despedida", origen=partes[1][:40])
        send(chat_id, f"¡Hola {client_name}! Soy el asistente de La Digital. Pregúntame por precios, disponibilidad, fichas técnicas, envíos, créditos o visitas.")
        return
    if text.startswith("/id"):
        send(chat_id, f"Tu chat ID es {chat_id}.")
        return
    if es_chat_interno(chat_id):
        if comando_interno(chat_id, text):
            return
        log("[aviso] mensaje desde un chat interno: se ignora. Para probar como cliente usa otro chat.")
        return

    ctx = _CHAT_CTX.setdefault(str(chat_id), {})
    historial = db.ultimos_mensajes_chat(CONN, chat_id, limite=4)

    ai = ai_classify(text, historial=historial)
    if ai:
        origen = "gemini"
        intent = ai["intent"]
        item = db.producto_por_key(CONN, ai.get("product")) or find_product(text)
        cat_ai = ai.get("category")
        categoria = cat_ai if cat_ai in db.CATEGORIA_LABEL else find_category(text)
        presupuesto = ai.get("budget") if isinstance(ai.get("budget"), int) and ai.get("budget") >= 100_000 else find_budget(text)
        prob = ai.get("probability", INTENT_PROB.get(intent, 15))
        summary = ai.get("summary", text)
        cuando = valid_cuando(ai.get("visita_cuando"))
    else:
        origen = "respaldo"
        intent = classify_rules(text)
        item = find_product(text)
        categoria = find_category(text)
        presupuesto = find_budget(text)
        prob = INTENT_PROB.get(intent, 15)
        summary = text
        cuando = None

    if has(norm(text), GERENCIA_PALABRAS):
        intent = "escalar_gerencia"

    # Heredar contexto reciente del mismo cliente (ej. preguntó por celular y luego dio presupuesto)
    if item:
        ctx["producto_key"] = item["key"]
        ctx["categoria"] = item["categoria"]
    elif categoria:
        ctx["categoria"] = categoria
    if presupuesto:
        ctx["presupuesto"] = presupuesto

    cat_efectiva = categoria or ctx.get("categoria")
    pres_efectivo = presupuesto or ctx.get("presupuesto")

    # Si mencionó presupuesto o categoría en respuesta corta y cayó en 'otro', resolver desde el catálogo
    if intent == "otro" and (presupuesto is not None or categoria is not None):
        intent = "explorar_catalogo"

    # Si pide ficha técnica, precio o visita sin nombrar el equipo, usar el último producto del que hablaron
    if intent in ("ficha_tecnica", "consulta_precio", "cita_visita") and item is None and ctx.get("producto_key"):
        item = db.producto_por_key(CONN, ctx["producto_key"])

    log(f"[mensaje] {client_name} -> {intent} ({origen}) \"{text[:60]}\"")

    asistente = intent in (
        "consulta_precio", "disponibilidad", "ficha_tecnica", "explorar_catalogo",
        "horario", "metodos_pago", "envios_ubicacion", "saludo_despedida",
    )
    db.log_event(
        CONN, chat_id=chat_id, cliente=client_name, usuario=username, mensaje=text,
        intencion=intent, prioridad=INTENT_PRIO[intent],
        producto=item["name"] if item else None, probabilidad=prob, resumen=summary,
        atendido_por_asistente=asistente,
    )
    db.upsert_ficha(CONN, chat_id, client_name, username, intencion=intent,
                    producto=item["name"] if item else None)

    # Precio, disponibilidad, ficha técnica, catálogo y horario salen de la base de datos
    if intent == "consulta_precio":
        if item:
            send(chat_id, price_reply(item))
        else:
            send(chat_id, f"¿De qué equipo quieres saber el precio? Ahora mismo tenemos: {product_list()}.")
    elif intent == "explorar_catalogo":
        send(chat_id, respuesta_catalogo(cat_efectiva, pres_efectivo))
    elif intent == "disponibilidad":
        send(chat_id, availability_reply(item, cat_efectiva))
    elif intent == "ficha_tecnica":
        if item:
            send(chat_id, ficha_reply(item))
        else:
            send(chat_id, f"¿De qué equipo quieres ver la ficha técnica? Ahora mismo tenemos: {product_list()}.")
    elif intent == "horario":
        send(chat_id, f"Nuestro horario es {HORARIO}.")
    elif intent == "metodos_pago":
        send(chat_id, respuesta_pagos())
    elif intent == "envios_ubicacion":
        send(chat_id, respuesta_envios(text))
    elif intent == "saludo_despedida":
        send(chat_id, respuesta_saludo_despedida(client_name, text))
    elif intent == "otro":
        send(chat_id, respuesta_no_entendido(client_name, text))
    elif intent == "escalar_gerencia":
        escalar_gerencia(chat_id, client_name, username, text)
    else:
        handoff(chat_id, client_name, username, text, intent, item, prob, summary, cuando)


def handle_callback(cb):
    data = cb.get("data", "")
    chat_id = str(cb["message"]["chat"]["id"])
    if es_chat_interno(chat_id) and data.startswith("esc:"):
        _, accion, cliente_chat = data.split(":", 2)
        if accion == "yo":
            send(cliente_chat, "El gerente te escribe directamente en un momento.")
            send(chat_id, "✅ Listo, tú atiendes a este cliente.")
        else:
            send(cliente_chat, "Una asesora comercial te atiende ahora mismo.")
            send(chat_id, "✅ Se lo pasé a una asesora.")
        answer_callback(cb["id"], "Listo.")
        return
    if es_chat_interno(chat_id) and data.startswith("desc:"):
        _, accion, raw_id = data.split(":", 2)
        d = db.get_descuento(CONN, int(raw_id))
        if d is None:
            answer_callback(cb["id"], "Esa solicitud ya no existe.")
        elif d["estado"] != "pendiente":
            answer_callback(cb["id"], f"Ya estaba {d['estado']}.")
        else:
            estado = "aprobado" if accion == "ok" else "rechazado"
            db.decidir_descuento(CONN, d["id"], estado)
            if ADVISOR_CHAT_ID:
                send(ADVISOR_CHAT_ID, f"Descuento {estado}: {d['solicitud']}")
            answer_callback(cb["id"], f"Descuento {estado}.")
            log(f"[gerencia] descuento {d['id']} {estado}")
        return
    answer_callback(cb["id"], "Este botón ya no se usa. Las solicitudes se administran desde el panel.")


def cita_aviso(cita):
    """Texto que recibe el cliente cuando el asesor confirma, cancela o cambia su visita desde el panel."""
    try:
        producto = cita["producto"]
    except (KeyError, IndexError, TypeError):
        producto = None
    equipo = texto_equipo_visita(producto)

    if cita["notificacion"] == "confirmada":
        hora = f"el {cuando_texto(cita['cuando'])}" if cita["cuando"] else "la hora acordada"
        return f"Tu visita{equipo} quedó confirmada para {hora}. Te esperamos en Cabecera, Bucaramanga."
    if cita["notificacion"] == "cancelada":
        cuando = f" del {cuando_texto(cita['cuando'])}" if cita["cuando"] else ""
        motivo = f" Motivo: {cita['motivo']}." if cita["motivo"] else ""
        return f"Lo sentimos, tuvimos que cancelar tu visita{equipo}{cuando}.{motivo} Un asesor te escribe para reprogramarla."
    return f"Tu visita{equipo} se movió para el {cuando_texto(cita['cuando'])}. Si no te sirve esa hora, escríbenos y lo ajustamos."


def process_notifications():
    """Envía al cliente los avisos de visitas confirmadas, canceladas o aplazadas desde el dashboard."""
    if CONN is None:
        return
    for cita in db.citas_por_notificar(CONN):
        if send(cita["chat_id"], cita_aviso(cita)):
            db.marcar_notificada(CONN, cita["id"])
            _FALLOS_AVISO.pop(cita["id"], None)
            log(f"[cita] aviso «{cita['notificacion']}» enviado a {cita['cliente']}")
            continue
        # Un aviso que Telegram no puede entregar (chat inexistente o bot bloqueado) no se reintenta para siempre
        _FALLOS_AVISO[cita["id"]] = _FALLOS_AVISO.get(cita["id"], 0) + 1
        if _FALLOS_AVISO[cita["id"]] >= MAX_FALLOS_AVISO:
            db.marcar_notificada(CONN, cita["id"])
            _FALLOS_AVISO.pop(cita["id"], None)
            log(f"[cita] aviso «{cita['notificacion']}» descartado: Telegram no pudo entregarlo a {cita['cliente']}")


def mensaje_seguimiento(ficha, numero):
    """Seguimiento cercano, con una sola pregunta y sin presionar. `numero` empieza en 0."""
    nombre = (ficha["cliente"] or "").split()[0] if ficha["cliente"] else ""
    equipo = ficha["producto"] or "el equipo que estabas mirando"
    if numero == 0:
        objetivo = f"Escríbele a {nombre} para saber si pudo pensar lo de {equipo}. Haz una sola pregunta, sin presionar."
        respaldo = f"Hola {nombre}, soy del equipo de La Digital. ¿Pudiste pensar lo de {equipo}? Si te quedó alguna duda, con gusto te ayudo."
    elif numero == 1:
        objetivo = f"Dile a {nombre} que sigues atento a ayudarle con {equipo}. Pregunta si prefiere pasar a verlo en la tienda."
        respaldo = f"{nombre}, te escribo por si quieres avanzar con {equipo}. ¿Prefieres pasar a verlo en la tienda?"
    else:
        objetivo = f"Despídete de {nombre} con calidez, sin presionar, dejando la puerta abierta para {equipo}. Sin preguntas."
        respaldo = f"{nombre}, no quiero ser insistente. Si más adelante te interesa {equipo} u otro equipo, aquí estamos para ayudarte."
    return humanizar_texto(objetivo, respaldo, saludar=numero == 0)


def process_seguimientos():
    """Escribe a los clientes tibios y fríos que dejaron de responder. Se detiene si el chat no existe."""
    if CONN is None or not SEGUIMIENTO_MINUTOS:
        return
    for ficha in db.fichas_para_seguimiento(CONN, time.time(), SEGUIMIENTO_MINUTOS):
        numero = ficha["seguimiento_n"]
        if send(ficha["chat_id"], mensaje_seguimiento(ficha, numero)):
            db.marcar_seguimiento(CONN, ficha["chat_id"], numero + 1)
            log(f"[seguimiento] {numero + 1} de {len(SEGUIMIENTO_MINUTOS)} enviado a {ficha['cliente']}")
        else:
            db.marcar_seguimiento(CONN, ficha["chat_id"], len(SEGUIMIENTO_MINUTOS))
            log(f"[seguimiento] se detiene para {ficha['cliente']}: Telegram no pudo entregarlo")


def acquire_lock():
    """Evita que corran dos copias del bot con el mismo token."""
    global _lock_file
    _lock_file = open(LOCK_PATH, "a+")  # "a+" no borra el contenido si la copia es rechazada
    try:
        fcntl.flock(_lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("Ya hay otra copia del bot corriendo. Ciérrala antes de iniciar esta.")
    _lock_file.seek(0)
    _lock_file.truncate()
    _lock_file.write(str(os.getpid()))
    _lock_file.flush()


def main():
    global CONN
    if not TOKEN:
        sys.exit("Falta TELEGRAM_BOT_TOKEN. Consulta el README para crear el bot.")
    acquire_lock()
    CONN = db.connect()
    if not GEMINI_KEY:
        log("[aviso] GEMINI_API_KEY no está definida: el bot usará solo reglas de palabras clave.")
    log(f"Bot en marcha con modelo {GEMINI_MODEL}. Ctrl+C para detener.")

    offset = None
    while True:
        process_notifications()
        process_informe()
        process_seguimientos()
        try:
            resp = requests.get(
                f"{API}/getUpdates",
                params={"timeout": POLL_TIMEOUT, "offset": offset},
                timeout=POLL_TIMEOUT + 10,
            ).json()
        except (requests.RequestException, ValueError) as e:
            log(f"[red] {e}")
            time.sleep(3)
            continue
        if not resp.get("ok"):
            log(f"[telegram] getUpdates rechazado: {resp.get('description', resp)}")
            time.sleep(5)
            continue
        for upd in resp.get("result", []):
            offset = upd["update_id"] + 1
            try:
                if "callback_query" in upd:
                    handle_callback(upd["callback_query"])
                elif "message" in upd and "text" in upd["message"]:
                    handle_message(upd["message"])
            except Exception as e:  # una conversación con error no debe tumbar el bot
                log(f"[error] procesando actualización {upd.get('update_id')}: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
