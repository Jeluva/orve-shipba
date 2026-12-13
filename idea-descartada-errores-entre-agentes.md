---
type: proyecto
summary: "ShipBA 13/12/2026 con Y Separator: ideas que charlamos, la elegida (rastrear errores entre agentes), reparto en tres partes y cómo detectar errores."
section: "ShipBA 2026"
tags: [hackathon, agentes, multi-agente, observabilidad]
date: 2026-12-13
updated: 2026-12-13
source: "Orve del 2026-12-13 de 10:57 a 11:34 ([[2026-12-13 Pendant iPhone]]) y sesión de Claude del mismo día"
---
# ShipBA 2026: teléfono descompuesto entre agentes

Brief para el equipo Y Separator. Entrega: **hoy 13/12 hasta las 17:30**.

## La idea en una línea

Cada dato que produce una cadena de agentes recuerda de dónde salió. Cuando el resultado final está mal, el
sistema detecta el error, vuelve para atrás hasta el paso que lo metió y re-ejecuta solo desde ahí.

Ejemplo que usamos: el agente del dashboard dice 300 ventas y eran 200. ¿Se equivocó el dashboard o el agente de
ventas que le pasó el dato? Hoy eso se busca a mano leyendo conversaciones.

## Por qué vale la pena

- Las herramientas de hoy (LangSmith, Langfuse, AgentOps, el visor de Vercel) muestran **qué pasó**, conversación
  por conversación. No te dicen **dónde se rompió**. Con 100 agentes leer chats es la peor forma de mirar.
- En código casi no se ve el problema porque el error se verifica solo (compila o no, pasan los tests o no) y el
  agente se corrige en la misma sesión. Aparece cuando la salida es un **dato** que nadie verifica al toque: un
  número de ventas, un resumen, una decisión.
- Casos reales de Jero: en Orve la cadena es audio, Whisper, resumen, vault y respuesta. Hoy Whisper escribió
  "Cloud" por Claude y "Lank Smith, Lackfuse, Asian Dogs" por LangSmith, Langfuse y AgentOps. Si después Orve
  contesta mal, no sabés qué paso falló. En la rutina de inversiones un error en `niveles.py` terminó en las
  alertas y se encontró a mano (commit del 11/12).
- Mirada de sistemas operativos (lo que se charló a las 11:16): muchos de estos problemas ya están resueltos
  para lo determinista.

| Problema de agentes | Lo que ya resolvió el SO |
|---|---|
| ¿De dónde vino el error? | Stack trace, `strace`, procedencia |
| Volver a correr desde el paso roto | Checkpoint y restore, `fork()` |
| Ver 1000 agentes sin leer chats | `ps` y `top`: por estado y tarea |
| "No puedo hacer esto" | Interrupción: un solo manejador para todas las sesiones |
| Contexto que se compacta y pierde datos clave | Paginación: qué queda en RAM y qué va a disco |

## Reparto (11:33)

| Parte | Qué resuelve | Quién |
|---|---|---|
| Detectar el error | Saber que una salida está mal y cuál | Jero |
| Volver para atrás | Encontrar el primer paso donde el dato ya llegaba mal y re-ejecutar desde ahí | a confirmar |
| Guardar (memoria) | Registro de lo que hace cada agente, consultable sin cargarlo al contexto | a confirmar |

### Contrato entre las tres partes (definirlo primero, juntos)

No guardar la conversación entera. Un registro por paso, en JSONL o SQLite:

```json
{"id": "ventas-2", "padre": "pedido-1", "agente": "ventas", "entrada": "...", "salida": {"ventas": 300}, "hora": "2026-12-13T12:10:00"}
```

Lo que devuelve el detector:

```json
{"paso_id": "dashboard-3", "afirmacion": "hubo 300 ventas", "veredicto": "falso",
 "evidencia": "SELECT count(*) = 200", "metodo": "fuente", "confianza": 0.98}
```

Con `padre` el que vuelve para atrás recorre el árbol; con `paso_id` sabe desde dónde arrancar.

## Detectar el error (parte de Jero)

Tres capas, de la más barata y confiable a la más cara. Para la demo alcanzan las dos primeras.

1. **Chequeos deterministas, sin LLM.** Forma (la salida respeta el esquema), invariantes (ventas ≥ 0, suma por
   región = total, fechas en rango) y volver a la fuente (re-ejecutar la consulta y comparar). Es lo que no
   alucina. Idea de CRITIC (Gou et al., 2023): verificar con herramientas.
2. **Verificador de otra familia de modelo.** Si el trabajo lo hace Claude, verifica GPT o Gemini, o al revés:
   un modelo tiende a aprobar lo suyo ("LLM Evaluators Recognize and Favor Their Own Generations", Panickssery et
   al., 2024). Partir la salida en afirmaciones atómicas y verificar cada una contra la evidencia, con cita
   obligatoria (estilo FActScore, Min et al., 2023).
3. **Desacuerdo, solo en pasos de riesgo.** Correr el mismo paso 3 veces o con 3 modelos; si no coinciden, hay
   error probable (SelfCheckGPT, Manakul et al., 2023). Es el "consejo de LLMs" pero sin correr 5 agentes en
   cada tarea.

Truco: chequeos baratos (capa 1) en **cada salto** y el verificador LLM (capa 2) solo al final. Si se verifica en
cada paso, encontrar al culpable sale casi gratis.

Falta: una key de otro proveedor para el verificador (OpenRouter sigue sin configurar).

## Demo

1. Cadena de 3 o 4 agentes: ventas, finanzas, dashboard.
2. Se siembra un error en el agente de ventas.
3. El detector marca que el número final está mal, con evidencia.
4. Se vuelve para atrás: "vino de ventas, paso 2", y se re-ejecuta solo desde ahí.
5. Vista tipo `top` de los agentes, no un chat.

Variante con datos reales: la transcripción de Orve de esta misma charla. Se le pregunta "¿qué herramientas de
observabilidad nombramos?", contesta mal por el error de Whisper y el sistema muestra el camino del error.

Fuera del MVP, van en el pitch como "lo que sigue": multi-computadora, mil agentes, gestión de memoria y contexto.

## Para leer (10 minutos)

- "Which Agent Causes Task Failures and When?" (Zhang et al., 2025, benchmark Who&When): atribución de fallas en
  sistemas multi-agente. Es justo la parte de volver para atrás.
- "Why Do Multi-Agent LLM Systems Fail?" (Cemri et al., 2025, taxonomía MAST): lista de qué errores detectar.

## Las otras ideas que se charlaron

- **Proxy a un modelo abliterado** (10:58 y 11:14): usar la suscripción de Claude y, cuando el modelo se niega
  (aceptar términos, crear una cuenta, el login de Instagram de las 11:22), pasarle la acción a un modelo sin
  censura y después devolverle el control. Quedó de lado. Vendido así suena a jailbreak (se dijo a las 11:17),
  la suscripción en un producto para terceros choca con los términos de Anthropic, y los abliterados son peores
  como agentes. Si vuelve, como **autorización**: el agente junta lo que necesita del usuario y se lo pide de una
  sola vez en el celular (un toque para el captcha o el 2FA) en vez de interrumpir tres veces. Para detectar el
  "no puedo" no hace falta un modelo vigilando: los hooks de Claude Code (`Stop`, `PostToolUse`) corren solos.
- **Observabilidad de un swarm** (11:06): ver mil agentes agrupados por tarea y estado en vez de por conversación.
  Entra en la demo como la vista tipo `top`.
- **Coordinación y terminación** (11:05 y 11:09): repartir tareas entre muchos agentes, agentes que terminan
  contra agentes que esperan para siempre.
- **Multi-computadora** (11:10 y 11:25): usar todas tus computadoras y celulares como una sola, la idea que
  escucharon de Juan. Ya hay productos de cluster y VPN; queda para después.
- **Congelar y clonar un agente** (11:05): guardar el estado a mitad de la inferencia para no recalcular.
- **Orve** (10:57): copiar la UX de Dubb, sobre todo la pestaña de tareas y la llamada, que "es adictiva".

## Pendientes y objeciones de la tarde

- (Orve 2026-12-13 11:40) Objeción: por qué el primer agente no verifica solo su dato antes de pasarlo. A confirmar cómo se contesta; la capa 1 de chequeos en cada salto va en esa dirección.
- (Orve 2026-12-13 11:41) Quedaron en pasarle el brief a Claude para que construya algo y revisarlo a las 17:00.
- (Orve 2026-12-13 11:52) Feedback de un Claude (a confirmar): en una hackatón el jurado tiene que entender el dolor en 10 segundos; que dos del equipo no puedan visualizar la idea es señal de simplificar el pitch.

## Devoluciones de otros equipos (Orve 2026-12-13 11:59 a 12:58)

- (Orve 2026-12-13 12:09) Ejemplo para la demo: el agente de ventas devuelve "300" en letras en vez de número; el flujo anda y falla recién al guardar en la base. Ningún eval intermedio lo cubre.
- (Orve 2026-12-13 12:15) Ejemplo de la pared: el primer agente dice "2" sin aclarar metros o pies y se ve al comprar el material. Sirve para explicar el problema en 10 segundos.
- (Orve 2026-12-13 12:27) Preguntas de otros equipos: cómo guardar la memoria sin que sea enorme y cómo identificar agentes que ya murieron al evaluar. Respuesta dada: registro distribuido y por conversaciones; encaja con el registro por paso del contrato.
- (Orve 2026-12-13 12:42) Objeción: con un agente y 5 subagentes es fácil ver quién erró; el valor aparece en árboles profundos. A confirmar si la demo muestra al menos 3 niveles.
- (Orve 2026-12-13 12:55) Demo del MVP de Jero: una tasa dólar a euro (0.92) errónea pasa entre agentes y se detecta en la evaluación final. Pregunta de otro: por qué la evaluación no recalcula con el valor esperado; respuesta: el error se detecta lejos de donde nació.
- (Orve 2026-12-13 12:38) Idea de privacidad de otro (modelo local con lo privado, la nube solo ve datos anónimos): ya se había hablado y no convenció; fuera del MVP.

## Feedback de mentores y dudas (Orve 2026-12-13 12:58 a 13:56)

- (Orve 2026-12-13 13:02) Ejemplo de error que se arrastra: un id anonimizado ("Tomás 123") se vuelve "Tomás" en un paso y se pierde el dato original. Sirve para la demo.
- (Orve 2026-12-13 13:13) Marco para el pitch: 2026 fue una persona manejando muchos agentes; 2027 será una organización de agentes que se delegan trabajo, y ahí hace falta rastrear el error hacia atrás.
- (Orve 2026-12-13 13:17) Mentor: guardar y analizar traces es caro (mejorar el prompt, armar un benchmark, volver a correr) y puede ser plata tirada; sugiere un marketplace de agentes ya testeados. Riesgos: infraestructura de traces de todos los agentes, retención de datos y compliance.
- (Orve 2026-12-13 13:20) Mentor con caso real de seguridad (agentes validadores y un challenger, falsos positivos): para corregir hay que ir al tracing, cambiar el prompt de un agente varios pasos atrás y correr un benchmark; ese loop es caro en plata, tiempo y esfuerzo. Confirma que el problema existe en producción.
- (Orve 2026-12-13 13:22) Consejo: explicar el problema con "5 porqués" (es caro, difícil, requiere benchmarks, casos de uso variables, se rompe).
- (Orve 2026-12-13 13:26) Mentor: si el equipo no logra ver el problema no podrá proyectarlo ni entregarlo a tiempo; que lo entiendan, lo dibujen o lo cambien. Confía en su criterio pero es una apuesta.
- (Orve 2026-12-13 13:29) Tarea antes de las 14:00: cada uno escribe un problema y una solución propios (a confirmar si de ahí cambia la idea).
- (Orve 2026-12-13 13:30) Idea alternativa de Jero: control de su vida digital por un agente, con seguridad; hook que pase a otro modelo cuando el principal se niega (ver proxy y autorización más arriba).
- (Orve 2026-12-13 13:32) Herramienta recomendada: "Foreman" (a confirmar el nombre), orquestador open source donde los secretos pasan por un proxy y no por el modelo; relevante para la idea de autorización.
- (Orve 2026-12-13 13:38) Duda del equipo: la idea de errores quizá no gane; se habló de presentar el proxy de autorización como plataforma de automatizaciones sin intervenir. Sin decisión (a confirmar).
