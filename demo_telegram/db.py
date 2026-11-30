"""Almacenamiento local del bot: eventos de conversación y visitas.

Usa SQLite, que no necesita instalar nada. El archivo se crea solo la primera vez.
La ruta se puede cambiar con la variable DB_PATH.
"""
import os
import sqlite3
import time

DB_PATH = os.environ.get(
    "DB_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.sqlite"),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS eventos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creado REAL NOT NULL,
    chat_id TEXT NOT NULL,
    cliente TEXT,
    usuario TEXT,
    mensaje TEXT,
    intencion TEXT,
    prioridad INTEGER,
    producto TEXT,
    probabilidad INTEGER,
    resumen TEXT,
    atendido_por_asistente INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS citas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creado REAL NOT NULL,
    chat_id TEXT NOT NULL,
    cliente TEXT,
    producto TEXT,
    propuesta TEXT,
    cuando TEXT,
    estado TEXT NOT NULL DEFAULT 'por_confirmar',
    motivo TEXT,
    notificacion TEXT,
    cambiado REAL
);
CREATE TABLE IF NOT EXISTS creditos_gestion (
    chat_id TEXT PRIMARY KEY,
    estado TEXT NOT NULL DEFAULT 'pendiente',
    cita_id INTEGER,
    nota TEXT,
    cambiado REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS bandeja_gestion (
    chat_id TEXT PRIMARY KEY,
    estado TEXT NOT NULL DEFAULT 'pendiente',
    resuelto_en REAL,
    nota TEXT,
    cambiado REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS productos (
    orden INTEGER NOT NULL DEFAULT 0,
    key TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    categoria TEXT NOT NULL,
    gama TEXT NOT NULL,
    precio INTEGER NOT NULL,
    cuota INTEGER NOT NULL,
    stock INTEGER NOT NULL DEFAULT 0,
    pantalla TEXT NOT NULL,
    procesador TEXT NOT NULL,
    ram_gb INTEGER NOT NULL,
    almacenamiento_gb INTEGER NOT NULL,
    detalles TEXT NOT NULL,
    aliases TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS fichas (
    chat_id TEXT PRIMARY KEY,
    cliente TEXT,
    usuario TEXT,
    etapa TEXT NOT NULL DEFAULT 'cotizacion',
    temperatura TEXT NOT NULL DEFAULT 'frio',
    producto TEXT,
    origen TEXT,
    mensajes INTEGER NOT NULL DEFAULT 0,
    creado REAL NOT NULL,
    actualizado REAL NOT NULL,
    seguimiento_n INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS ventas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creado REAL NOT NULL,
    chat_id TEXT NOT NULL,
    cliente TEXT,
    producto TEXT,
    valor INTEGER NOT NULL DEFAULT 0,
    origen TEXT
);
CREATE TABLE IF NOT EXISTS campanas (
    nombre TEXT PRIMARY KEY,
    costo INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS descuentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creado REAL NOT NULL,
    solicitud TEXT NOT NULL,
    porcentaje INTEGER,
    estado TEXT NOT NULL DEFAULT 'pendiente',
    decidido REAL
);
"""

# Catálogo semilla con categorías y especificaciones reales para guardar en SQLite.
# Las claves más específicas van primero para evitar ambigüedades al buscar por texto.
PRODUCTOS_INICIALES = [
    (1, "s23", "Samsung Galaxy S23 FE", "celular", "alta", 2590000, 116000, 0,
     'Dynamic AMOLED 2X 6,4" 120 Hz', "Exynos 2200", 8, 256,
     "Cámara triple 50 MP con OIS, 5G, resistencia IP68, batería 4.500 mAh", "s23 fe,galaxy s23"),
    (2, "iphone", "iPhone 13 128GB", "celular", "alta", 2890000, 129000, 4,
     'OLED Super Retina XDR 6,1"', "Apple A15 Bionic", 4, 128,
     "Cámara dual 12 MP 4K, 5G, Face ID, resistencia IP68", "iphone 13"),
    (3, "samsung", "Samsung Galaxy A35", "celular", "media", 1190000, 58000, 9,
     'Super AMOLED 6,6" 120 Hz', "Exynos 1380", 8, 256,
     "Cámara 50 MP con OIS, batería 5.000 mAh, resistencia IP67", "a35,galaxy a35,samsung"),
    (4, "motorola", "Motorola G84", "celular", "media", 929000, 45000, 8,
     'pOLED 6,5" 120 Hz', "Snapdragon 695 5G", 8, 256,
     "Cámara 50 MP con OIS, batería 5.000 mAh, carga TurboPower 30 W", "moto,g84,moto g84"),
    (5, "xiaomi", "Xiaomi Redmi Note 13", "celular", "media", 879000, 43000, 12,
     'AMOLED 6,67" 120 Hz', "Snapdragon 685", 8, 256,
     "Cámara triple 108 MP, batería 5.000 mAh, carga rápida 33 W", "redmi,note 13"),
    (6, "hp", "HP 14 Ryzen 5", "portatil", "media", 1890000, 89000, 0,
     '14" Full HD antirreflejo', "AMD Ryzen 5 5500U", 8, 512,
     "SSD NVMe, gráficos AMD Radeon, Wi-Fi 6, peso 1,46 kg", "hp 14"),
    (7, "asus", "ASUS VivoBook 15", "portatil", "media", 2090000, 98000, 4,
     '15,6" Full HD IPS', "Intel Core i5-1235U", 16, 512,
     "SSD NVMe, apertura 180°, teclado numérico, carga rápida", "vivobook,asus 15"),
    (8, "lenovo_tab", "Lenovo Tab M11", "tablet", "entrada", 890000, 44000, 6,
     'IPS 11" 90 Hz', "MediaTek Helio G88", 8, 128,
     "Incluye lápiz óptico, 4 altavoces Dolby Atmos, batería 7.040 mAh", "tab m11,m11,tablet lenovo"),
    (9, "lenovo", "Lenovo IdeaPad 15", "portatil", "media", 2190000, 104000, 5,
     '15,6" Full HD antirreflejo', "AMD Ryzen 5 7520U", 16, 512,
     "SSD NVMe, teclado numérico, Dolby Audio, autonomía hasta 9 h", "ideapad,ideapad 15"),
    (10, "macbook", "MacBook Air M2", "portatil", "alta", 4390000, 205000, 2,
     'Liquid Retina 13,6"', "Apple M2 (8 núcleos)", 8, 256,
     "Autonomía hasta 18 h, carga MagSafe, chasis aluminio 1,24 kg", "mac,macbook air,air m2"),
    (11, "ipad", "iPad 10 generación", "tablet", "media", 2190000, 104000, 3,
     'Liquid Retina 10,9"', "Apple A14 Bionic", 4, 64,
     "Puerto USB-C, cámara horizontal 12 MP, compatible con Apple Pencil", "ipad 10"),
]

CATEGORIA_LABEL = {"celular": "Celular", "portatil": "Portátil", "tablet": "Tablet"}


# Columnas que se agregaron después: las bases creadas antes no las tienen
MIGRACIONES = {
    "fichas": {
        "seguimiento_n": "INTEGER NOT NULL DEFAULT 0",
    },
    "citas": {
        "motivo": "TEXT",
        "notificacion": "TEXT",
    },
}


def connect(path=None):
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    migrar(conn)
    sembrar_productos(conn)
    rellenar_fichas(conn)
    return conn


def sembrar_productos(conn):
    """Inserta los productos iniciales que aún no existan en la tabla productos."""
    conn.executemany(
        "INSERT OR IGNORE INTO productos "
        "(orden, key, nombre, categoria, gama, precio, cuota, stock, pantalla, procesador, ram_gb, almacenamiento_gb, detalles, aliases) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        PRODUCTOS_INICIALES,
    )
    conn.commit()


def migrar(conn):
    for tabla, columnas in MIGRACIONES.items():
        existentes = {r["name"] for r in conn.execute(f"PRAGMA table_info({tabla})")}
        for nombre, tipo in columnas.items():
            if nombre not in existentes:
                conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {tipo}")
    conn.commit()


def log_event(conn, *, chat_id, cliente, usuario, mensaje, intencion, prioridad,
              producto, probabilidad, resumen, atendido_por_asistente=False):
    conn.execute(
        "INSERT INTO eventos (creado, chat_id, cliente, usuario, mensaje, intencion, prioridad, "
        "producto, probabilidad, resumen, atendido_por_asistente) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (time.time(), str(chat_id), cliente, usuario, mensaje, intencion, prioridad,
         producto, probabilidad, resumen, int(atendido_por_asistente)),
    )
    conn.commit()


ESTADOS_CITA = ("por_confirmar", "confirmada", "cancelada", "ocupada")
ESTADOS_ACTIVOS = ("por_confirmar", "confirmada")
ESTADOS_CREDITO = ("pendiente", "contactado", "agendado", "descartado")
ESTADOS_BANDEJA = ("pendiente", "atendido", "descartado")


def create_cita(conn, *, chat_id, cliente, producto, propuesta, cuando, estado="por_confirmar"):
    """Guarda una visita propuesta por el cliente. Devuelve su id."""
    if estado not in ESTADOS_CITA:
        raise ValueError(f"estado de cita no válido: {estado}")
    cur = conn.execute(
        "INSERT INTO citas (creado, chat_id, cliente, producto, propuesta, cuando, estado) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (time.time(), str(chat_id), cliente, producto, propuesta, cuando, estado),
    )
    conn.commit()
    return cur.lastrowid


def visitas_en_la_hora(conn, cuando, excepto_id=None):
    """Cuántas visitas activas ya están en la misma fecha y hora (AAAA-MM-DDTHH)."""
    rows = conn.execute(
        "SELECT id FROM citas WHERE estado IN (?, ?) AND substr(cuando, 1, 13) = ?",
        (*ESTADOS_ACTIVOS, cuando[:13]),
    ).fetchall()
    return sum(1 for r in rows if r["id"] != excepto_id)


def get_cita(conn, cita_id):
    return conn.execute("SELECT * FROM citas WHERE id = ?", (cita_id,)).fetchone()


def set_cita_estado(conn, cita_id, estado):
    if estado not in ESTADOS_CITA:
        raise ValueError(f"estado de cita no válido: {estado}")
    conn.execute("UPDATE citas SET estado = ?, cambiado = ? WHERE id = ?", (estado, time.time(), cita_id))
    conn.commit()


def confirmar_cita(conn, cita_id, cuando=None):
    """Confirma una visita desde el panel (asignando fecha/hora si se indica) y deja pendiente el aviso."""
    if cuando is not None:
        conn.execute(
            "UPDATE citas SET cuando = ?, estado = 'confirmada', notificacion = 'confirmada', cambiado = ? WHERE id = ?",
            (cuando, time.time(), cita_id),
        )
    else:
        conn.execute(
            "UPDATE citas SET estado = 'confirmada', notificacion = 'confirmada', cambiado = ? WHERE id = ?",
            (time.time(), cita_id),
        )
    conn.commit()


def cancelar_cita(conn, cita_id, motivo=None):
    """Cancela una visita y deja pendiente el aviso al cliente."""
    conn.execute(
        "UPDATE citas SET estado = 'cancelada', motivo = ?, notificacion = 'cancelada', cambiado = ? WHERE id = ?",
        (motivo, time.time(), cita_id),
    )
    conn.commit()


def aplazar_cita(conn, cita_id, cuando):
    """Cambia la fecha y hora de una visita confirmada y deja pendiente el aviso al cliente."""
    conn.execute(
        "UPDATE citas SET cuando = ?, estado = 'confirmada', notificacion = 'aplazada', cambiado = ? WHERE id = ?",
        (cuando, time.time(), cita_id),
    )
    conn.commit()


def citas_por_notificar(conn):
    return conn.execute("SELECT * FROM citas WHERE notificacion IS NOT NULL ORDER BY cambiado").fetchall()


def marcar_notificada(conn, cita_id):
    conn.execute("UPDATE citas SET notificacion = NULL WHERE id = ?", (cita_id,))
    conn.commit()


def get_credito_gestion(conn, chat_id):
    try:
        return conn.execute("SELECT * FROM creditos_gestion WHERE chat_id = ?", (str(chat_id),)).fetchone()
    except sqlite3.OperationalError:
        return None


def listar_creditos_gestion(conn):
    """Devuelve {chat_id: fila_dict} con el estado de gestión de cada crédito."""
    try:
        rows = conn.execute("SELECT * FROM creditos_gestion").fetchall()
    except sqlite3.OperationalError:
        return {}
    return {
        r["chat_id"]: {
            "estado": r["estado"],
            "cita_id": r["cita_id"],
            "nota": r["nota"],
            "cambiado": r["cambiado"],
        }
        for r in rows
    }


def set_credito_estado(conn, chat_id, estado, *, cita_id=None, nota=None):
    """Guarda el estado de gestión de un crédito desde el panel."""
    if estado not in ESTADOS_CREDITO:
        raise ValueError(f"estado de crédito no válido: {estado}")
    conn.execute(
        "INSERT INTO creditos_gestion (chat_id, estado, cita_id, nota, cambiado) "
        "VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(chat_id) DO UPDATE SET "
        "estado = excluded.estado, "
        "cita_id = COALESCE(excluded.cita_id, creditos_gestion.cita_id), "
        "nota = excluded.nota, "
        "cambiado = excluded.cambiado",
        (str(chat_id), estado, cita_id, nota, time.time()),
    )
    conn.commit()


def get_bandeja_gestion(conn, chat_id):
    try:
        return conn.execute("SELECT * FROM bandeja_gestion WHERE chat_id = ?", (str(chat_id),)).fetchone()
    except sqlite3.OperationalError:
        return None


def listar_bandeja_gestion(conn):
    """Devuelve {chat_id: fila_dict} con el estado de atención de cada caso en bandeja."""
    try:
        rows = conn.execute("SELECT * FROM bandeja_gestion").fetchall()
    except sqlite3.OperationalError:
        return {}
    return {
        r["chat_id"]: {
            "estado": r["estado"],
            "resuelto_en": r["resuelto_en"],
            "nota": r["nota"],
            "cambiado": r["cambiado"],
        }
        for r in rows
    }


def set_bandeja_estado(conn, chat_id, estado, *, nota=None, resuelto_en=None):
    """Guarda el estado de resolución de un caso en bandeja (pendiente, atendido, descartado)."""
    if estado not in ESTADOS_BANDEJA:
        raise ValueError(f"estado de bandeja no válido: {estado}")
    now = time.time()
    if resuelto_en is None and estado == "atendido":
        resuelto_en = now
    elif estado == "pendiente":
        resuelto_en = None
    conn.execute(
        "INSERT INTO bandeja_gestion (chat_id, estado, resuelto_en, nota, cambiado) "
        "VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(chat_id) DO UPDATE SET "
        "estado = excluded.estado, "
        "resuelto_en = excluded.resuelto_en, "
        "nota = excluded.nota, "
        "cambiado = excluded.cambiado",
        (str(chat_id), estado, resuelto_en, nota, now),
    )
    conn.commit()


def _producto_dict(r):
    return {
        "key": r["key"],
        "name": r["nombre"],
        "nombre": r["nombre"],
        "categoria": r["categoria"],
        "gama": r["gama"],
        "price": r["precio"],
        "precio": r["precio"],
        "cuota": r["cuota"],
        "stock": r["stock"],
        "pantalla": r["pantalla"],
        "procesador": r["procesador"],
        "ram_gb": r["ram_gb"],
        "almacenamiento_gb": r["almacenamiento_gb"],
        "detalles": r["detalles"],
        "aliases": [a.strip() for a in (r["aliases"] or "").split(",") if a.strip()],
    }


def listar_productos(conn):
    """Todos los productos del catálogo en la base de datos, en orden de prioridad de búsqueda."""
    if conn is not None:
        try:
            rows = conn.execute("SELECT * FROM productos ORDER BY orden, key").fetchall()
            return [_producto_dict(r) for r in rows]
        except sqlite3.OperationalError:
            pass
    cols = ("orden", "key", "nombre", "categoria", "gama", "precio", "cuota", "stock",
            "pantalla", "procesador", "ram_gb", "almacenamiento_gb", "detalles", "aliases")
    return [_producto_dict(dict(zip(cols, fila))) for fila in PRODUCTOS_INICIALES]


def producto_por_key(conn, key):
    if not key:
        return None
    for p in listar_productos(conn):
        if p["key"] == key:
            return p
    return None


def productos_similares(conn, producto=None, *, categoria=None, limite=2):
    """Recomienda productos con stock de la misma categoría y características parecidas."""
    cat = producto["categoria"] if producto else categoria
    if not cat:
        return []
    excluir = producto["key"] if producto else None
    candidatos = [p for p in listar_productos(conn) if p["categoria"] == cat and p["key"] != excluir and p["stock"] > 0]
    if producto:
        candidatos.sort(key=lambda p: (
            0 if p["gama"] == producto["gama"] else 1,
            abs(p["ram_gb"] - producto["ram_gb"]) + abs(p["almacenamiento_gb"] - producto["almacenamiento_gb"]) / 128,
            abs(p["precio"] - producto["precio"]),
        ))
    else:
        candidatos.sort(key=lambda p: p["precio"])
    return candidatos[:limite]


def productos_por_criterio(conn, *, categoria=None, presupuesto=None):
    """Devuelve productos en stock filtrados por categoría y ordenados por cercanía al presupuesto."""
    disponibles = [
        p for p in listar_productos(conn)
        if p["stock"] > 0 and (categoria is None or p["categoria"] == categoria)
    ]
    if not disponibles:
        return [], []
    if presupuesto is not None:
        dentro = sorted([p for p in disponibles if p["precio"] <= presupuesto], key=lambda p: -p["precio"])
        cercanos = sorted(disponibles, key=lambda p: (abs(p["precio"] - presupuesto), p["precio"]))
        return dentro, cercanos
    disponibles.sort(key=lambda p: p["precio"])
    return disponibles, disponibles


def ultimos_mensajes_chat(conn, chat_id, limite=5):
    """Últimos mensajes recientes de ese cliente en la conversación."""
    if conn is None:
        return []
    try:
        rows = conn.execute(
            "SELECT mensaje, intencion, producto FROM eventos WHERE chat_id = ? ORDER BY id DESC LIMIT ?",
            (str(chat_id), limite),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]
    except sqlite3.OperationalError:
        return []


# ---------- Fichas, etapa y temperatura del cliente ----------
ETAPAS = ("cotizacion", "decision", "compra", "cerrado")
ETAPA_POR_INTENCION = {
    "consulta_precio": "cotizacion", "disponibilidad": "cotizacion", "ficha_tecnica": "cotizacion",
    "explorar_catalogo": "cotizacion", "metodos_pago": "cotizacion", "envios_ubicacion": "cotizacion",
    "horario": "cotizacion", "saludo_despedida": "cotizacion", "otro": "cotizacion",
    "credito_consulta": "decision", "cita_visita": "decision",
    "compra_directa": "compra", "credito_aprobado": "compra",
}
MENSAJES_TIBIO = 4  # un cliente que ya intercambió varios mensajes deja de estar frío


def temperatura_de(etapa, mensajes):
    """Caliente: ya está en compra. Tibio: está decidiendo o conversa activamente. Frío: solo cotiza."""
    if etapa in ("compra", "cerrado"):
        return "caliente"
    if etapa == "decision" or mensajes >= MENSAJES_TIBIO:
        return "tibio"
    return "frio"


def upsert_ficha(conn, chat_id, cliente, usuario, *, intencion=None, producto=None, origen=None):
    """Crea o actualiza la ficha del cliente. La etapa solo avanza, nunca retrocede."""
    ahora = time.time()
    chat_id = str(chat_id)
    ficha = conn.execute("SELECT * FROM fichas WHERE chat_id = ?", (chat_id,)).fetchone()
    etapa_nueva = ETAPA_POR_INTENCION.get(intencion, "cotizacion")
    if ficha is None:
        conn.execute(
            "INSERT INTO fichas (chat_id, cliente, usuario, etapa, temperatura, producto, origen, mensajes, creado, actualizado) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)",
            (chat_id, cliente, usuario, etapa_nueva, temperatura_de(etapa_nueva, 1), producto, origen, ahora, ahora),
        )
    else:
        etapa = max(ficha["etapa"], etapa_nueva, key=ETAPAS.index)
        mensajes = ficha["mensajes"] + 1
        conn.execute(
            "UPDATE fichas SET cliente = ?, usuario = ?, etapa = ?, temperatura = ?, producto = COALESCE(?, producto), "
            "origen = COALESCE(origen, ?), mensajes = ?, actualizado = ?, seguimiento_n = 0 WHERE chat_id = ?",
            (cliente, usuario, etapa, temperatura_de(etapa, mensajes), producto, origen, mensajes, ahora, chat_id),
        )
    conn.commit()


def get_ficha(conn, chat_id):
    return conn.execute("SELECT * FROM fichas WHERE chat_id = ?", (str(chat_id),)).fetchone()


def registrar_venta(conn, chat_id, valor, producto=None):
    """Registra una venta cerrada en caja y marca la ficha como cerrada. Devuelve el id de la venta."""
    chat_id = str(chat_id)
    ficha = get_ficha(conn, chat_id)
    if ficha is None:
        raise ValueError("No existe un cliente con ese chat.")
    cur = conn.execute(
        "INSERT INTO ventas (creado, chat_id, cliente, producto, valor, origen) VALUES (?, ?, ?, ?, ?, ?)",
        (time.time(), chat_id, ficha["cliente"], producto or ficha["producto"], int(valor), ficha["origen"]),
    )
    conn.execute("UPDATE fichas SET etapa = 'cerrado', temperatura = 'caliente', actualizado = ? WHERE chat_id = ?",
                 (time.time(), chat_id))
    conn.commit()
    return cur.lastrowid


def set_campana_costo(conn, nombre, costo):
    conn.execute("INSERT INTO campanas (nombre, costo) VALUES (?, ?) "
                 "ON CONFLICT(nombre) DO UPDATE SET costo = excluded.costo", (nombre, int(costo)))
    conn.commit()


def crear_descuento(conn, solicitud, porcentaje):
    cur = conn.execute("INSERT INTO descuentos (creado, solicitud, porcentaje) VALUES (?, ?, ?)",
                       (time.time(), solicitud, porcentaje))
    conn.commit()
    return cur.lastrowid


def get_descuento(conn, descuento_id):
    return conn.execute("SELECT * FROM descuentos WHERE id = ?", (descuento_id,)).fetchone()


def decidir_descuento(conn, descuento_id, estado):
    if estado not in ("aprobado", "rechazado"):
        raise ValueError("estado de descuento no válido")
    conn.execute("UPDATE descuentos SET estado = ?, decidido = ? WHERE id = ?", (estado, time.time(), descuento_id))
    conn.commit()


def rellenar_fichas(conn):
    """Crea la ficha de los clientes que ya tenían conversación antes de que existieran las fichas."""
    pendientes = conn.execute(
        "SELECT chat_id, MIN(creado) AS primero, MAX(creado) AS ultimo, COUNT(*) AS n FROM eventos "
        "WHERE chat_id NOT IN (SELECT chat_id FROM fichas) GROUP BY chat_id"
    ).fetchall()
    for c in pendientes:
        filas = conn.execute(
            "SELECT intencion, cliente, usuario, producto FROM eventos WHERE chat_id = ? ORDER BY creado",
            (c["chat_id"],),
        ).fetchall()
        etapa = max((ETAPA_POR_INTENCION.get(f["intencion"], "cotizacion") for f in filas), key=ETAPAS.index)
        producto = next((f["producto"] for f in reversed(filas) if f["producto"]), None)
        conn.execute(
            "INSERT INTO fichas (chat_id, cliente, usuario, etapa, temperatura, producto, origen, mensajes, creado, actualizado) "
            "VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?)",
            (c["chat_id"], filas[-1]["cliente"], filas[-1]["usuario"], etapa, temperatura_de(etapa, c["n"]),
             producto, c["n"], c["primero"], c["ultimo"]),
        )
    conn.commit()


def fichas_para_seguimiento(conn, ahora, demoras_min):
    """Clientes tibios o fríos que dejaron de responder y ya les toca el siguiente seguimiento.

    No incluye a quien ya está en compra o cerrado, ni a quien tiene una visita activa."""
    fichas = conn.execute(
        "SELECT * FROM fichas WHERE etapa IN ('cotizacion', 'decision') AND temperatura IN ('tibio', 'frio') "
        "AND seguimiento_n < ? AND NOT EXISTS (SELECT 1 FROM citas WHERE citas.chat_id = fichas.chat_id "
        "AND citas.estado IN ('por_confirmar', 'confirmada'))",
        (len(demoras_min),),
    ).fetchall()
    return [f for f in fichas if ahora >= f["actualizado"] + demoras_min[f["seguimiento_n"]] * 60]


def marcar_seguimiento(conn, chat_id, n):
    conn.execute("UPDATE fichas SET seguimiento_n = ? WHERE chat_id = ?", (n, str(chat_id)))
    conn.commit()
