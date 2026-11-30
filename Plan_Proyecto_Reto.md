# Plan del proyecto: Tecnología al servicio de las personas (La Digital)

## 1. Qué pide el reto

**Misión:** actuar como talento tecnológico de La Digital. Analizar la situación y proponer una solución que ayude al negocio a operar mejor, recuperar oportunidades de venta y fortalecer la atención al cliente. El reto es abierto: se puede usar desarrollo propio, herramientas existentes, integraciones o una combinación.

**Condición esencial:** la tecnología debe apoyar al equipo, no convertir la experiencia del cliente en algo impersonal, artificial o robotizado.

**Entregables (obligatorios):**

| # | Entregable | Qué debe contener |
|---|---|---|
| 1 | Diagnóstico del negocio | Problemas, causas posibles e impacto. Separar hechos de hipótesis. Preguntas que harías al cliente. |
| 2 | Propuesta de solución | Cómo funciona, quién la usa, qué procesos mejora, por qué tomas cada decisión y cómo se mantiene la calidad humana. |
| 3 | Demostración | Prototipo, flujo interactivo, simulación o prueba de concepto. Debe mostrar un caso de **crédito aprobado** hasta su posible cierre. |
| 4 | Plan de implementación | Primeras acciones priorizadas, evolución por etapas, datos, integraciones, riesgos, dependencias y forma de medir impacto. |

**Condiciones de entrega:** presentación breve o documento, y si aplica enlace, video o archivo del prototipo. Preparar para sustentar y responder preguntas. Se puede usar IA, siempre que la persona pueda explicar y defender el trabajo. Usar datos ficticios; no se necesita acceso a sistemas internos. Lo que no se conozca se declara como supuesto o pendiente de validación.

**Criterios de evaluación:** comprensión del negocio, capacidad de priorización, viabilidad técnica, atención humana, claridad de la demostración, impacto esperado y capacidad de explicar las decisiones.

## 2. Contexto del negocio

- **Empresa:** La Digital, comercio en Cabecera (Bucaramanga) que vende celulares y computadores.
- **Canal de adquisición:** pautas de Meta (Facebook / Instagram), que llevan conversaciones a WhatsApp.
- **Volumen:** 80 a 120 conversaciones diarias (dato del reto). El equipo no alcanza a responder ni a dar seguimiento oportuno a todas.
  - **Supuesto (por validar):** el reparto entre mensajes y llamadas no se conoce. Para dimensionar la solución se asume 80 % mensajes y 20 % llamadas. Las llamadas se atienden con devolución de llamada, así que su carga real depende de cuántas se conviertan en pedido de devolución.
- **Canal actual:** solo usan la app de WhatsApp (no la API de WhatsApp Business). Esto implica migrar a la API para automatizar mensajes.
- **Sistemas actuales:** ya cuentan con sistema de inventario y facturación.
- **Problemas reportados:**
  - Oportunidades perdidas, incluso después de que el cliente obtiene la aprobación de su crédito.
  - Poca trazabilidad comercial.
  - Interés en incorporar un CRM.
  - Interés en automatizar procesos administrativos y contables.

## 3. Diagnóstico

### 3.1 Hechos (lo que dice el reto)
- 80 a 120 conversaciones al día que el equipo no alcanza a atender.
- Seguimiento insuficiente y poco oportuno.
- Ventas perdidas después de la aprobación de crédito.
- Falta de trazabilidad (no se sabe bien en qué etapa va cada cliente).
- No hay CRM.

### 3.2 Hipótesis (por validar)
1. **Sin priorización:** las conversaciones se atienden por orden de llegada, no por valor o urgencia. Un cliente con crédito aprobado puede esperar lo mismo que alguien que solo pregunta precios.
2. **Respuestas tardías:** el tiempo de primera respuesta es alto, y eso enfría al cliente que está comparando.
3. **Información de crédito no llega a ventas:** la aprobación ocurre en una entidad o proceso separado y el asesor no se entera a tiempo, o nadie hace seguimiento.
4. **Consultas repetitivas:** una parte grande de las conversaciones son preguntas frecuentes (precio, disponibilidad, horarios, requisitos de crédito) que consumen tiempo de asesor.
5. **Datos dispersos:** la información vive en WhatsApp, Meta, inventario y facturación, sin conexión entre ellos.
6. **Sin responsable claro por conversación:** no se sabe quién tiene cada cliente ni qué se le prometió.

### 3.3 Impacto esperado del problema
- Pérdida directa de ventas ya cercanas al cierre (créditos aprobados).
- Costo de pauta de Meta desperdiciado en leads que no se atienden.
- Carga operativa alta y riesgo de desgaste del equipo.
- Decisiones comerciales sin datos (no se sabe qué canal o producto convierte).

### 3.4 Preguntas que haría al cliente
1. ¿Cuál es el tiempo promedio de primera respuesta hoy? ¿Y en horas pico?
2. ¿Cuántas conversaciones terminan en venta por semana? ¿Cuántas en crédito?
3. ¿Cómo se entera el equipo de que un crédito fue aprobado? ¿Por quién y por qué canal?
4. ¿Cuántos asesores atienden WhatsApp y cómo se reparte el trabajo?
5. ¿Qué datos registra hoy el sistema de inventario y facturación? ¿Tiene API o exportación?
6. ¿Ya tienen cuenta de WhatsApp Business API o usan la app normal? (Respondido: solo usan la app.)
7. ¿Qué consultas se repiten más? ¿Cuál es el porcentaje aproximado?
8. ¿Tienen métricas hoy (conversión, ticket promedio, costo por lead)?
9. ¿Qué presupuesto hay para herramientas y desarrollo?
10. ¿Hay horario de atención nocturno o fines de semana con mensajes?

## 4. Propuesta de solución

### 4.1 Idea central
Un **tablero comercial con IA de apoyo**, donde la IA organiza y sugiere, y el asesor humano decide y envía. La IA no vende sola: prepara el trabajo para que la persona atienda mejor.

### 4.2 Cómo funciona
1. **Entrada unificada.** Todas las conversaciones (WhatsApp, y luego otros canales) llegan a una bandeja única con un registro de cliente en el CRM.
2. **Clasificación automática.** Un modelo de lenguaje etiqueta cada conversación con: intención (compra, crédito, soporte, garantía, consulta general), producto de interés, urgencia, etapa del embudo y probabilidad de cierre estimada.
3. **Respuesta a lo repetitivo.** Un asistente responde solo preguntas frecuentes y datos de inventario (disponibilidad, precio de lista, horarios, requisitos generales). Al primer indicio de intención de compra o de un tema de crédito, pasa a un humano y lo dice claramente al cliente.
4. **Cola priorizada.** Cada asesor ve su bandeja ordenada: primero créditos aprobados sin cerrar y clientes con alta intención, después consultas simples. Cada conversación muestra su tiempo de espera.
5. **Resumen para el asesor.** Antes de responder, el asesor ve un resumen de 3 a 4 líneas: qué quiere el cliente, qué se le prometió, en qué etapa va. Esto mantiene la atención personalizada.
6. **Recuperación de oportunidades.** Cuando un crédito queda aprobado y el cliente no avanza en X horas, el sistema genera un borrador de seguimiento personalizado con el nombre, el producto y el estado del crédito. **El asesor revisa y aprueba antes de enviar.** Si el cliente no responde, se programa un segundo seguimiento.
7. **Dashboard administrativo.** Muestra solo lo que requiere atención humana, más unos pocos indicadores del día (sección 4.7).

### 4.3 Cómo se protege la atención humana
- El humano siempre cierra la venta y firma los compromisos.
- La IA nunca envía mensajes de venta sin aprobación del asesor (en el MVP).
- El bot se identifica como asistente y transfiere al humano cuando el cliente lo pide o cuando la consulta es sensible.
- El asesor puede editar cualquier borrador. Las respuestas de la IA son sugerencias, no mensajes finales.
- Se mide la satisfacción (encuesta corta al cierre) para vigilar que el trato no se deteriore.

### 4.4 Decisiones de diseño y su justificación
| Decisión | Por qué |
|---|---|
| IA como priorizador y redactor, no como vendedor autónomo | Protege la condición de atención humana y reduce el riesgo de respuestas erradas. |
| Aprobación humana antes de enviar | Control de calidad y cumplimiento de políticas de Meta sobre mensajes. |
| Empezar con FAQs y no con todo el flujo | Atacar primero la carga más repetitiva con el menor riesgo. |
| Recuperación de créditos aprobados como caso estrella | Es el dolor más costoso y el que el reto pide demostrar. |
| CRM propio simple en el MVP, con integración después | Reduce dependencias y permite mostrar valor rápido. |
| Datos ficticios para la demo | Así lo pide el reto y evita depender de sistemas internos. |

### 4.5 Stack técnico sugerido
- **Backend:** Python con FastAPI (o Node.js con Express). API REST.
- **Base de datos:** PostgreSQL. Tablas de clientes, conversaciones, mensajes, oportunidades, créditos, etapas y asesores.
- **IA:** API de Claude para clasificación, resumen y redacción de borradores, con salida estructurada en JSON.
- **Frontend:** React o Next.js para la bandeja, la cola priorizada y el dashboard. Alternativa más rápida: Streamlit para la demo.
- **Mensajería:** WhatsApp Cloud API de Meta (webhook de entrada y envío). En el MVP, se simula con un generador de conversaciones de prueba.
- **Integraciones futuras:** inventario y facturación (API o exportación), Meta Ads (origen de cada lead).
- **Despliegue de demo:** Docker Compose para levantar todo con un comando.

### 4.6 Lo que queda fuera del MVP
- Integración real con el sistema de inventario y facturación.
- Automatización contable completa.
- Envío automático de mensajes sin aprobación humana.
- Modelo entrenado con datos reales de la empresa.

### 4.7 Dashboard administrativo (etapa 1)

**Principio:** el dashboard no es un registro de todas las conversaciones. Muestra solo lo que necesita una decisión humana. Lo que el asistente ya resolvió se cuenta en los indicadores, pero no ocupa espacio en la pantalla.

**Qué aparece en la bandeja de atención:**

| Caso | Prioridad | Qué muestra |
|---|---|---|
| Crédito aprobado con borrador pendiente | Alta | Cliente, producto, probabilidad de cierre, resumen y borrador de seguimiento |
| Compra directa o intención de compra | Alta | Cliente, producto, probabilidad de cierre y resumen |
| Consulta de crédito | Media | Cliente, producto, resumen y hora del último mensaje |
| Soporte o garantía | Por definir | Se define con el cliente en la etapa 0 |

**Qué no aparece (lo resuelve el asistente):** consultas de precio, disponibilidad, horario y mensajes sin intención clara. Solo cuentan en los indicadores.

**Indicadores del día:**
- Conversaciones recibidas.
- Resueltas por el asistente sin intervención humana (precio, disponibilidad y horario).
- Pendientes de un asesor (prioridad alta y media).
- Borradores esperando aprobación.
- Créditos aprobados detectados.
- Tiempo de primera respuesta de un asesor: requiere registrar la hora de cada respuesta humana, por eso se mide desde la etapa 2.

**Fuente de datos:** las tablas `eventos` y `borradores` de la base que usa el bot. El dashboard solo lee. En la demo, los botones Aprobar y Descartar siguen en Telegram. En la etapa 2 pueden pasar al dashboard.

**Conexión en la demo:** un servidor local lee la base en modo solo lectura y entrega los datos a la página. Nada sale de la computadora. Publicar el dashboard en internet requiere autorización expresa y control de acceso, porque muestra datos de clientes.

**Criterios de aceptación:**
1. Una consulta de precio no aparece en la bandeja, pero sí suma al contador del asistente.
2. Un crédito aprobado aparece con prioridad alta y su borrador.
3. Un mensaje nuevo al bot se refleja en el dashboard al actualizarse.
4. Con la base vacía o el bot apagado, el dashboard muestra un estado vacío claro y no falla.

**Nota de implementación:** el código del dashboard se escribe después de aprobar este plan y con el modelo de programación que defina el equipo. Este documento se redactó como planeamiento y análisis.

## 5. Demostración propuesta

**Guion del caso de crédito aprobado (3 a 4 minutos):**

1. Se muestra la bandeja con 80 conversaciones simuladas, clasificadas por intención y urgencia.
2. Llega un mensaje de "¿Cuánto cuesta el iPhone X a cuotas?". El asistente responde con precio y requisitos, sin intervención humana.
3. Llega un mensaje: "Ya me aprobaron el crédito, ¿cómo sigo?". El sistema lo marca como **alta prioridad**, pasa a humano y muestra el resumen.
4. Un asesor abre la conversación, ve el resumen y responde.
5. El cliente no responde en 24 horas. El sistema genera un borrador de seguimiento. El asesor lo revisa, lo ajusta y lo envía.
6. El cliente agenda la visita. La oportunidad pasa a "cierre programado" en el CRM. El dashboard se actualiza.

**Datos ficticios:** 80 a 120 conversaciones de muestra, 20 clientes con créditos aprobados, inventario simulado de 30 productos.

## 6. Plan de implementación

### 6.1 Etapa 0: validación (semana 1)
- Entrevista con el dueño o gerente comercial usando las preguntas de la sección 3.4.
- Validar o descartar las hipótesis.
- Definir los 3 indicadores de éxito con el cliente.

### 6.2 Etapa 1: MVP y demo (semanas 2 a 3)
- Bandeja con conversaciones simuladas.
- Clasificación con IA y cola priorizada.
- Asistente de FAQs con transferencia a humano.
- Flujo de recuperación de crédito aprobado con aprobación humana.
- Dashboard administrativo con filtro de atención humana (sección 4.7).

### 6.3 Etapa 2: conexión real (mes 2)
- Migración de la app a WhatsApp Cloud API. Pasos: crear cuenta de Meta Business y verificarla; registrar un número dedicado (el número que hoy usan en la app se debe migrar o liberar, y deja de funcionar en la app); configurar el webhook de mensajes; pasar por la revisión de Meta antes de enviar mensajes a clientes.
- Recomendación: mantener la app durante la migración para no cortar la atención.
- CRM con histórico completo de clientes.
- Captura del origen de cada lead desde Meta Ads.
- Plantillas de mensaje aprobadas por Meta para seguimientos fuera de la ventana de 24 horas.

### 6.4 Etapa 3: integración administrativa (mes 3 en adelante)
- Conexión con inventario y facturación.
- Automatización de tareas administrativas (estado de pedidos, conciliación básica).
- Reportes comerciales automáticos.
- Ajuste del modelo de clasificación con datos reales de la empresa.

### 6.5 Acciones inmediatas (primeros 7 días)
1. Hacer la entrevista de validación.
2. Definir el alcance del MVP con el cliente.
3. Crear el generador de conversaciones de prueba (80 a 120 casos).
4. Montar el esqueleto del backend y la base de datos.
5. Definir las 5 categorías de intención y sus reglas.

### 6.6 Datos necesarios
- Histórico de conversaciones (anonimizado).
- Catálogo de productos con precios y disponibilidad.
- Reglas de crédito y estados de aprobación.
- Etapas del embudo comercial actual.
- Lista de asesores y horarios.

### 6.7 Integraciones
| Sistema | Propósito | Etapa |
|---|---|---|
| WhatsApp Cloud API | Recibir y enviar mensajes | 2 |
| Meta Ads | Origen de cada lead | 2 |
| Inventario y facturación | Disponibilidad, precio y estado de pedidos | 3 |
| Entidad de crédito (si aplica) | Estado de aprobación | 2 o 3 (por validar) |

### 6.8 Riesgos y mitigación
| Riesgo | Impacto | Mitigación |
|---|---|---|
| La IA clasifica mal una intención | Respuesta inadecuada | Revisión humana, umbral de confianza, y pasar a humano ante dudas. |
| Pérdida de calidad en la atención | Clientes insatisfechos | Encuesta de satisfacción y control de borradores. |
| Políticas de Meta (ventana de 24 h, plantillas) | Mensajes bloqueados | Usar plantillas aprobadas para seguimientos. |
| Datos personales (Ley 1581 de 2012, Colombia) | Sanciones y pérdida de confianza | Tratamiento con autorización, minimización de datos y acceso restringido. |
| El equipo no adopta la herramienta | Solución sin uso | Capacitación corta y que la herramienta les ahorre tiempo desde el día 1. |
| Costos de API de IA y mensajería | Presupuesto | Usar modelos pequeños para clasificación y medir costo por conversación. |
| Dependencia del sistema de facturación | Retraso en integración | Empezar con exportaciones y luego APIs. |
| Migración de WhatsApp de la app a la API (verificación de Meta y número) | Retraso o pérdida de conversaciones | Empezar el trámite desde la etapa 0. Mantener la app activa hasta completar la migración. |

### 6.9 Medición del impacto
| Indicador | Línea base | Meta (a validar) |
|---|---|---|
| Tiempo de primera respuesta | Por medir | Reducir en 50 % |
| Conversaciones atendidas dentro del tiempo objetivo | Por medir | 90 % |
| Créditos aprobados que terminan en venta | Por medir | Aumentar en 20 % |
| Horas de asesor dedicadas a preguntas repetitivas | Por medir | Reducir en 30 % |
| Satisfacción del cliente (encuesta corta) | Por medir | Mantener o mejorar |

## 7. Preparación para la sustentación

- **Preguntas probables y respuesta corta:**
  - *¿Por qué no un chatbot que venda solo?* Porque la condición es preservar la atención humana, y la aprobación de crédito exige confianza.
  - *¿Qué pasa si la IA se equivoca?* El asesor revisa antes de enviar y hay umbral de confianza.
  - *¿Por qué no usar un CRM existente?* Se puede. El MVP muestra la lógica; en la etapa 2 se evalúa si conviene un CRM comercial (HubSpot, Zoho, Kommo) o desarrollo propio.
  - *¿Cuánto cuesta?* Estimar por conversación: costo de API de mensajería y de IA. Pedirlo como dato pendiente al cliente.
- **Qué mostrar en vivo:** el caso de crédito aprobado de la sección 5. Tenerlo grabado como respaldo por si falla la conexión.
- **Qué declarar como supuesto:** volumen real de ventas, costo de API, tiempo de respuesta actual y el funcionamiento real de la aprobación de crédito.
