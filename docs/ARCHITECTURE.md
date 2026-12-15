# Arquitectura de Family Culture Bot

## Propósito

El sistema es un único proceso Python desplegado en Railway. Dos hilos comparten
adaptadores transaccionales: uno recibe Telegram por long polling y otro ejecuta
el envío semanal. SQLite vive en un volumen persistente y una sola réplica evita
dos escritores y dos consumidores del mismo token.

Docker es el entorno de ejecución de producción: fija Python y empaqueta el
servicio que Railway ejecuta. El desarrollo y las comprobaciones locales siguen
ejecutándose en el entorno virtual del host.

## Capas

| Capa | Responsabilidad |
| --- | --- |
| `domain/` | Cuentas, franjas de edad, límite de familias, retención, fechas y reglas puras. |
| `application/` | Casos de uso de alta, consentimientos, clave, privacidad, preguntas, envío y purga; define puertos. |
| `infrastructure/` | SQLite y migraciones, AES-GCM, adaptadores de Groq, OpenAI, Claude y Gemini, totales diarios de consumo de IA en SQLite y registro opcional en Langfuse, Telegram saliente, YAML y fuentes culturales. |
| `presentation/` | Long polling, validación de chats privados, comandos, botones y planificador. |
| `__main__.py` | Lee configuración, construye adaptadores y conecta los casos de uso. |

Las dependencias apuntan hacia dominio y aplicación. `lint-imports` comprueba
las fronteras y los módulos hermanos sin ciclos.

## Flujo de datos

Telegram entrega solo `message` y `callback_query`. Presentación extrae un
`chat_id` privado, aplicación ejecuta el paso correspondiente y los adaptadores
persisten en una transacción `BEGIN IMMEDIATE`. El último `update_id` avanza
después de cada actualización para no repetirla tras reinicios.

La clave del proveedor elegido se cifra con AES-GCM de 256 bits. Cada cifrado usa un IV
aleatorio y el `chat_id` como dato asociado. Solo se descifra durante la llamada
de interpretación y nunca cruza a otro chat.

La aplicación pide a `ProviderQueryInterpreterFactory` un intérprete con el
proveedor y la clave de esa familia. La fábrica devuelve el intérprete local si
no hay configuración completa o despacha a uno de los cuatro adaptadores HTTPS.
Todos devuelven los mismos campos normalizados de zona y fecha; el dominio los
valida antes de buscar actividades.

## Registro de consumo de IA

`application/` define el puerto `LlmUsageRecorder` y el dato `LlmUsage`: proveedor,
modelo, tokens, latencia y resultado, sin texto ni identificadores. Los cuatro
adaptadores de proveedor miden cada llamada con `LlmUsageReporter` y la entregan
al puerto. `LlmUsageRecorderGroup`, también en `application/`, implementa el
puerto entregando cada uso a varios registros en orden. `__main__.py` le pasa
siempre `SqliteLlmUsageLog` (`infrastructure/sqlite/`), que suma los totales
diarios en `llm_usage_daily`, y además `LangfuseUsageRecorder`
(`infrastructure/langfuse/`) solo si están las tres variables `LANGFUSE_*`. El
subcomando `llm-usage` lee esos totales con el caso de uso
`find_llm_usage_summary` y los muestra desde `presentation/cli/`. El dominio no
conoce el puerto; solo aporta el cálculo del coste estimado y el plazo de
conservación. Cambiar de servicio exige solo otro adaptador del puerto. Un fallo
de un registro nunca afecta a la respuesta a la familia.

## Persistencia

La migración `001_initial_schema.sql` crea:

- `families`: estado, perfil, clave cifrada, consentimientos y límite de tasa;
- `bot_state`: último `update_id`;
- `weekly_deliveries` y `delivered_activities`: historial por familia;
- `planned_activities`: agenda personal persistente por familia;
- `blocked_family_data`: datos apartados por supresión o rectificación.

La migración `002_add_llm_provider.sql` añade el proveedor activo, la selección
pendiente y el consentimiento asociado. Las cuentas con una clave o un
consentimiento anterior se migran a Groq sin volver a cifrar su secreto.

SQLite usa WAL, claves foráneas, `secure_delete`, timeout de bloqueo y una
conexión por transacción. Las migraciones se aplican al arrancar. Si el directorio
de la base no existe o no es escribible, el proceso falla cerrado.

## Servicios externos

- Telegram: entrada y salida de mensajes.
- Railway: cómputo, volumen y logs técnicos.
- Groq, OpenAI, Anthropic o Google: solo el texto de una pregunta, cuando la
  familia elige ese proveedor, acepta su aviso y aporta su clave.
- Langfuse (opcional): metadatos de consumo de IA, sin datos de las familias.
- Fuentes culturales: agendas públicas; no reciben datos de las familias.

No hay servidor HTTP, webhook, cron externo ni base gestionada separada.

## Decisiones

- Una réplica por la exclusividad de long polling y SQLite.
- Un bot compartido con aislamiento lógico por `chat_id`.
- Perfil en SQLite en lugar de YAML privado.
- Planificador interno con `Europe/Madrid`.
- Datos bloqueados nunca se leen por los casos de uso y se destruyen al vencer
  el plazo configurado en dominio.
