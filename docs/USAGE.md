# Uso y comportamiento

## Alta

El bot atiende únicamente chats privados. El primer mensaje inicia el alta si
no se alcanzó `MAX_USERS`:

1. muestra la información básica de privacidad y pide una aceptación expresa;
2. ofrece los distritos configurados como botones;
3. pide una edad o rango, con varias franjas separadas por comas;
4. explica el uso opcional de Groq y pide un consentimiento separado;
5. guarda la clave que envíe la persona, o permite omitirla.

El mensaje con la clave se borra después de cifrarla. Si Telegram no puede
borrarlo, el bot pide que se elimine manualmente. Un chat rechazado por el tope
recibe un aviso y no deja datos.

## Preguntas

Una familia activa puede escribir preguntas de hasta 300 caracteres o pulsar
los ejemplos de ayuda. El intérprete local resuelve zona y fecha. Solo cuando
necesita ayuda y la familia tiene clave y consentimiento, Groq recibe el texto
de la pregunta con esa clave; no recibe el perfil, la edad ni el `chat_id`.

Si falta la clave, Groq la rechaza o no puede descifrarse, se usa el intérprete
local. El bot no guarda el texto de las preguntas. El límite es común para
mensajes y botones: cinco acciones por minuto y chat; avisa una vez y descarta
el exceso.

## Comandos

- `/privacidad`: texto completo, perfil, estado, fechas y versiones de
  consentimiento, presencia de clave y número de viernes registrados. Nunca
  muestra la clave.
- `/perfil`: vuelve a pedir distrito y franja; los valores anteriores quedan
  bloqueados y fuera de uso.
- `/clave`: cambia o elimina la clave. La anterior y su consentimiento quedan
  bloqueados.
- `/borrar`: retira consentimientos, bloquea perfil, clave y envíos, elimina la
  cuenta activa y recomienda revocar la clave en Groq.

Durante un alta incompleta, cualquier otra entrada repite el paso pendiente.

## Envío semanal

El planificador interno usa `Europe/Madrid`. Desde `WEEKLY_SEND_TIME` de cada
viernes, envía a cada familia activa que aún no tenga un envío confirmado para
ese viernes. Lee las fuentes una sola vez por ejecución y compone el resumen con
el perfil y el historial de cada familia.

Los fallos permanentes de entrega afectan solo a esa familia. Los transitorios
se reintentan cada 30 minutos hasta acabar el viernes. Antes de enviar se purgan
los envíos, altas incompletas y datos bloqueados que superaron su plazo.

## Long polling y reinicios

Telegram se consulta con long polling para `message` y `callback_query`. El
último `update_id` procesado se guarda en SQLite; también avanza tras un fallo de
una actualización para que la cola no quede bloqueada. Un `409` durante el
solapamiento de un redespliegue espera y reintenta. Los grupos, supergrupos y
canales se ignoran sin guardar datos ni responder.

## Fallos de las agendas

Si falla una fuente, el resumen usa las demás e incluye un aviso. Si fallan
todas, responde con el mensaje de servicio degradado. Las fichas conservan fecha
y enlace verificable, y el historial evita repetir las ya enviadas a la misma
familia.
