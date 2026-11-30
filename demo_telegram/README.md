# Asistente de ventas de La Digital (demo)

Un asistente que atiende a los clientes por Telegram, responde lo que pueden responder las máquinas, y les pasa a una persona lo que necesita un asesor de verdad. Todo se ve en un panel en tu computador.

> **Es una demo.** Los precios, el inventario y los datos de pago son de mentira. No hay conexión con los sistemas reales de La Digital.

---

## Qué hace, en pocas palabras

- **Responde solo** lo sencillo: precios, si hay stock, la ficha técnica, el horario y cómo pagar.
- **Avisa a una persona** cuando el cliente quiere comprar, pide un crédito o pide una visita.
- **Agenda visitas** y avisa al cliente cuando se confirman, se cambian o se cancelan.
- **Hace seguimiento** a los clientes que dejaron de responder.
- **Le muestra al dueño** cuántas ventas hay, qué campaña vende y cómo va frente a la meta del 12 %.

---

## Antes de empezar

Necesitas:

1. Un computador con **Python 3.9 o más nuevo**. Para saber la versión, escribe `python3 --version` en la terminal.
2. Una **cuenta de Telegram** en tu celular.
3. Un **token** del bot (lo explica el paso 1).

---

## Paso 1: crear el bot en Telegram

1. Abre Telegram y busca **@BotFather**.
2. Escribe `/newbot`.
3. Ponle un nombre (por ejemplo, "La Digital Demo") y un usuario que termine en `bot`.
4. BotFather te dará un **token**: una clave larga. Guárdala para el paso 3.

> **Cuidado:** el token es como una contraseña. No lo compartas ni lo subas a internet.

---

## Paso 2: instalar lo necesario

Abre la terminal dentro de la carpeta `demo_telegram` y escribe:

```bash
pip install -r requirements.txt
```

Espera a que termine. Si aparece un error, revisa la sección "Si algo falla" al final.

---

## Paso 3: encender el bot

En la misma terminal, escribe (cambia `pega_tu_token_aqui` por tu token):

```bash
export TELEGRAM_BOT_TOKEN="pega_tu_token_aqui"
python3 bot.py
```

Cuando veas el mensaje **"Bot en marcha"**, el bot ya está atendiendo. Déjalo abierto mientras se usa la demo.

> En Windows (PowerShell), usa `$env:TELEGRAM_BOT_TOKEN="pega_tu_token_aqui"` en lugar de `export`.

---

## Paso 4: abrir el panel

Abre **otra** terminal, entra a la carpeta `demo_telegram` y escribe:

```bash
python3 dashboard.py
```

Luego abre en tu navegador: **http://127.0.0.1:8000**

Ahí verás el panel con todo lo que el asistente va atendiendo.

---

## Cómo probar la demo

Escríbele al bot desde Telegram (puedes usar otra cuenta para hacer de cliente):

| Lo que escribe el cliente | Qué pasa |
|---|---|
| `¿Cuánto cuesta el iPhone 13?` | El bot responde el precio de contado y la cuota. |
| `¿Tienen la HP 14 disponible?` | El bot dice que no hay stock y ofrece opciones parecidas. |
| `¿A qué hora abren?` | El bot responde el horario. |
| `¿Puedo pagar con Nequi?` | El bot dice las opciones de pago. |
| `Quiero financiar el MacBook Air` | Entra a la **Bandeja** con prioridad media. |
| `Quiero comprar el iPad hoy` | Entra a la **Bandeja** con prioridad alta. |
| `Ya me aprobaron el crédito del Samsung` | El cliente recibe que un asesor lo contactará. Aparece en **Créditos**. |
| `¿Puedo pasar el viernes a ver el iPad a las 3?` | Entra a **Calendario** como visita por confirmar. |

---

## Qué hay en el panel

- **Bandeja:** la fila de clientes que esperan una persona, en orden de importancia. Cada uno tiene un color de tiempo de espera: amarillo si lleva más de media hora, rojo si pasa de dos horas.
- **Créditos:** clientes que dicen que les aprobaron el crédito. El asesor los contacta directamente. Desde aquí se marca si ya se contactó, se agenda una cita o se descarta.
- **Calendario:** las visitas del mes. Arriba aparecen las visitas **por confirmar**. Al hacer clic en un día se ven sus horarios y se puede confirmar, cambiar la hora o cancelar. El cliente recibe el aviso enseguida.
- **Indicadores:** cuánto tiempo ahorró el asistente, qué pidieron los clientes y qué preguntas no entendió.
- **Gerencia:** cuántos clientes compraron frente a la meta del 12 %, cuántos están calientes, tibios o fríos, y qué campaña vende más. Aquí también se registran las ventas cerradas.

---

## Si algo falla

- **"Ya hay otra copia del bot corriendo":** cierra la terminal donde estaba el bot, o escribe `kill $(cat bot.lock)` dentro de la carpeta `demo_telegram` y vuelve a encenderlo.
- **El panel dice "Bot detenido":** el bot no está encendido. Repite el paso 3.
- **"No se pudieron leer los datos":** el panel no está encendido. Repite el paso 4.
- **El bot no responde:** revisa que el token esté bien escrito y que la terminal del bot siga abierta.
- **Las respuestas se ven como plantilla:** significa que la clave de Gemini no está configurada. El bot sigue funcionando con respuestas fijas.

---

## Para el equipo técnico

### Variables de entorno

| Variable | Para qué sirve | Valor por defecto |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Token del bot (obligatorio) | — |
| `GEMINI_API_KEY` | Clave de Google AI Studio. Sin ella usa reglas de palabras clave. | vacía |
| `GEMINI_MODEL` | Modelo de Gemini | `gemini-3.5-flash-lite` |
| `ADVISOR_CHAT_ID` | Chat donde llegan las alertas al asesor | vacía |
| `GERENCIA_CHAT_ID` | Chat de gerencia. Si no existe, se usa el del asesor. | vacía |
| `HORA_INFORME` | Hora del informe diario de gerencia | `19` |
| `HORARIO` | Texto del horario de atención | Lunes a sábado, 9 a. m. a 7 p. m. |
| `CAPACIDAD_VISITAS_HORA` | Visitas que caben en una misma hora | `1` |
| `SEGUIMIENTO_MINUTOS` | Esperas antes de cada seguimiento | `120,1440,4320` |
| `AHORRO_MIN_POR_RESPUESTA` | Minutos que se estiman ahorrados por consulta | `3` |
| `DB_PATH` | Ruta de la base de datos | `data.sqlite` |
| `DASHBOARD_PORT` | Puerto del panel | `8000` |

### Archivos principales

- `bot.py`: la conversación con el cliente y los avisos.
- `dashboard.py` y `dashboard.html`: el panel.
- `db.py`: la base de datos y el catálogo.
- `gerencia.py`: las cifras de conversión, temperatura y atribución.
- `prueba_carga.py`: simula cientos de clientes para medir la velocidad.
- `tests/`: las pruebas automáticas.

### Base de datos (`data.sqlite`)

`eventos` (cada mensaje), `citas` (visitas), `creditos_gestion`, `bandeja_gestion`, `productos` (catálogo), `fichas` (etapa y temperatura de cada cliente), `ventas`, `campanas` (costo por campaña) y `descuentos`.

### Pruebas

```bash
python3 -m unittest discover -s tests -v   # 138 pruebas automáticas
python3 prueba_carga.py 200 6              # simulación de 200 clientes
```

Las pruebas no envían mensajes reales: simulan Telegram y Gemini.

### Una sola copia del bot

Solo puede correr una copia a la vez con el mismo token. La copia activa guarda su número en `bot.lock`.

---

## Limitaciones de la demo

- Los precios, el stock, los datos de pago y el horario son ficticios.
- Las conexiones reales con Contoda, la caja y Meta Ads no están hechas: se simulan con datos de demo.
- El canal de WhatsApp oficial no está conectado. La demo usa Telegram porque no requiere verificación de empresa.
- Las notas de voz de gerencia, la auditoría del historial de chats y la asignación automática de asesoras no están construidas todavía.
- El asistente no sabe si el asesor ya llamó a un cliente de crédito, porque ese contacto ocurre fuera del sistema.
