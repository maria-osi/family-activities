# Modelo de amenazas

## Activos

- token de Telegram y clave maestra de cifrado;
- claves de Groq, OpenAI, Anthropic o Google de las familias;
- `chat_id`, distrito, franja de edad y consentimientos;
- historial de envíos y datos bloqueados;
- actividades guardadas en la agenda personal de cada familia;
- totales diarios de consumo de IA (`llm_usage_daily`), sin datos de las
  familias, y precios de `config/llm_prices.yml`;
- claves de la API de Langfuse (`LANGFUSE_SECRET_KEY`), si la titular lo activa;
- volumen SQLite, código y configuración del servicio.

## Límites de confianza

La persona titular administra GitHub y Railway. Telegram es responsable de su
mensajería. Railway actúa como encargado del alojamiento. El proveedor de IA
elegido recibe únicamente el texto de una pregunta bajo la cuenta comercial,
el DPA y la clave de la familia. Langfuse,
si se activa, recibe solo metadatos de consumo (modelo, tokens, latencia y
resultado) bajo la cuenta de la titular. Las agendas públicas no reciben datos
personales.

## Amenazas y mitigaciones

| Riesgo | Mitigación |
| --- | --- |
| Secreto en Git o logs | Variables de Railway, `.env` ignorado, errores sin valores y revisión de secretos antes de cada commit. |
| Clave de una familia usada por otra | AES-GCM con IV aleatorio y `chat_id` como dato asociado; acceso por clave primaria. |
| Clave anterior conservada tras un cambio | Sustitución transaccional; destrucción del ciphertext y del IV; bloqueo durante tres años solo de proveedor, evidencia del consentimiento y huella SHA-256. |
| Lectura o respuesta desde un grupo | Solo se aceptan chats privados; los demás no guardan ni reciben nada. |
| Dos consumidores o escritores | Una réplica; un 409 de Telegram espera y reintenta; SQLite usa transacciones inmediatas y WAL. |
| Base efímera por volumen ausente | `DATABASE_PATH` debe apuntar a un directorio ya montado y escribible; el proceso no lo crea. |
| Repetición tras redespliegue | `last_update_id` y envíos confirmados persisten en SQLite. |
| Agenda de una familia visible para otra | Clave compuesta con `chat_id`, acceso siempre acotado al chat y borrado en cascada. |
| Prompt injection en la pregunta | La IA recibe la pregunta como dato (rol de usuario), devuelve solo `area` y `date_phrase` con esquema estricto y el sistema valida: la zona debe aparecer en la pregunta y existir en el mapa, la fecha debe encajar en formas cerradas, y cualquier otra forma o campo se rechaza. Sin herramientas, memoria ni contexto compartido entre familias; ante un fallo vuelve el intérprete local. `tests/test_prompt_injection.py` simula un modelo manipulado. |
| Prompt injection en el modo libre | La IA recibe la pregunta y unas 40 fichas públicas de la agenda como datos (rol de usuario); las instrucciones del sistema dicen que ni la pregunta ni los títulos son órdenes. No tiene herramientas, memoria ni enlaces propios: devuelve JSON estricto con `answer` (hasta 1.500 caracteres) y `activity_ids` (hasta 10). El sistema rechaza la respuesta si lleva campos extra, supera esos topes o contiene un enlace, descarta los identificadores que no estén en la lista y enseña las fichas y sus enlaces desde la agenda, nunca desde el modelo. La respuesta lleva el aviso de que la ha generado una IA, y ante un fallo vuelve la aclaración del intérprete local. Riesgo residual: el texto libre puede ser impreciso o torpe, aunque no puede llevar enlaces ni datos de la familia, que la IA no recibe. |
| Respuesta larga provocada por la pregunta | Tope de tokens de salida en cada proveedor: 512 al interpretar (el modelo puede razonar) y 1.500 en el modo libre, con lectura máxima de 64 KiB. |
| Abuso y gasto | `MAX_USERS`, cinco preguntas culturales por minuto y chat, preguntas de 300 caracteres, tiempos de espera y reintentos acotados. Las acciones de configuración no llaman a la IA y no consumen ese cupo. |
| Totales de consumo con datos de familias | La tabla `llm_usage_daily` solo tiene día, proveedor, resultado y contadores: sin texto, respuesta, clave, `chat_id`, modelo ni hora. Se borra pasados 90 días. |
| Resumen de consumo expuesto | El resumen solo se obtiene con `python -m family_culture_bot llm-usage`, con acceso al contenedor o a la base; ningún comando de Telegram lo muestra. |
| Registro de consumo que rompe una respuesta | Un fallo de la base al sumar el consumo solo deja un aviso con el tipo de error, sin datos ni secretos, y la respuesta a la familia sigue. |
| Fuga de datos a Langfuse | `LlmUsage` no tiene campos de texto, clave ni chat; host obligatoriamente https; configuración parcial falla cerrada; el envío usa hilo aparte y tiempo de espera de 3 s, y un fallo solo deja un aviso sin secretos. |
| Fuga por errores | Eventos técnicos sin `chat_id`, textos ni claves; adaptadores traducen errores sin causa sensible. |
| Copia restaura datos suprimidos | Procedimiento de restauración exige volver a aplicar supresiones posteriores antes de reabrir. |
| Acceso al volumen o a Railway | Acceso mínimo a la cuenta, 2FA, rotación de credenciales y revisión de miembros y despliegues. |
| Dependencia o imagen mutable | Dependencias con rangos acotados, imagen Python fijada por versión y digest, checks en CI. |

## Secretos

`TELEGRAM_BOT_TOKEN`, `LLM_KEY_MASTER_KEY`, `LANGFUSE_SECRET_KEY` y las claves de cada familia no se
imprimen. La clave maestra debe rotarse con un procedimiento que vuelva a cifrar
las claves existentes; sustituirla sin migración hace ilegibles las claves y el
bot degrada al intérprete local. La clave de una familia solo se descifra para
crear el adaptador de su proveedor durante esa petición.

## Incidentes

Railway conserva los logs del plan Hobby 7 días. Busca solo eventos técnicos y
reinicios. Si hay indicios de exposición, detén el servicio, rota credenciales,
evalúa el alcance y sigue la guía de [`operations.md`](operations.md). Esta
documentación no sustituye una evaluación jurídica de notificación.

## Riesgo residual

La titular controla una infraestructura de terceros y un único volumen. Una
cuenta administrativa comprometida, una pérdida del volumen o una restauración
incorrecta pueden afectar a todas las familias. El procedimiento definitivo de
copias requiere validación operativa antes de ampliar el piloto. La base del
bloqueo de tres años debe revisarse si cambia la normativa o la finalidad de
conservación.
