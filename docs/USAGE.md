# Uso y comportamiento

## Alta

El bot atiende únicamente chats privados. El primer mensaje inicia el alta si
no se alcanzó `MAX_USERS`:

1. muestra la información básica de privacidad y pide una aceptación expresa;
2. ofrece los distritos configurados como botones;
3. pide una edad o rango, con varias franjas separadas por comas;
4. muestra directamente los botones OpenAI, Gemini, Claude, Groq y Omitir;
5. para un proveedor, muestra un aviso breve y pide un consentimiento separado
   mediante el botón para añadir su token;
6. cifra la clave que envíe la persona, o permite omitirla y usar solo el modo local;
7. muestra un único resumen final con zona, edad, proveedor o modo local y estado
   de la clave, sin revelar su valor, junto con la frecuencia semanal y ejemplos
   breves de preguntas.

El mensaje con la clave se borra después de cifrarla. Si Telegram no puede
borrarlo, el bot pide que se elimine manualmente. Un chat rechazado por el tope
recibe un aviso y no deja datos.

## Preguntas

Una familia activa puede escribir preguntas de hasta 300 caracteres o pulsar
los ejemplos de ayuda. El intérprete local resuelve zona y fecha. Solo cuando
necesita ayuda y la familia tiene proveedor, clave y consentimiento coherentes,
el adaptador elegido recibe el texto de la pregunta con esa clave; no recibe el
perfil, la edad ni el `chat_id`.

Si la configuración está incompleta, la clave no puede descifrarse o el proveedor
rechaza o no puede procesar la petición, se usa el intérprete local y el bot
recomienda revisar `/clave` cuando corresponde. El bot no guarda el texto de las
preguntas. El límite se aplica solo a las preguntas culturales, también cuando
se lanzan desde un ejemplo: cinco preguntas por minuto y chat. La configuración,
el alta, los comandos y la agenda no consumen ese cupo.

## Comandos

- `/agenda`: muestra las actividades que la familia ha guardado, ordenadas por
  fecha. Cada resultado cultural lleva un número y un botón para añadirlo; la
  agenda permite quitar actividades individuales o vaciarla entera. También se
  puede preguntar «¿qué hay en mi agenda?» o «¿qué tengo en mi plan?».
- `/configuracion`: muestra el distrito, las franjas de edad, el proveedor y el
  estado de la clave. Incluye botones para cambiar distrito o edades y para
  cambiar de proveedor de IA o volver al modo local.
- `/privacidad`: texto completo, perfil, estado, fechas y versiones de
  consentimiento, proveedor, presencia de clave y número de viernes registrados.
  Nunca muestra la clave.
- `/perfil`: vuelve a pedir distrito y franja; los valores anteriores quedan
  bloqueados y fuera de uso.
- `/clave`: cambia o elimina el proveedor y la clave. Cancelar conserva la
  configuración activa. Al confirmar el cambio, la clave anterior se destruye;
  solo quedan bloqueados su huella irreversible, el proveedor y la evidencia
  del consentimiento durante tres años.
- `/exportar`: envía en JSON los datos del chat, sin la clave cifrada.
- `/limitar`: excluye el chat del envío semanal y de la IA, conservando los datos; `/reanudar` lo levanta.
- `/borrar`: retira consentimientos, bloquea perfil, clave y envíos, elimina la
  cuenta activa y recomienda revocar la clave en el proveedor elegido.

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
