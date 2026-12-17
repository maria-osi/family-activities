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
perfil, la edad ni el `chat_id`. Con la pregunta recibe también la lista de
distritos del mapa de zonas, y la IA puede traducir una calle, plaza o monumento
(«Gran Vía») al distrito donde está; el bot solo acepta un distrito que exista
en el mapa.

Si la pregunta nombra un sitio concreto, la IA devuelve también sus coordenadas
aproximadas, y el bot solo acepta las que caen dentro de Madrid. Entonces
muestra las actividades a unos 30 minutos andando (2 km en línea recta, con
los rodeos de la calle), aunque estén en un distrito vecino. Una actividad sin
coordenadas se descarta en esa búsqueda. Con una zona o un sitio en la pregunta
no salen las etiquetas «En tu distrito», «En distritos cercanos» y «En otros
distritos», que comparan el distrito de la actividad con el de la familia; en la
búsqueda por un sitio, el encabezado dice «a unos 30 minutos andando».

Si la pregunta dice la edad («para niños de 10 años», «de diez años»), el
intérprete local la lee, entre 0 y 17, y esa edad sustituye a las franjas del
perfil solo en esa pregunta. Si la pregunta menciona años pero el local no sabe
leerlos, y la familia tiene IA activa, se consulta a la IA; si falla, se conserva
la respuesta local con las franjas del perfil.

Si la agenda dirige una actividad a «Niños» o «Familias» pero no dice la edad, el
bot la muestra al final, bajo «Para familias, edad sin confirmar». Si no dice ni la
edad ni ese público, la descarta cuando la búsqueda pide una edad.

Con una edad escrita en la pregunta solo salen las actividades cuya edad publicada
la incluye. Si no hay ninguna, la primera línea avisa de que no se ha detectado
ninguna para esa edad y propone las de edad sin confirmar.
Si la búsqueda no da ninguna ficha, el mensaje dice la zona y la edad buscadas
de la pregunta.

Una actividad que ya había empezado aparece si se celebra alguno de los días
pedidos, según los días de la semana y las fechas excluidas que publica la agenda.
Sale una sola vez, en el primer día que coincide, detrás de las que empiezan ese día
en la misma zona. Si la agenda no publica los días de la semana, solo cuenta el día
de inicio. Al guardarla en `/agenda` queda con el día mostrado. Estas reglas valen
también para el modo libre y el envío semanal.

### Modo libre

Cuando ni el intérprete local ni la IA sacan una zona o una fecha, y la familia
tiene IA activa, el bot no pide aclaración: la IA lee la pregunta entera y
contesta en texto libre, por ejemplo «algo tranquilo para un día de lluvia».
- El bot busca en la agenda municipal los próximos 14 días, filtra por la edad
  de la pregunta o, si no la dice, por las franjas del perfil, reparte el cupo entre los días y pasa a la IA unas
  40 fichas con un identificador corto. La IA recibe la pregunta y esas fichas
  públicas; no recibe el perfil, la edad guardada ni el `chat_id`.
- La IA solo puede recomendar fichas de esa lista. El bot descarta los
  identificadores que no existan y enseña debajo del texto, como en cualquier
  respuesta, las fichas reales (hasta 5) con su enlace y el botón «Añadir».
- La respuesta lleva el aviso de que la ha generado un modelo de IA.
- Si la agenda no tiene fichas para esos días no se llama a la IA. Si la IA
  falla, el bot responde con la aclaración de siempre.
- Cada pregunta se contesta sola: el bot no guarda las preguntas ni recuerda
  el contexto de la conversación.

Si la configuración está incompleta, la clave no puede descifrarse o el proveedor
rechaza o no puede procesar la petición, se usa el intérprete local y el bot
recomienda revisar `/clave` cuando corresponde. El bot no guarda el texto de las
preguntas. El límite se aplica solo a las preguntas culturales, también cuando
se lanzan desde un ejemplo: cinco preguntas por minuto y chat. La configuración,
el alta, los comandos y la agenda no consumen ese cupo.

## Resumen de consumo de IA

Cada intento de llamada a Groq, OpenAI, Claude o Gemini suma en la base del bot
los totales del día (hora de Madrid), por proveedor y resultado: éxito o el
tipo de fallo (`quota`, `rejected_key`, `http_status`, `timeout`, `network` o
`invalid_shape`). Cada reintento cuenta como una llamada. Las preguntas que
resuelve el intérprete local o que superan los 300 caracteres no llaman al
proveedor y no cuentan.

La persona titular consulta el resumen desde la línea de órdenes, con acceso a
la base; ningún comando de Telegram lo muestra:

```sh
python -m family_activities llm-usage [--days N]
```

`N` va de 1 a 90 y por defecto es 7. Solo hace falta `DATABASE_PATH`. Para cada
día y proveedor, el resumen muestra llamadas, éxitos, fallos por tipo, latencia
media y máxima, tokens de entrada y de salida y coste estimado en dólares, y
señala las llamadas sin recuento de tokens y las de modelos sin precio. Al final
da el total por proveedor del periodo. El coste es una estimación con los
precios de `config/llm_prices.yml` vigentes al registrar cada llamada; no
sustituye a la factura del proveedor.

Sin datos en el periodo, lo dice y sale con 0. Un `--days` fuera de rango o no
numérico, u otro subcomando, sale con 2 y muestra el uso en la salida de error
sin arrancar el bot.

## Comandos

- `/agenda`: muestra las actividades que la familia ha guardado, ordenadas por
  fecha. Cada resultado cultural lleva un número y un botón para añadirlo; la
  agenda permite quitar actividades individuales o vaciarla entera. También se
  puede preguntar «¿qué hay en mi agenda?» o «¿qué tengo en mi plan?».
- `/configuracion`: muestra el distrito, las franjas de edad, el proveedor y el
  estado de la clave. Incluye botones para cambiar distrito o edades y para
  cambiar de proveedor de IA o volver al modo local.
- La información de IA y privacidad está en la descripción del perfil del bot,
  no en un comando. Para ver tus datos usa `/exportar`, que nunca incluye la clave.
- `/perfil`: vuelve a pedir distrito y franja; los valores anteriores quedan
  bloqueados y fuera de uso.
- `/clave`: cambia o elimina el proveedor y la clave. Cancelar conserva la
  configuración activa. Al confirmar el cambio, la clave anterior se destruye;
  solo quedan bloqueados su huella irreversible, el proveedor y la evidencia
  del consentimiento durante tres años.
- `/help` (o `/ayuda`, `/start`): muestra cómo preguntar, las fechas que entiende y ejemplos.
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

El bot guarda en SQLite las actividades que lee de cada agenda y las renueva en
cada lectura correcta. Si una agenda falla, usa lo guardado de su última lectura
correcta e incluye el aviso de fuente caída. Si no tiene nada guardado, el
resumen usa las demás agendas con el mismo aviso. Si fallan todas y ninguna
tiene nada guardado, responde con el mensaje de servicio degradado. Cada
actividad guardada se retira pasados 7 días desde su fecha final o, si no la
tiene, desde la de inicio.

Las fichas conservan fecha y enlace verificable, y el historial evita repetir
las ya enviadas a la misma familia.
