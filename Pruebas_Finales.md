# Lista de pruebas finales

**Estado a las 18:35 del lunes 30 de noviembre.** Todo lo pendiente quedó verificado.
✅ hecha y verificada · ⏳ pendiente · 🔸 verificada solo con prueba automática

---

## A. Pruebas automáticas (sin Telegram)

| # | Qué se prueba | Cómo se corre | Estado |
|---|---|---|---|
| A1 | Todas las funciones (138 pruebas) | `python3 -m unittest discover -s tests -v` | ✅ 138 de 138 |
| A2 | Carga: 200 clientes, 1.200 mensajes | `python3 prueba_carga.py 200 6` | ✅ 0 errores, 0,5 ms por mensaje |
| A3 | Carga: 1.000 clientes, 6.000 mensajes | `python3 prueba_carga.py 1000 6` | ✅ 0 errores, 3,5 s en total |

---

## B. Conversación con el cliente (Telegram real)

| # | Caso | Estado |
|---|---|---|
| B1 | Precio del iPhone 13 | ✅ |
| B2 | Disponibilidad de la HP 14 (sin stock) | ✅ |
| B3 | Horario | ✅ |
| B4 | Precio del Motorola G84 | ✅ |
| B5 | Pago con Nequi (opciones, sin datos de cuenta) | ✅ |
| B6 | Financiar el MacBook (consulta de crédito, prioridad media) | ✅ |
| B7 | Compra del iPad hoy (prioridad alta) | ✅ |
| B8 | Compra de la HP 14 hoy (sin stock) | ✅ |
| B9 | Crédito aprobado del Samsung: aviso al cliente y contacto a asesora | ✅ |
| B10 | Crédito aprobado del Lenovo | ✅ |
| B11 | Propuesta de visita con día y hora | ✅ |
| B12 | Confirmación de la visita desde el panel | ✅ |
| B13 | Segunda visita a la misma hora: horario ocupado con horas libres | ✅ |
| B14 | Aplazar a una hora ocupada: se rechaza (409) | ✅ |
| B15 | Aplazar a una hora libre: el cliente recibe el aviso | ✅ aviso «se movió para el 01/12 a las 10:00» recibido en Telegram |
| B16 | Cancelar una visita con motivo: el cliente recibe el aviso | ✅ aviso con el motivo «Se agotó la unidad de exhibición» recibido en Telegram |
| B17 | Cliente llega con campaña (`/start campana_demo`) | ✅ |
| B18 | Cliente pide hablar con gerencia: alerta con botones | ✅ |
| B19 | Gerencia elige "Lo atiendo yo" | ✅ |
| B20 | `/informe` en el chat del asesor | ✅ |
| B21 | `/descuento 10% …` y aprobación con botón | ✅ |
| B22 | Seguimiento automático a las 2 h de silencio | 🔸 solo automática (requiere esperar 2 h) |

**Nota:** en B15 y B16 se usó el calendario del panel y se comprobó el aviso en el chat del cliente.

---

## C. Panel (navegador)

| # | Qué revisar | Estado |
|---|---|---|
| C1 | Bandeja: orden, semáforo de espera y detalle del cliente | ✅ revisado antes |
| C2 | Créditos: contactar, agendar o descartar | ✅ revisado antes |
| C3 | Calendario: navegación por meses, visitas tachadas y horarios del día | ✅ revisado antes |
| C4 | Indicadores: porcentajes, ahorro y preguntas sin respuesta | ✅ revisado antes |
| C5 | Gerencia: conversión, temperatura, registro de venta y costo por campaña | ✅ venta registrada desde el panel: conversión 10 %, valor $2.890.000 |
| C6 | Vista de celular: menú lateral y sin desbordes | ✅ corregido: la tabla de campañas ya no empuja el contenido |
| C7 | Modo oscuro y claro | ✅ revisado en Gerencia |

---

## D. Fallos y reinicios

| # | Caso | Estado |
|---|---|---|
| D1 | Quitar la clave de Gemini: responde con palabras clave | ✅ cubierto en pruebas automáticas |
| D2 | Abrir una segunda copia del bot: se niega a arrancar | ✅ cubierto en pruebas automáticas |
| D3 | Reiniciar el bot: no se pierde ninguna visita ni aviso | ✅ antes y después: 31 eventos, 7 visitas, 1 venta, 10 fichas |
| D4 | Un aviso que Telegram no puede entregar se descarta tras 3 intentos | ✅ verificado en vivo (aviso a un cliente de demo sin chat) |
| D5 | El panel solo responde desde esta computadora (127.0.0.1) | ✅ configurado |

---

## Orden sugerido para cerrar hoy

1. **A1 a A3:** ya están verdes.
2. **B15 y B16:** aplazar y cancelar con aviso, desde el panel.
3. **C5 a C7:** registrar una venta y revisar la vista Gerencia en celular.
5. **Limpieza (pendiente de decisión):** la base tiene datos de prueba, incluida una venta de $2.890.000 registrada hoy. Hay un respaldo en `respaldos/`.
