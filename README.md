<div align="center">

<img src="demo_telegram/logo.svg" alt="La Digital Logo" width="80" height="80" />

# La Digital · Asistente Comercial Inteligente

**Sistema de atención comercial omnicanal, filtrado de leads y panel de control gerencial**

[![Python Version](https://img.shields.io/badge/Python-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12-blue.svg?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Test Suite](https://img.shields.io/badge/Tests-143%2F143%20Passing-success.svg?style=flat-square&logo=pytest&logoColor=white)](demo_telegram/tests/)
[![SQLite Engine](https://img.shields.io/badge/Storage-SQLite%20WAL%20Mode-orange.svg?style=flat-square&logo=sqlite&logoColor=white)](demo_telegram/db.py)
[![Performance](https://img.shields.io/badge/Rendimiento->1.500%20msgs%2Fseg-brightgreen.svg?style=flat-square)](demo_telegram/prueba_carga.py)
[![Zero Setup](https://img.shields.io/badge/Setup-Zero%20Config%20%28Modo%20Local%29-purple.svg?style=flat-square)](#modo-1-prueba-rápida-local-sin-telegram-ni-tokens)
[![Status](https://img.shields.io/badge/Estado-Demo%20Comercial%20Funcional-informational.svg?style=flat-square)](demo_telegram/)

</div>

---

## 🎯 El Reto de Negocio

En **La Digital** (tienda de tecnología en Cabecera, Bucaramanga), el equipo comercial recibe un promedio de **60 a 70 chats diarios** (con picos de hasta **120 a 200 mensajes en días promocionales**). 

### El Problema
Los asesores humanos dedican más del **65 % de su jornada** a contestar preguntas rutinarias repetitivas: precios de lista, disponibilidad de stock, horarios de atención, ubicación de la tienda y métodos de pago (Nequi, Bancolombia, tarjetas). Como consecuencia, los clientes con **alta intención de compra** o con **créditos aprobados** quedan esperando en fila hasta dos horas, enfriando la venta. La tasa de conversión histórica se encuentra estancada en un **7 %**.

### La Solución Implementada
Este sistema resuelve el cuello de botella mediante una arquitectura en dos capas:
1. **Asistente Autónomo (Nivel 1):** Resuelve de inmediato consultas de catálogo, fichas técnicas, horarios y preguntas frecuentes con respuesta en milisegundos.
2. **Enrutamiento Inteligente (Nivel 2):** Detecta leads "calientes" (intención de compra directa, solicitudes de crédito o visitas a tienda) y los transfiere de inmediato a una **Bandeja de Asesores Humanos** con semáforos de SLA y prioridad por tiempo de espera.
3. **Control Gerencial:** Embudo de conversión en tiempo real, atribución de ventas por campaña publicitaria y reportes automáticos para alcanzar la meta de **elevar la conversión del 7 % al 12 %**.

---

## 🎬 Demostración Audiovisual y Pitch

Espacio dedicado para los videos de presentación y demostración del proyecto:

<div align="center">

### 1. Pitch Comercial y Solución del Reto (1 minuto 38 segundos)
*Storytelling del cliente, cuellos de botella de atención en tienda y la meta de subir la conversión del 7 % al 12 %.*  
*(Basado en el guion de producción: [Guion_Video_Google_Flow.md](Guion_Video_Google_Flow.md))*

[![Ver Pitch Comercial](https://img.shields.io/badge/▶_Ver_Video-Pitch_Comercial_La_Digital_%281m38s%29-E11D48?style=for-the-badge&logo=google&logoColor=white)](docs/La_Digital_presentacion.mp4)

<video src="docs/La_Digital_presentacion.mp4" controls width="720"></video>

> 📹 **Archivo de video:** [`docs/La_Digital_presentacion.mp4`](docs/La_Digital_presentacion.mp4) *(haz clic para ver o reproducir)*  
> 🎙️ **Narración:** voz femenina en español de Colombia, con escenas generadas en Google Flow.

---

### 2. Recorrido Técnico del Sistema (Walkthrough en Vivo)
*Demostración paso a paso: bot en Telegram, turnero en tiempo real, calendario de citas y panel de gerencia.*

[![Ver Demo Técnica](https://img.shields.io/badge/▶_Ver_Video-Demo_Técnica_%26_Walkthrough-blue?style=for-the-badge&logo=youtube&logoColor=white)](video/demo_walkthrough.mp4)

> 📹 **Archivo de video:** [`video/demo_walkthrough.mp4`](video/demo_walkthrough.mp4) *(haz clic para ver o reproducir)*

</div>

---

## 🚀 Guía de Ejecución Rápida (Para Evaluadores)

El proyecto está diseñado para que **puedas evaluarlo de inmediato**, incluso sin configurar bots ni cuentas externas:

| ¿Qué deseas probar? | ¿Requiere tokens o Telegram? | ¿Cómo se ejecuta? | ¿Qué vas a ver? |
|---|---|---|---|
| **Opción A: Panel Web y Pruebas (Recomendado)** | **NO** (Cero tokens, cero configuración) | `python3 demo_telegram/dashboard.py` o `python3 iniciar.py` | Abre el panel en `http://127.0.0.1:8000` con Bandeja, Créditos, Calendario, Indicadores y Gerencia ya cargados. |
| **Opción B: Flujo Completo con Telegram en Vivo** | **SÍ** (Toma 1 minuto con @BotFather) | `export TELEGRAM_BOT_TOKEN="tu_token"`<br>`python3 demo_telegram/bot.py` | Puedes chatear desde tu celular con el bot y ver cómo cada mensaje actualiza el panel web en tiempo real. |

---

### 🗺️ ¿Cómo interactúan los componentes al ejecutarse?

El proyecto consta de **dos procesos independientes** que se comunican a través de una base de datos local SQLite en modo WAL (lectura y escritura simultánea sin bloqueos de archivo):

```text
┌────────────────────────────────────────────────────────────────────────┐
│                   TERMINAL 1: Panel Web Administrativo                 │
│                 $ python3 demo_telegram/dashboard.py                   │
│                                                                        │
│       ➔ Abre tu navegador en: http://127.0.0.1:8000                     │
│       ➔ Muestra Bandeja, Créditos, Calendario, Indicadores y Gerencia  │
│       ➔ NO requiere tokens de Telegram ni claves de IA                 │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                  Lee y escribe en  │  demo_telegram/data.sqlite
                                    │  (Modo SQLite WAL concurrente)
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                   TERMINAL 2: Bot Asistente de Telegram                │
│                 $ export TELEGRAM_BOT_TOKEN="tu_token"                 │
│                 $ python3 demo_telegram/bot.py                         │
│                                                                        │
│       ➔ Escucha mensajes de clientes en Telegram                       │
│       ➔ Clasifica intenciones, cotiza stock y agenda visitas           │
│       ➔ Al recibir compra/crédito, actualiza el panel en tiempo real   │
└────────────────────────────────────────────────────────────────────────┘
```

> [!TIP]
> **¿Tienes poco tiempo para la evaluación?**
> Solo ejecuta la **Terminal 1** (`python3 demo_telegram/dashboard.py`) y abre `http://127.0.0.1:8000`. Todo el panel ya contiene datos históricos precargados para que puedas navegar por cada sección sin necesidad de configurar Telegram.

---

### ⚡ Opción 0: Lanzador Rápido Todo-en-Uno (`iniciar.py`)

Para máxima comodidad, el proyecto incluye un script interactivo en la raíz. Solo abre tu terminal y escribe:

```bash
python3 iniciar.py
```
*(En Windows: `python iniciar.py`)*

Verás un menú directo en consola:
```text
=================================================================
      LA DIGITAL · ASISTENTE COMERCIAL INTELIGENTE (DEMO)
=================================================================
1. Iniciar Panel Web (Dashboard en http://127.0.0.1:8000)
2. Correr las 143 Pruebas Unitarias e Integración
3. Ejecutar Prueba de Carga Masiva (200 clientes en 0.8 s)
4. Iniciar Bot de Telegram (requiere TELEGRAM_BOT_TOKEN)
5. Salir
=================================================================
```

---

### Paso a Paso Detallado: Clonar e Instalar

#### 1. Prerrequisitos
- Tener instalado **Python 3.9** o superior (`python3 --version` o `python --version` en Windows).

#### 2. Clonar el Repositorio e Instalar Dependencias
Abre una terminal y ejecuta:

```bash
git clone https://github.com/Leonardo4516/la-digital-demo.git
cd la-digital-demo
pip install -r demo_telegram/requirements.txt
```

> [!NOTE]
> Las dependencias son ultraligeras: únicamente `python-telegram-bot` (para la API de mensajería) y `google-genai` (opcional, para respuestas enriquecidas con IA). SQLite y el servidor HTTP vienen incluidos de forma nativa en Python.

---

### 🟢 Modo 1: Ejecutar el Panel Web (Sin Telegram ni tokens)

¿Quieres ver el sistema funcionando **inmediatamente** sin configurar bots, cuentas ni tokens externos? Este modo utiliza la base de datos precargada y ejecuta el panel comercial en tu navegador local.

#### 1. Iniciar el Panel Administrativo (Dashboard)
Desde la raíz del proyecto, ejecuta:

```bash
python3 demo_telegram/dashboard.py
```

Verás una salida similar a:
```text
18:50:00 [dashboard] Servidor activo en http://127.0.0.1:8000 (Ctrl+C para salir)
```

#### 2. Abrir en tu Navegador
Abre tu navegador web y entra a:
👉 **[http://127.0.0.1:8000](http://127.0.0.1:8000)**

Podrás interactuar con todas las vistas:
- **Bandeja:** Clientes en espera organizados por semáforo de tiempo (verde, amarillo, rojo).
- **Créditos:** Leads con crédito preaprobado listos para llamada del asesor.
- **Calendario:** Citas agendadas para demostración de equipos en tienda.
- **Indicadores:** Tiempo ahorrado por el asistente y preguntas frecuentes.
- **Gerencia:** Embudo térmico (frío, tibio, caliente) y meta de conversión del 12 %.

#### 3. Ejecutar la Simulación de Carga y Rendimiento
En otra pestaña de la terminal, ejecuta la prueba de estrés que simula **200 clientes concurrentes** y **1.200 mensajes**:

```bash
python3 demo_telegram/prueba_carga.py 200 6
```

**Resultado obtenido:**
```text
Clientes simulados:   200 (1200 mensajes, 200 fichas)
Tiempo total:         0.8 s (1509 mensajes por segundo)
Tiempo por mensaje:   media 0.66 ms · p95 1.15 ms · máximo 2.23 ms
Dashboard:            tablero 7.75 ms · gerencia 0.61 ms con 1200 eventos
Errores:              0
Informe de gerencia:  se genera bien
```

---

### 🔵 Modo 2: Prueba Completa con Telegram

Para probar la experiencia real conversando desde tu celular con el bot interactivo:

#### 1. Crear tu Bot en Telegram (Toma 1 minuto)
1. Abre tu aplicación de **Telegram** en el celular o computador.
2. Busca al usuario oficial **[@BotFather](https://t.me/BotFather)** y pulsa **Iniciar**.
3. Envía el comando:
   ```text
   /newbot
   ```
4. Elige un nombre visible para tu bot (por ejemplo: `La Digital Demo`).
5. Elige un nombre de usuario que termine en `bot` (por ejemplo: `ladigital_demo_bot`).
6. BotFather te responderá entregándote un **Token de Acceso HTTP API** (un texto largo con números y letras, por ejemplo: `7829103845:AAH_XYZ...`).

> [!WARNING]
> Tu token es confidencial como una contraseña. Nunca lo publiques en repositorios públicos.

#### 2. Configurar la Variable de Entorno y Encender el Bot

##### En Linux o macOS:
```bash
export TELEGRAM_BOT_TOKEN="pega_aqui_tu_token_de_botfather"
python3 demo_telegram/bot.py
```

##### En Windows (PowerShell):
```powershell
$env:TELEGRAM_BOT_TOKEN="pega_aqui_tu_token_de_botfather"
python demo_telegram/bot.py
```

##### En Windows (Símbolo del sistema / CMD):
```cmd
set TELEGRAM_BOT_TOKEN=pega_aqui_tu_token_de_botfather
python demo_telegram/bot.py
```

Cuando veas en pantalla:
```text
18:50:00 [inicio] Bot en marcha como @tu_bot_usuario (polling)...
```
¡El asistente ya está atendiendo clientes en vivo!

---

## 💬 Guía de Mensajes para Probar (Cheat Sheet de Pruebas)

Abre Telegram, busca tu bot y copia y pega estos mensajes exactos para verificar cada flujo comercial:

| # | Mensaje a Enviar | Qué Hace el Sistema | Dónde se Refleja en el Panel |
|---|---|---|---|
| **1** | `/start campana_demo` | Inicia la conversación, registra la **atribución de marketing** (`campana_demo`) y crea la ficha del cliente en etapa de **cotización (fría)**. | Pestaña **Gerencia** (ROI y costo por adquisición de campaña). |
| **2** | `¿Cuánto cuesta el iPhone 13?` | Consulta técnica con stock. El bot responde precio de contado ($2.890.000 COP), cuota a crédito ($129.000/mes) y confirma que hay **4 unidades en stock**. | Pestaña **Indicadores** (Consulta automática, ahorra 3 min al asesor). |
| **3** | `¿Tienen la HP 14 disponible?` | Consulta de producto agotado. El bot detecta stock en 0 y ofrece alternativas directas de la misma gama (ej. *ASUS VivoBook 15* o *Lenovo IdeaPad 15*). | Pestaña **Indicadores** (Métricas de demanda de producto). |
| **4** | `¿Aceptan Nequi para pagar?` | Responde métodos de pago oficiales: Nequi, Daviplata, Bancolombia, PSE y crédito directo en tienda. | Resuelto 100 % por el asistente. |
| **5** | `Quiero financiar el MacBook Air` | **Escalación por crédito**. Calienta el lead a temperatura **tibia / decisión**, genera alerta prioritaria para asesor humano. | Pestaña **Bandeja** (Fila con turnero) y **Gerencia** (Lead tibio). |
| **6** | `Ya me aprobaron el crédito del Samsung` | **Crédito confirmado**. El cliente pasa directamente a gestión especial para entrega o verificación de documentos. | Pestaña **Créditos** (Acciones de contactar, agendar o descartar). |
| **7** | `¿Puedo pasar el viernes a ver el iPad a las 3 de la tarde?` | **Agendamiento de visita**. Interpreta la fecha y hora, reserva la franja y crea una cita en estado `por_confirmar`. | Pestaña **Calendario** (Vista mensual con franjas horarias y botón de confirmar). |
| **8** | `Quiero hablar con el gerente` | **Escalación ejecutiva**. Notifica de inmediato al canal gerencial para casos especiales o quejas. | Log de auditoría y notificación al supervisor. |
| **9** | `/descuento 10% iPhone 13 para Laura` | **Flujo gerencial de descuento**. Crea solicitud de excepción de precio con botones interactivos `[Aprobar]` y `[Rechazar]` para el dueño. | Notificación interactiva a gerencia. |

---

## 🖼️ Galería Visual del Sistema

### 1. Interfaz Conversacional de Telegram
El cliente interactúa de forma natural. Las consultas rutinarias son resueltas al instante, mientras que las oportunidades comerciales son identificadas y dirigidas con precisión.

<div align="center">
  <img src="docs/screenshots/telegram_chat.png" alt="Telegram Chat Mockup" width="750" />
</div>

---

### 2. Bandeja de Atención Comercial (Turnero Humano)
Los clientes que requieren intervención humana aparecen ordenados con un turnero claro, tiempos de espera transcurridos y etiquetas de prioridad (Alta para compra directa, Media para crédito o visita).

<div align="center">
  <img src="docs/screenshots/dashboard_bandeja.png" alt="Bandeja de Atención" width="900" />
</div>

---

### 3. Gestión de Créditos Aprobados
Sección dedicada para cerrar ventas de clientes con crédito preaprobado. Permite al asesor marcar contacto realizado, programar cita de entrega con un clic o archivar la solicitud.

<div align="center">
  <img src="docs/screenshots/dashboard_creditos.png" alt="Gestión de Créditos" width="900" />
</div>

---

### 4. Calendario de Visitas a Tienda Cabecera
Control visual de demostraciones y entregas en tienda por día y hora. El asesor puede confirmar la visita (enviándole un mensaje automático al cliente por Telegram), reprogramar la franja o cancelarla si no asiste.

<div align="center">
  <img src="docs/screenshots/dashboard_calendario.png" alt="Calendario de Visitas" width="900" />
</div>

---

### 5. Indicadores Operativos y de Rendimiento
Métricas de productividad: horas de trabajo manual ahorradas a los asesores comerciales, desglose de intenciones atendidas y lista de preguntas que requirieron soporte para mejora continua.

<div align="center">
  <img src="docs/screenshots/dashboard_indicadores.png" alt="Indicadores Operativos" width="900" />
</div>

---

### 6. Tablero de Gerencia y Embudo de Conversión
Monitoreo de la meta clave: **subir la tasa de conversión al 12 %**. Muestra el desglose de prospectos según su temperatura (fríos, tibios, calientes), el valor monetario de ventas cerradas y el rendimiento por campaña publicitaria de origen.

<div align="center">
  <img src="docs/screenshots/dashboard_gerencia.png" alt="Tablero Gerencial" width="900" />
</div>

---

## 🧪 Verificación y Suite de Pruebas

El sistema cuenta con una batería de **143 pruebas automatizadas** que validan la lógica de negocio, concurrencia, semáforos, calendario y transiciones de estado sin depender de conexiones a internet ni costos de API.

### Ejecutar las Pruebas Unitarias e Integración
Desde la raíz del proyecto:

```bash
python3 -m unittest discover -s demo_telegram/tests -v
```

**Resultado esperado:**
```text
----------------------------------------------------------------------
Ran 143 tests in 6.273s

OK
```

### Ejecutar Benchmark de Carga Masiva
Para verificar la estabilidad y rendimiento del motor de base de datos bajo condiciones de alta concurrencia:

```bash
python3 demo_telegram/prueba_carga.py 200 6
```

---

## 🏗️ Arquitectura y Estructura del Código

El diseño del proyecto prioriza **simplicidad radical**, **cero dependencias complejas de base de datos** y **máxima velocidad de respuesta**.

```text
la-digital-demo/
├── README.md                      # Documentación maestra y onboarding (este archivo)
├── iniciar.py                     # Lanzador interactivo en consola (menú [1-5])
├── Guion_Video_Google_Flow.md      # Guion del pitch audiovisual (80 s, 8 escenas)
├── Plan_Proyecto_Reto.md           # Plan de arquitectura y fases del reto
├── Propuesta_Fase1_Actualizada.md # Respuestas técnicas y propuesta comercial
├── Pruebas_Finales.md              # Matriz de aseguramiento de calidad (QA)
├── video/                         # Videos del proyecto y pistas de narración
│   ├── README.md                  # Especificación de los videos
│   ├── pitch_la_digital.mp4       # Video de pitch comercial (80 s)
│   └── audio/                     # 8 pistas de locución (n1.mp3 a n8.mp3)
├── docs/
│   └── screenshots/               # Capturas visuales del dashboard y flujos
│       ├── dashboard_bandeja.png
│       ├── dashboard_calendario.png
│       ├── dashboard_creditos.png
│       ├── dashboard_gerencia.png
│       ├── dashboard_indicadores.png
│       └── telegram_chat.png
└── demo_telegram/                 # Módulo ejecutable de la demo
    ├── logo.svg                   # Identidad corporativa de La Digital
    ├── bot.py                     # Motor conversacional y lógica de Telegram
    ├── dashboard.py               # Servidor web local HTTP (ThreadingHTTPServer)
    ├── dashboard.html             # Interfaz web responsiva (CSS nativo, sin dependencias)
    ├── gerencia.py                # Lógica analítica, embudo térmico y atribución
    ├── db.py                      # Capa de almacenamiento SQLite y catálogo semilla
    ├── prueba_carga.py            # Script de benchmarking y estrés (200 usuarios)
    ├── requirements.txt           # Dependencias Python mínimas
    ├── data.sqlite                # Base de datos local (creada automáticamente)
    └── tests/                     # Suite de pruebas automatizadas (143 tests)
        ├── test_bot.py
        ├── test_dashboard.py
        ├── test_db.py
        └── test_gerencia.py
```

### Componentes Clave:
- **`bot.py`**: Gestiona el ciclo de vida del bot de Telegram, el parser de intenciones por lenguaje natural (con fallback a reglas heurísticas ultrarrápidas), los semáforos de SLA y el envío de notificaciones a los canales de asesores y gerencia.
- **`dashboard.py`**: Servidor HTTP nativo en Python (`127.0.0.1:8000`) de cero dependencias externas. Lee la base de datos en modo seguro y expone endpoints REST simples para actualizar el estado de las citas y la bandeja.
- **`gerencia.py`**: Calcula los ratios de conversión contra la meta del 12 %, actualiza la temperatura del cliente en cada interacción y procesa solicitudes de descuento gerencial.
- **`db.py` y SQLite WAL**: Configura el esquema relacional con 8 tablas (`eventos`, `citas`, `creditos_gestion`, `bandeja_gestion`, `productos`, `fichas`, `ventas`, `campanas`, `descuentos`). El modo **WAL (Write-Ahead Logging)** permite que el bot escriba eventos y el dashboard lea concurrentemente sin bloqueos de archivo.

### Catálogo Semilla Precargado
El sistema incluye 11 productos tecnológicos representativos de las líneas clave de La Digital:
- **Celulares:** iPhone 13 128GB, Samsung Galaxy S23 FE, Samsung Galaxy A35, Motorola G84, Xiaomi Redmi Note 13.
- **Portátiles:** MacBook Air M2, HP 14 Ryzen 5, ASUS VivoBook 15, Lenovo IdeaPad 15.
- **Tablets:** iPad 10 generación, Lenovo Tab M11.

---

## 🔧 Resolución de Problemas (Troubleshooting)

### 1. El puerto 8000 ya está ocupado por otra aplicación
Si al iniciar `dashboard.py` recibes un error tipo `[Errno 98] Address already in use`:
- **Solución A:** Ejecuta el dashboard en otro puerto mediante la variable de entorno:
  ```bash
  # Linux / macOS
  DASHBOARD_PORT=8080 python3 demo_telegram/dashboard.py
  
  # Windows PowerShell
  $env:DASHBOARD_PORT="8080"; python demo_telegram/dashboard.py
  ```
  Luego abre en tu navegador: `http://127.0.0.1:8080`.
- **Solución B:** Libera el puerto en Linux/Mac ejecutando:
  ```bash
  fuser -k 8000/tcp
  ```

### 2. Error "Ya hay otra copia del bot corriendo" (`bot.lock`)
El bot implementa un mecanismo de bloqueo (`demo_telegram/bot.lock`) para evitar que dos procesos atiendan el mismo token a la vez (lo que provocaría respuestas duplicadas en Telegram):
- Si el proceso anterior se cerró abruptamente, elimina el archivo de bloqueo:
  ```bash
  rm demo_telegram/bot.lock
  ```
- O cierra la instancia previa con:
  ```bash
  kill $(cat demo_telegram/bot.lock) 2>/dev/null || rm demo_telegram/bot.lock
  ```

### 3. Reiniciar la Base de Datos al Estado Inicial
Si durante tus pruebas hiciste muchas pruebas y deseas volver a tener la base de datos limpia con solo el catálogo semilla:
1. Detén el bot y el dashboard (`Ctrl + C`).
2. Elimina el archivo `data.sqlite` y sus temporales:
   ```bash
   rm demo_telegram/data.sqlite*
   ```
3. Al encender nuevamente el bot o el dashboard, `db.connect()` recreará automáticamente las tablas y sembrará el catálogo de productos fresco.

### 4. Preguntas Frecuentes sobre Variables de Entorno
| Variable | Descripción | Valor por Defecto |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Token otorgado por @BotFather (requerido para Modo 2) | Ninguno |
| `DASHBOARD_PORT` | Puerto de red para la interfaz web | `8000` |
| `DB_PATH` | Ruta del archivo SQLite | `demo_telegram/data.sqlite` |
| `GEMINI_API_KEY` | Clave opcional de Google AI Studio para respuestas con IA generativa | Vacío (usa motor heurístico offline) |
| `ADVISOR_CHAT_ID` | ID del chat o grupo de Telegram donde se envían alertas de asesores | Vacío |
| `GERENCIA_CHAT_ID` | ID del chat de gerencia para autorizaciones y reportes diarios | Vacío |

---

<div align="center">
  <small>Desarrollado para el reto comercial y técnico de <b>La Digital</b> · Bucaramanga, Colombia.</small>
</div>
