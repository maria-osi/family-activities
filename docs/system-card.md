# System card

## Descripción

Family Culture Bot descubre actividades culturales infantiles, responde
preguntas en Telegram y envía un resumen semanal. Se ejecuta en Railway con una
sola réplica, long polling y SQLite persistente.

La selección, las fechas, las zonas y los filtros se resuelven con reglas
locales. Cada familia puede usar solo ese camino o elegir Groq, OpenAI, Claude o
Gemini. El proveedor elegido solo interpreta una pregunta que el flujo local no
entiende y usa la clave de esa familia.

## Uso previsto

Piloto para 3-4 familias de confianza en chats privados. La persona adulta da el
consentimiento, elige distrito y aporta una franja de edad sin nombre ni fecha
de nacimiento. El resultado orienta ocio cultural; no toma decisiones sobre
menores ni sustituye información del organizador.

No está previsto para grupos, publicación de perfiles, emergencias, decisiones
educativas o de protección, ni para datos de salud o categorías especiales.

## Datos y modelos

El bot guarda el identificador de chat, perfil, consentimientos, estado, límite
de tasa, clave cifrada opcional, historial de envíos y actividades añadidas a la
agenda personal, además de totales diarios de consumo de IA por proveedor y una
copia del catálogo de las agendas, ambos sin datos de las familias. No guarda
preguntas, nombres, apellidos ni fechas de nacimiento.

El intérprete local es el camino principal. Si la familia elige un proveedor,
confirma una cuenta comercial con DPA, consiente y guarda una clave, ese proveedor
recibe solo el texto de una pregunta ambigua. El modelo depende del proveedor y
de la variable de despliegue correspondiente. Los cuatro adaptadores normalizan
zona y fecha; el bot valida esos campos con reglas locales y vuelve al intérprete
local ante error o configuración incompleta.

## Evaluación

Las pruebas cubren reglas, adaptadores SQLite, cifrado, separación por familia,
Telegram, envíos y flujo multiusuario. Antes de integrar se ejecutan `pytest`,
`ruff check`, `ruff format --check` y `lint-imports` en local y en GitHub
Actions.

La validación de producción debe comprobar persistencia tras redespliegue,
aislamiento entre dos familias, borrado del mensaje con la clave y envío semanal
en horario de Madrid.

## Supervisión

Railway conserva logs técnicos 7 días en Hobby. El bot registra categorías de
fallo sin identificadores, preguntas ni secretos. La persona titular revisa
reinicios, fallos de entrega y de actualización, y aplica la guía de incidentes.
También revisa el resumen de consumo de IA (`python -m family_culture_bot
llm-usage`): llamadas, fallos por tipo, latencia, tokens y coste estimado por
día y proveedor, a partir de totales diarios que la base conserva 90 días.

## Limitaciones

- Las agendas pueden estar incompletas, desactualizadas o fallar.
- Una actividad puede no ser adecuada aunque coincida con la franja estimada.
- El proveedor configurado puede interpretar mal una zona o fecha; la validación
  local reduce, no elimina, ese riesgo.
- Una sola réplica evita conflictos, pero crea un único punto de fallo.
- El coste real necesita observar al menos una semana de uso.
- Copias, plazo de bloqueo y transferencias internacionales requieren revisión
  periódica de configuración, contrato y fuentes oficiales.
