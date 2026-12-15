# Evaluación de impacto en la protección de datos (DPIA)

Estado: cerrada para el piloto de hasta cuatro familias, con revisión periódica.
Revisión técnica: 15 de diciembre de 2026. No es asesoramiento jurídico.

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
| Totales diarios de consumo de IA por proveedor y resultado | Controlar el gasto y la fiabilidad de los proveedores | 90 días en la base del bot; sin `chat_id`, texto, clave, modelo ni hora, no se vinculan a una familia |
| Metadatos de consumo de IA por llamada (solo si la titular activa Langfuse) | Medir tokens, latencia y coste por modelo | Según la retención del proyecto de Langfuse; sin `chat_id` ni texto, no se vinculan a una familia |
| Datos bloqueados | Atender responsabilidades legales sin uso ordinario | 3 años; al sustituir una clave solo quedan proveedor, evidencia del consentimiento y huella irreversible |

No se guardan nombres, apellidos, fechas de nacimiento ni texto de preguntas.
La base del bot suma cada llamada a la IA en la tabla `llm_usage_daily`, una
fila por día, proveedor y resultado. Langfuse recibe solo proveedor, modelo, número de tokens, latencia y resultado
de cada llamada; nunca el texto de la pregunta, la respuesta, la clave ni el
`chat_id`.

## Necesidad y proporcionalidad

Revisión de cada dato frente a su finalidad (RGPD 5.1.c y 35.7.b):

- **`chat_id`:** imprescindible para responder en Telegram y separar familias; no
  hay alternativa menos intrusiva.
- **Distrito y franja de edad:** lo mínimo para filtrar actividades. No se pide
  nombre, fecha de nacimiento, dirección ni centro escolar.
- **Clave cifrada del proveedor:** opcional. Sin ella el bot usa el intérprete
  local, de modo que la IA es una mejora y no una condición del servicio.
- **Texto de la pregunta:** nunca se guarda. Solo se envía al proveedor cuando la
  familia lo ha elegido, ha consentido y la regla local no basta.
- **Totales de consumo de IA:** sumas diarias por proveedor y resultado, sin
  modelo ni hora, bastan para ver el gasto y los fallos; un registro por llamada
  revelaría cuándo pregunta cada familia.
- **Plazos:** 56 días para evitar repeticiones, 7 días para altas incompletas,
  90 días para los totales de consumo de IA y 3 años de bloqueo solo de la
  evidencia necesaria ante responsabilidades.
- **Alternativas descartadas:** un perfil en YAML privado, un CRM o cuentas con
  nombre habrían recogido más datos; un bot sin estado no podría evitar
  duplicados ni respetar el aislamiento por familia.

El tratamiento es proporcionado: pocos datos, escala de cuatro familias, sin
categorías especiales ni decisiones automatizadas con efectos significativos.

## Base y consentimiento

La base declarada es el consentimiento de la persona adulta para el perfil y la
franja de edad del menor a su cargo. El envío del texto de una pregunta al
proveedor elegido tiene un consentimiento separado y exige una cuenta comercial
con DPA vigente y un mecanismo de transferencia aplicable. Ambos requieren una
acción afirmativa y se guardan con versión y fecha; el segundo también registra
el proveedor. `/borrar` retira ambos; `/clave` permite retirar o sustituir el de
IA sin impedir el uso local.

**Menores y tutela (DP-04).** El servicio se dirige a personas adultas y quien
consiente es la persona adulta, que declara en el alta tener la patria potestad
o la tutela. El bot no recoge ningún dato identificable del menor: solo una
franja de edad, sin nombre, fecha de nacimiento ni otro dato que permita
identificarlo, y el menor no usa el bot ni presta consentimiento. Por eso el
artículo 8 del RGPD y el 7 de la LOPDGDD, que regulan el consentimiento del
menor en servicios de la sociedad de la información, no resultan aplicables, y
no se exige una verificación reforzada de la tutela. La declaración del alta es
suficiente para este tratamiento. Si se añadiera cualquier dato identificable del
menor, o el menor pudiera usar el bot, esta conclusión se revisa antes.

## Destinatarios

- **Railway:** encargado del alojamiento, volumen y logs técnicos. Recibe los
  datos que el proceso guarda o usa en su infraestructura.
- **Telegram:** responsable independiente de la mensajería; entrega mensajes y
  recibe respuestas.
- **Groq, OpenAI, Anthropic o Google:** el proveedor que elija la familia actúa
  bajo su cuenta comercial, DPA y clave; recibe solo el texto de una pregunta
  ambigua y, en el modo libre, una lista de unas 40 actividades públicas de la
  agenda municipal, sin datos del perfil. El bot no admite una clave si la persona no confirma esas condiciones.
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

## Totales de consumo de IA

El bot guarda siempre, con o sin Langfuse, los totales de consumo de IA en la
tabla `llm_usage_daily` de su base.

- **Datos y minimización (RGPD 5.1.c y 25):** una fila por día (hora de Madrid),
  proveedor y resultado, con número de llamadas, latencia total y máxima, tokens
  de entrada y salida, llamadas sin tokens, coste estimado y llamadas sin precio.
  No hay columnas de `chat_id`, texto de la pregunta, respuesta, clave, modelo ni
  hora. Se tratan con cautela como posibles datos personales, igual que los
  metadatos de Langfuse.
- **Finalidad y base (RGPD 5.1.b y 6.1.f):** controlar el gasto y la fiabilidad
  de los proveedores, con la misma base que el registro en Langfuse: interés
  legítimo de la titular.
- **Conservación (RGPD 5.1.e):** 90 días. Cada registro nuevo borra las filas
  de días anteriores al corte.
- **Derechos (RGPD 11, 15 y 21):** los totales no se pueden atribuir a un chat,
  así que no entran en `/exportar` ni cambian con `/borrar`, y el RGPD 11 libera
  de atender sobre ellos los derechos que exigirían identificar a la familia. La
  oposición se ejerce por el contacto de `CONTROLLER_CONTACT`.
- **Acceso:** el resumen se consulta solo desde la línea de órdenes con acceso a
  la base (`python -m family_culture_bot llm-usage`); ningún comando de Telegram
  lo muestra.
- **Transparencia y registro (RGPD 13 y 30):** el aviso del alta y la descripción del perfil
  (versión `2026-12-15-llm-usage`) describe estos totales y su plazo. La titular
  añade el tratamiento a su registro de actividades.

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
- **Conservación (RGPD 5.1.e):** la titular declaró el 15 de diciembre de 2026 que fijó en el proyecto la menor
  retención que permite controlar costes (propuesta: 30 días). Esta DPIA no
  verifica un periodo del plan Hobby.
- **Transparencia (RGPD 13 y 14) y registro (RGPD 30):** el aviso del alta y la descripción del perfil
  (versión `2026-12-15-llm-usage`) nombra a Langfuse, los datos
  técnicos, la base y el derecho de oposición. La titular debe añadir el
  tratamiento a su registro de actividades.
- **Seguridad (RGPD 32):** `LANGFUSE_SECRET_KEY` vive solo en variables de
  Railway y `.env`, nunca en Git ni en logs; el host debe ser https y el envío
  falla sin afectar al bot. Se rota la clave si hay indicios de exposición.

## Derechos

- acceso y portabilidad: `/exportar`;
- rectificación: `/perfil` y `/clave`;
- supresión: quitar una actividad, vaciar la agenda o usar `/borrar`;
- retirada del consentimiento del proveedor: eliminar la clave con `/clave`;
- portabilidad: `/exportar`;
- limitación: `/limitar` y `/reanudar`;
- oposición y reclamaciones: contacto de la persona
  responsable mostrado por `CONTROLLER_CONTACT`.

La portabilidad y la limitación se automatizan con `/exportar`, `/limitar` y
`/reanudar` (DP-07; RGPD 18 y 20). La oposición se atiende por contacto.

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

La titular declaró el 15 de diciembre de 2026 que decidió el calendario de copias
y probó la restauración. Railway permite copias manuales y calendarios diarios,
semanales y mensuales; cualquier copia puede contener datos que después se hayan
suprimido. La restauración exige
reaplicar las solicitudes posteriores a la copia antes de reabrir el servicio.

Railway conserva logs del plan Hobby 7 días. Por diseño solo contienen eventos
técnicos, pero Railway también procesa datos de uso de la plataforma conforme a
su DPA y política. La guía de operación documenta revisión e incidentes.

## Brechas, registro, delegado y consulta previa

- **Brechas (RGPD 33 y 34):** ante una brecha de seguridad con riesgo para las
  familias, la titular notifica a la Agencia Española de Protección de Datos en
  un máximo de 72 horas desde que la conoce, con naturaleza, categorías y
  número aproximado de afectados, consecuencias y medidas. Si el riesgo es alto,
  avisa también a las familias afectadas por su chat, en lenguaje claro. Anota
  toda brecha, con hechos, efectos y medidas, aunque no se notifique. Los pasos
  técnicos están en [operations.md](operations.md#registros-e-incidentes).
- **Registro de actividades (RGPD 30):** el tratamiento es habitual, así que la
  titular mantiene el registro. Esta DPIA aporta la base: finalidades, categorías
  de datos e interesados, destinatarios, transferencias, plazos y medidas de
  seguridad.
- **Delegado de protección de datos (RGPD 37):** no es obligatorio. La titular no
  es una autoridad pública, no hace observación sistemática a gran escala y no
  trata categorías especiales a gran escala. Se revisa si cambia la escala.
- **Consulta previa (RGPD 36):** no procede mientras el riesgo residual siga
  siendo bajo o medio con las medidas descritas. Si no se pudiera mitigar un
  riesgo alto, se consultaría a la Agencia antes de tratar.
- **Opinión de las familias (RGPD 35.9):** no se ha hecho consulta formal por la
  escala de piloto; las familias participantes conocen el tratamiento por el
  aviso del alta y por la descripción del perfil.
- **Decisiones automatizadas (RGPD 22):** no las hay. La IA solo normaliza zona y
  fecha, y las reglas del dominio deciden la búsqueda.

## Ejercicio de derechos

Los derechos se ejercen desde el propio chat, lo que acredita la identidad de
quien los pide, o por el contacto de `CONTROLLER_CONTACT`. La titular responde
en un mes como máximo (RGPD 12.3), prorrogable dos meses si es compleja, con
aviso.

- **Portabilidad (RGPD 20):** `/exportar` envía en JSON el distrito, la franja de
  edad, el proveedor, los consentimientos con fecha y versión, el número de
  envíos y las actividades guardadas. Nunca incluye la clave cifrada.
- **Limitación (RGPD 18):** `/limitar` conserva los datos sin usarlos: excluye al
  chat del envío semanal y de la interpretación con IA. `/reanudar` la levanta.
  `/exportar` y `/borrar` siguen disponibles durante la limitación.
- **Oposición (RGPD 21):** la familia puede oponerse a las medidas basadas en
  interés legítimo (totales de consumo en la base y registro en Langfuse) y a
  cualquier tratamiento, por el contacto de `CONTROLLER_CONTACT`; se atiende
  dejando de enviar sus metadatos o borrando su cuenta con `/borrar`. Los
  totales ya guardados no se pueden separar por familia (ver «Totales de
  consumo de IA»).
- **Menores:** los derechos los ejerce la persona adulta con la patria potestad
  o la tutela.

## Revisión periódica

La titular revisa esta DPIA al menos cada seis meses y siempre que cambie el
tratamiento: un proveedor de IA nuevo, un dato nuevo, un destinatario nuevo,
más de cuatro familias, la activación de Langfuse o un cambio en un DPA, el DPF
o la lista de subencargados. Cada revisión actualiza la fecha de la cabecera.

## Riesgos

| Riesgo | Medida | Residual |
| --- | --- | --- |
| Acceso cruzado entre familias | Clave primaria, puertos por `chat_id`, AES-GCM asociado y tests | Un fallo de aplicación futuro puede romper el aislamiento |
| Exposición de una clave | Borrado del mensaje, cifrado, variables y logs mínimos | Telegram conserva el mensaje si `deleteMessage` falla |
| Pérdida o corrupción del volumen | Volumen persistente, calendario de copias y procedimiento de restauración | Las copias pueden contener datos suprimidos; la titular declaró calendario y prueba el 15 de diciembre de 2026 |
| Restaurar datos suprimidos | Bloqueo y procedimiento de restauración | Requiere registro operativo de solicitudes posteriores |
| Transferencia internacional | DPF o mecanismo contractual aplicable; cuenta comercial y DPA exigidos para IA | Cambios de certificación, contrato, DPA o subencargados |
| Coste o abuso | Tope de familias, límite por chat y una réplica; totales diarios locales con coste estimado y resumen `llm-usage`; Langfuse, si se activa, muestra tokens y coste por modelo | Solo observa; el límite de gasto del workspace lo declaró activado la titular el 15 de diciembre de 2026; el coste es estimado y los modelos sin precio en `config/llm_prices.yml` no suman coste |
| Totales de consumo vinculados a una familia | Tabla sin `chat_id`, texto, clave, modelo ni hora; 90 días; resumen solo por línea de órdenes | Con cuatro familias y pocas llamadas al día, un total diario podría delatar el uso de una familia concreta |
| Fuga de datos hacia Langfuse | El puerto `LlmUsageRecorder` solo admite metadatos; host https, proyecto en la UE y fallos sin efecto sobre el bot | Un cambio futuro del adaptador podría ampliar lo que se envía |
| Datos de menores | Franja sin nombre ni fecha; aceptación de adulto | Artículo 8 no aplicable: no hay dato identificable del menor ni uso del bot por el menor |

## Resultado y pendientes

La implementación reduce el tratamiento a pequeña escala y separa los datos de
cada familia. La documentación cubre lo que exige el RGPD 35.7 y la titular ha
declarado cerradas las acciones que le corresponden.

| Punto | Quién | Estado |
| --- | --- | --- |
| Necesidad y proporcionalidad (RGPD 35.7.b) | Documentación | Cerrado |
| Procedimiento ante brechas (RGPD 33 y 34) | Documentación | Cerrado |
| Registro de actividades, DPD y consulta previa (RGPD 30, 37 y 36) | Documentación y titular | Cerrado |
| Revisión periódica y disparadores | Documentación | Cerrado |
| Limitación, oposición y portabilidad (RGPD 12, 18, 20 y 21) | Código y titular | Cerrado: `/exportar`, `/limitar` y `/reanudar` (DP-07) |
| Verificación de tutela (RGPD 8, LOPDGDD 7) | Documentación | Cerrado: el artículo 8 no aplica, ver «Base y consentimiento» (DP-04) |
| DPA de Railway y, si se usa, de Langfuse; subencargados y transferencias | Titular | Cerrado, declarado por la titular el 15 de diciembre de 2026 |
| Límite de gasto en Railway | Titular | Cerrado, declarado por la titular el 15 de diciembre de 2026 |
| Calendario de copias y prueba de restauración | Titular | Cerrado, declarado por la titular el 15 de diciembre de 2026 |
| Langfuse: región UE, retención y registro de actividades | Titular | Cerrado, declarado por la titular el 15 de diciembre de 2026 |
| Revisión del DPF y de los DPA cuando cambien las condiciones | Titular | Periódico (ver «Revisión periódica») |

La titular conserva la evidencia de lo que declara cerrado (aceptación de los
DPA, captura del límite de gasto, calendario y registro de la restauración,
registro de actividades). Esta DPIA no la acredita por sí sola.

Nota DP-14: se tratan franjas de edad de menores a pequeña escala y no hay
perfilado, puntuación ni decisiones significativas sobre personas. La DPIA
queda cerrada para el piloto y se revisa según el apartado «Revisión periódica»
(RGPD 35.11).
