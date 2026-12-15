# Evaluación de impacto en la protección de datos (DPIA)

Estado: pendiente de validación por la persona responsable y, donde se indica,
por asesoría jurídica. Revisión técnica: 14 de diciembre de 2026.

## Datos del proyecto

- **Responsable:** la persona titular del bot.
- **Interesados:** personas adultas usuarias y menores a su cargo, incluidos
  menores de 14 años.
- **Escala:** piloto de hasta cuatro familias, configurable con `MAX_USERS`.
- **Categorías especiales:** no se solicitan ni se prevén.
- **Encargado de alojamiento:** Railway Corporation.

## Tratamiento

| Dato | Finalidad | Conservación |
| --- | --- | --- |
| `chat_id` | Entregar respuestas y resúmenes; separar familias | Hasta `/borrar` |
| Distrito y franja de edad | Filtrar y ordenar actividades | Hasta `/perfil` o `/borrar` |
| Proveedor y clave cifrada | Interpretar preguntas con la cuenta de Groq, OpenAI, Anthropic o Google de la familia | Hasta `/clave` o `/borrar`; el secreto sustituido se destruye |
| Estado y fecha de alta | Completar el alta y aplicar el tope | Hasta `/borrar`; 7 días si queda incompleta |
| Consentimientos, versión y fecha | Demostrar cada consentimiento | Hasta `/borrar`, después bloqueado |
| Viernes y huellas enviadas | Evitar duplicados | 56 días |
| Actividades guardadas | Recordar la agenda personal de cada familia | Hasta quitarlas, vaciar la agenda o `/borrar` |
| Metadatos de consumo de IA (solo si la titular activa Langfuse) | Medir tokens, latencia y coste por modelo | Según la retención del proyecto de Langfuse; sin `chat_id` ni texto, no se vinculan a una familia |
| Datos bloqueados | Atender responsabilidades legales sin uso ordinario | 3 años; al sustituir una clave solo quedan proveedor, evidencia del consentimiento y huella irreversible |

No se guardan nombres, apellidos, fechas de nacimiento ni texto de preguntas.
Langfuse recibe solo proveedor, modelo, número de tokens, latencia y resultado
de cada llamada; nunca el texto de la pregunta, la respuesta, la clave ni el
`chat_id`.

## Base y consentimiento

La base declarada es el consentimiento de la persona adulta para el perfil y la
franja de edad del menor a su cargo. El envío del texto de una pregunta al
proveedor elegido tiene un consentimiento separado y exige una cuenta comercial
con DPA vigente y un mecanismo de transferencia aplicable. Ambos requieren una
acción afirmativa y se guardan con versión y fecha; el segundo también registra
el proveedor. `/borrar` retira ambos; `/clave` permite retirar o sustituir el de
IA sin impedir el uso local.

La comprobación razonable de que quien acepta tiene la patria potestad o tutela
se limita a su declaración en el texto del alta. La suficiencia de esta medida
para menores de 14 años queda pendiente de validación jurídica (DP-04; RGPD 8,
LOPDGDD 7).

## Destinatarios

- **Railway:** encargado del alojamiento, volumen y logs técnicos. Recibe los
  datos que el proceso guarda o usa en su infraestructura.
- **Telegram:** responsable independiente de la mensajería; entrega mensajes y
  recibe respuestas.
- **Groq, OpenAI, Anthropic o Google:** el proveedor que elija la familia actúa
  bajo su cuenta comercial, DPA y clave; recibe solo el texto de una pregunta
  ambigua. El bot no admite una clave si la persona no confirma esas condiciones.
- **Langfuse:** servicio opcional de la titular para medir el consumo de IA.
  Recibe únicamente metadatos técnicos sin identificadores de familia. Se
  activa con `LANGFUSE_*` y, sin esas variables, no se envía nada.
- **Fuentes culturales:** no reciben datos personales.

## Railway, proveedores de IA y transferencias internacionales

Comprobación de fuentes oficiales realizada el 14 de diciembre de 2026:

1. [Railway Corporation figura activa en el EU-U.S. Data Privacy Framework](https://www.dataprivacyframework.gov/participant/2913)
   para datos no laborales, con próxima recertificación indicada para el 17 de
   agosto de 2027.
2. El [DPA de Railway](https://railway.com/legal/dpa) identifica al cliente como
   responsable y a Railway como encargado, documenta finalidad, naturaleza,
   duración, categorías de datos e interesados, instrucciones, confidencialidad,
   seguridad, asistencia en derechos y brechas, auditoría y devolución o
   destrucción.
3. El DPA incorpora las cláusulas contractuales tipo, módulo responsable a
   encargado, como alternativa cuando no sea aplicable el DPF, y declara que el
   procesamiento principal puede ocurrir en Estados Unidos aunque el volumen se
   ubique en Europa.
4. El DPA autoriza subencargados, publica la lista vigente en el Trust Center,
   prevé aviso previo y objeción, exige obligaciones equivalentes y mantiene la
   responsabilidad de Railway.

La revisión documental encuentra correspondencia material con los apartados
a)-h) del RGPD 28.3, pero no certifica suficiencia jurídica ni que la cuenta de
la titular haya formalizado correctamente el DPA. Antes de ampliar el piloto,
la titular debe conservar evidencia de aceptación, revisar la lista de
subencargados y confirmar la base aplicable a cada transferencia.

Cada familia que activa IA debe tener una cuenta comercial con un DPA vigente
del proveedor elegido. Antes de registrar el consentimiento, el bot exige que la
persona confirme también un mecanismo válido para la transferencia internacional
de su contrato. Esta declaración no sustituye la comprobación contractual: la
responsable debe revisar periódicamente DPA, subencargados y mecanismo aplicable
de Groq, OpenAI, Anthropic y Google mientras esos proveedores estén habilitados.

## Langfuse (opcional)

Langfuse solo se activa si la titular define las tres variables `LANGFUSE_*`.
Sin ellas no sale ningún dato y esta sección no aplica.

- **Datos y minimización (RGPD 5.1.c y 25):** el puerto `LlmUsageRecorder` solo
  admite proveedor, modelo, tokens, latencia y resultado, más la marca de tiempo
  del evento. No incluye `chat_id`, texto, respuesta ni clave, así que Langfuse no
  puede vincular una llamada a una familia. Se tratan con cautela como posibles
  datos personales, porque la titular conoce el momento en que cada familia
  pregunta. Si no son vinculables, el RGPD 11 libera de atender derechos sobre
  ellos; si lo fueran, se atienden por el contacto de `CONTROLLER_CONTACT`.
- **Base (RGPD 6.1.f):** interés legítimo de la titular en controlar el gasto y
  la fiabilidad de los modelos. La ponderación es favorable por la ausencia de
  identificadores, la ausencia de contenido y la expectativa razonable de
  medición técnica. No sustituye al consentimiento de la familia para enviar su
  pregunta al proveedor de IA, que no cambia.
- **Encargado (RGPD 28):** [Langfuse GmbH](https://langfuse.com/security/dpa)
  ofrece un DPA que cubre todos los planes de Langfuse Cloud, incluido Hobby;
  la revisión indicada en su web es del 17 de octubre de 2025 (consulta del 15 de
  diciembre de 2026). La titular debe formalizarlo y guardar la evidencia.
- **Transferencias (RGPD 44 a 49):** la [región UE](https://langfuse.com/security/data-regions)
  de Langfuse Cloud (`https://cloud.langfuse.com`) aloja los datos en Irlanda, con
  copias en otra región de la UE. La titular debe usar siempre esa región y
  revisar la lista de subencargados. No debe apuntar `LANGFUSE_BASE_URL` a la región
  de EE. UU. sin una base de transferencia documentada.
- **Conservación (RGPD 5.1.e):** la titular debe fijar en el proyecto la menor
  retención que permita controlar costes (propuesta: 30 días). No hay un periodo
  verificado para el plan Hobby.
- **Transparencia (RGPD 13 y 14) y registro (RGPD 30):** el aviso completo
  (`/privacidad`, versión `2026-12-15-langfuse`) nombra a Langfuse, los datos
  técnicos, la base y el derecho de oposición. La titular debe añadir el
  tratamiento a su registro de actividades.
- **Seguridad (RGPD 32):** `LANGFUSE_SECRET_KEY` vive solo en variables de
  Railway y `.env`, nunca en Git ni en logs; el host debe ser https y el envío
  falla sin afectar al bot. Se rota la clave si hay indicios de exposición.

## Derechos

- acceso: `/privacidad`;
- rectificación: `/perfil` y `/clave`;
- supresión: quitar una actividad, vaciar la agenda o usar `/borrar`;
- retirada del consentimiento del proveedor: eliminar la clave con `/clave`;
- limitación, oposición, portabilidad y reclamaciones: contacto de la persona
  responsable mostrado por `CONTROLLER_CONTACT`.

El proyecto aún no automatiza una exportación estructurada para portabilidad ni
una marca de limitación. Son medidas operativas de la responsable y una mejora
pendiente (DP-07; RGPD 18, 20 y 21).

## Seguridad y minimización

- chats privados únicamente y acceso lógico por `chat_id`;
- AES-GCM de 256 bits, IV aleatorio y `chat_id` como dato asociado;
- descifrado de la clave solo durante la creación y ejecución del adaptador de
  la petición;
- sustitución transaccional que destruye ciphertext e IV anteriores y bloquea
  solo proveedor, evidencia del consentimiento y huella irreversible;
- una réplica, transacciones inmediatas, WAL y claves foráneas;
- errores y eventos sin identificadores, preguntas ni secretos;
- valores de perfil restrictivos por defecto;
- fallo cerrado si falta una variable o el volumen;
- purga automática de registros vencidos;
- GitHub Actions y revisión de secretos antes de integrar.

## Copias y logs

El volumen del piloto no tiene una copia programada documentada. Railway permite
copias manuales y calendarios diarios, semanales y mensuales; cualquier copia
puede contener datos que después se hayan suprimido. La restauración exige
reaplicar las solicitudes posteriores a la copia antes de reabrir el servicio.

Railway conserva logs del plan Hobby 7 días. Por diseño solo contienen eventos
técnicos, pero Railway también procesa datos de uso de la plataforma conforme a
su DPA y política. La guía de operación documenta revisión e incidentes.

## Riesgos

| Riesgo | Medida | Residual |
| --- | --- | --- |
| Acceso cruzado entre familias | Clave primaria, puertos por `chat_id`, AES-GCM asociado y tests | Un fallo de aplicación futuro puede romper el aislamiento |
| Exposición de una clave | Borrado del mensaje, cifrado, variables y logs mínimos | Telegram conserva el mensaje si `deleteMessage` falla |
| Pérdida o corrupción del volumen | Volumen persistente y procedimiento de copias | Aún falta decidir y probar el calendario |
| Restaurar datos suprimidos | Bloqueo y procedimiento de restauración | Requiere registro operativo de solicitudes posteriores |
| Transferencia internacional | DPF o mecanismo contractual aplicable; cuenta comercial y DPA exigidos para IA | Cambios de certificación, contrato, DPA o subencargados |
| Coste o abuso | Tope de familias, límite por chat y una réplica; Langfuse, si se activa, muestra tokens y coste por modelo | Solo observa: no hay límite de gasto del workspace configurado |
| Fuga de datos hacia Langfuse | El puerto `LlmUsageRecorder` solo admite metadatos; host https, proyecto en la UE y fallos sin efecto sobre el bot | Un cambio futuro del adaptador podría ampliar lo que se envía |
| Datos de menores | Franja sin nombre ni fecha; aceptación de adulto | Verificación de tutela solo declarativa |

## Resultado y pendientes

La implementación reduce el tratamiento a pequeña escala y separa los datos de
cada familia. No se declara la DPIA cerrada. Antes de ampliar el piloto quedan:

- validar la verificación de tutela;
- confirmar formalización de cada DPA y revisar mecanismos de transferencia y
  subencargados;
- fijar un límite de gasto;
- si se activa Langfuse: formalizar su DPA, usar la región UE, fijar la
  retención, añadirlo al registro de actividades;
- decidir, probar y registrar copias y restauraciones;
- definir los procedimientos de limitación, oposición y portabilidad;
- repetir la revisión del DPF y del DPA cuando cambien las condiciones.

Nota DP-14: se tratan franjas de edad de menores a pequeña escala y no hay
perfilado, puntuación ni decisiones significativas sobre personas. El estado de
la DPIA sigue siendo «pendiente» (RGPD 35).
