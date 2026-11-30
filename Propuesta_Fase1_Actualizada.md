# Propuesta técnica: Fase 1, La Digital (reto actualizado)

## 1. Resumen

**Objetivo único de la Fase 1:** subir la conversión de **7 % a 12 %** sobre 60–70 conversaciones nuevas al día. Eso equivale a pasar de unos 136 equipos vendidos al mes a unos 234. Solo cuando se logre, La Digital escala la pauta a 120–200 chats diarios.

**Cómo lo abordo:** un asistente que conversa de forma cercana y deriva a una asesora humana cuando el cliente llega a la compra, un CRM que guarda la ficha de cada cliente, seguimientos automáticos por temperatura, atribución de cada venta a su campaña, y un asistente privado para gerencia. Todo se mide con una sola cifra: la conversión.

**Qué es demo y qué es propuesta.** La demo corre en Telegram porque no requiere verificación de empresa. En producción el mismo flujo corre sobre la API oficial de WhatsApp. Lo que dependa de sistemas de La Digital (Contoda, caja, Meta Ads) se simula con datos ficticios y se declara abajo como pendiente de validar.

## 2. Los siete pilares: estado real

| Pilar | Estado | Qué hay |
|---|---|---|
| 1. Auditoría del historial de chats | **Propuesta** | No construido. Método en la respuesta 1. |
| 2. CRM centralizado + API oficial | **Parcial** | CRM construido: ficha por cliente (etapa, temperatura, origen), historial de mensajes, bandeja de gestión. WhatsApp API oficial: propuesta (la demo usa Telegram). Falta asignación automática a asesoras. |
| 3. Contoda y catálogo web | **Parcial** | El catálogo vive en una tabla con precio, stock y especificaciones, y el bot nunca inventa datos. Esa tabla simula a Contoda: se reemplaza por su API sin tocar el resto. Colores: no incluidos. |
| 4. Venta consultiva pregunta a pregunta | **Parcial** | Respuestas cortas y cálidas redactadas con IA, memoria de la conversación, derivación a asesora en compra o crédito con su ficha. No hay un guion fijo de preguntas de calificación. |
| 5. Seguimiento inteligente | **Construido** | Temperatura Caliente, Tibio y Frío. Seguimientos automáticos a las 2 h, 24 h y 72 h, que se detienen si el cliente responde, agenda una visita o llega a la compra. |
| 6. Atribución de Meta Ads | **Construido en demo** | Origen por enlace de campaña, registro de venta en caja, conversión y costo por venta por campaña. En producción el origen llega del anuncio de WhatsApp. |
| 7. Asistente gerencial | **Construido en Telegram** | Informe diario, escalación cuando un cliente pide gerencia, aprobación de descuentos con botones. Falta: notas de voz y canal exclusivo de WhatsApp. |
| Hito del 12 % | **Construido** | Vista Gerencia: conversión actual contra base 7 % y meta 12 %, ventas que faltan, registro de ventas. |

**Otras funciones ya construidas y probadas:** visitas a la tienda con calendario, validación de horario ocupado con horas alternativas, cancelar o aplazar con aviso inmediato al cliente, créditos con contacto directo de la asesora, métodos de pago, ficha técnica y exploración del catálogo por presupuesto, y un dashboard que se actualiza en tiempo real.

**Pruebas:** 138 pruebas automáticas pasan. Prueba de carga: 1.200 mensajes simulados (200 clientes) en 0,6 s y 6.000 mensajes en 3,5 s, sin errores, con el tablero calculándose en menos de 35 ms. Esa cifra no incluye el tiempo de la IA ni de WhatsApp (ver riesgos).

## 3. Respuestas al cuestionario

### 1. Herramientas sugeridas
- **Canal:** WhatsApp Cloud API oficial, con un número verificado de La Digital.
- **CRM:** propio y ligero, sobre PostgreSQL. Lo prefiero a un CRM comercial porque la propiedad intelectual queda en La Digital, no hay licencia por asesora, y la ficha, la temperatura y la atribución se ajustan a su negocio. Si prefieren uno comercial (Kommo, HubSpot), el diseño se integra por API.
- **IA:** un modelo de lenguaje pequeño y rápido (Gemini Flash-Lite en la demo) para clasificar, resumir y redactar con tono cercano. Si falla, el sistema responde con reglas de palabras clave y nunca se detiene. La IA no tiene permiso de enviar datos que no vengan del catálogo.
- **Costos (supuestos, por validar):** servidor pequeño del orden de 20–40 USD al mes; la IA cuesta centavos por cada cien conversaciones con este tipo de modelo; WhatsApp cobra por conversación según la tarifa vigente de Meta. Las cifras reales las confirmo con sus datos financieros, que el reto indica compartir de forma presencial.
- **Seguridad:** claves en variables de entorno, nunca en el código; el panel solo escucha en la red local; datos personales bajo la Ley 1581 de 2012 (autorización, mínimo necesario, acceso restringido).
- **Escalabilidad:** la prueba de carga muestra margen amplio en la parte propia. El límite real será la IA y los topes de Meta, que se resuelven con cola de mensajes y varios procesos.

### 2. Integración con Contoda
- **Método preferido:** API de Contoda si la tiene. Si no, una exportación programada (cada 1–5 minutos) o una réplica de solo lectura de la base, más la lectura del catálogo web actualizado por el personal.
- **Reglas:** el bot lee precio, stock, capacidades y colores de una sola interfaz con memoria breve. Si la consulta falla, dice que confirma con un asesor y no inventa.
- **En la demo:** la tabla de productos con precios, stock y especificaciones hace de Contoda. Cambiarla por la real no modifica la conversación.
- **Pendiente de validar con La Digital:** si Contoda tiene API, qué datos expone y cómo se actualiza el catálogo web.

### 3. Atención humanizada
- Una pregunta por mensaje, máximo unas 45 palabras, sin bloques ni listas largas, en español colombiano.
- El asistente clasifica la etapa del cliente: **Cotización, Decisión o Compra**. En Compra, o ante un crédito o una retoma, deriva a una asesora con la ficha completa.
- La IA redacta con tono cálido, pero los datos (precios, horarios, medios de pago) salen de fuentes controladas. No saluda dos veces ni suena a contestadora.
- **Pendiente:** un guion fijo de preguntas de calificación (para qué lo usa, presupuesto, forma de pago, retoma). El asistente hoy reacciona a lo que dice el cliente.

### 4. Créditos y retomas
- **Crédito:** el bot no aprueba ni verifica. Avisa al cliente que una asesora lo contacta directamente, y la asesora recibe el contacto y la ficha. El estudio lo hace La Digital. (Construido.)
- **Retoma (propuesta):** el bot recoge marca, modelo, capacidad, estado de pantalla y batería, accesorios y fotos del equipo usado, y las pasa en la ficha para que la asesora avalúe. (No construido.)

### 5. Seguimiento inteligente
- **Temperatura:** Caliente si está en compra o ya cerró; Tibio si está decidiendo (pidió crédito, agendó visita) o lleva varios mensajes; Frío si solo cotiza.
- **Secuencias:** a las 2 h, 24 h y 72 h de silencio, un mensaje corto con una sola pregunta, sin presionar. Se detienen si el cliente responde, tiene una visita agendada o llega a la compra.
- **Con WhatsApp:** fuera de la ventana de 24 horas se usan plantillas aprobadas por Meta.

### 6. Atribución en Meta Ads
- El anuncio de Click-to-WhatsApp entrega a la conversación su origen (campaña y anuncio). Se guarda en la ficha.
- La venta se registra cuando se factura en caja (hoy con un botón; en producción desde la facturación de Contoda).
- **Costo por venta** = gasto de la campaña ÷ ventas atribuidas. El gasto se ingresa a mano en la demo y puede leerse de la API de Meta en producción.
- Con la API de Conversiones, las ventas reales se devuelven a Meta para que optimice a ventas y no a clics.

### 7. Asistente gerencial interactivo
- **Informe diario** a la hora configurada: conversaciones nuevas, ventas, conversión contra la meta, temperaturas, visitas y créditos pendientes. También a demanda con `/informe`.
- **Escalación:** si un cliente pide hablar con gerencia, gerencia recibe la alerta con dos botones: "lo atiendo yo" o "que lo atienda la asesora", y el cliente recibe el aviso correspondiente.
- **Descuentos:** la asesora escribe `/descuento 10% iPhone 13 para Laura` y gerencia aprueba o rechaza con un botón. Se guarda quién decidió y cuándo.
- **Pendiente:** notas de voz (transcripción con IA y decisión) y el número de WhatsApp exclusivo de gerencia.

### 8. Recomendación sobre la pauta
Mi opinión profesional: **no escalar el presupuesto hasta cumplir el 12 %**, como ya plantea el reto, y mientras tanto sí conviene ordenar la pauta:
- Medir por **costo por venta**, no por costo por clic ni por mensaje.
- Campañas de Click-to-WhatsApp separadas por línea (celulares, portátiles, Apple), para saber cuál vende.
- Enviar las ventas a Meta con la API de Conversiones para que optimice a compradores.
- Pausar los anuncios en horas sin atención y probar creativos con precio y financiación visibles.
Si la conversión no mejora con la atención ordenada, el problema es la respuesta, no la pauta, y duplicar el gasto solo duplicaría el costo por venta.

### 9. Cronograma, costos y propiedad
| Semana | Entregable |
|---|---|
| 0 | Validación con La Digital: accesos, Contoda, número de WhatsApp, línea base de conversión. Se inicia el trámite de verificación de Meta. |
| 1–2 | WhatsApp API oficial, CRM con asignación a asesoras, integración con el catálogo y Contoda. |
| 3 | Seguimientos con plantillas, atribución con Meta y registro de ventas desde facturación. |
| 4 | Asistente gerencial en WhatsApp, auditoría del historial, piloto con tráfico real. |
| 5–8 | Medición semanal contra el 12 %, ajustes de guion y de pauta. Decisión de escalar. |

- **Costos de operación:** los supuestos están en la respuesta 1; las cifras definitivas dependen de datos que se comparten de forma presencial.
- **Propiedad intelectual:** el 100 % del código, las bases de datos, las plantillas y la documentación son de La Digital. El código se entrega en un repositorio a su nombre, sin dependencias propietarias, y las cuentas de Meta, Google y el servidor quedan a nombre de La Digital. No retengo derechos sobre la solución.

## 4. Riesgos y límites que declaro

- **La IA y WhatsApp son el cuello de botella, no el sistema propio.** La prueba de carga no los incluye. Con la IA, cada respuesta tarda unos segundos; para ráfagas de 200 chats se necesita cola de mensajes y varios procesos.
- **El 12 % no está garantizado:** depende de la calidad de la atención humana y de la pauta, no solo del sistema. La solución lo mide cada día para corregir a tiempo.
- **Migración a WhatsApp API:** el número que hoy usan en la app se debe migrar o liberar, y Meta revisa la cuenta. Se mantiene la app mientras se completa.
- **Lo que no pude validar:** Contoda, la caja y las métricas financieras. Todo lo que dependa de ellos queda marcado como supuesto.

## 5. Guion de la demostración (4 minutos)

1. Un cliente llega por un enlace de campaña y pregunta por un celular: el asistente responde con precio y ficha, con una sola pregunta.
2. Pregunta cómo pagar: el asistente lista las opciones sin inventar datos.
3. Propone una visita: queda agendada, la asesora la confirma desde el panel y el cliente recibe el aviso. Otra persona pide la misma hora y recibe horas alternativas.
4. Otro cliente dice que le aprobaron el crédito: se pasa a una asesora con su ficha, sin que el bot lo verifique.
5. Un cliente pide al gerente: gerencia decide quién lo atiende.
6. En la vista **Gerencia**: temperatura de los clientes, ventas por campaña, conversión contra el 12 %.
