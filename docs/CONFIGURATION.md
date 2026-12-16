# Configuración

## Variables de entorno

El proceso no carga `.env` por sí mismo. En local, exporta las variables en la
shell; en Railway, créalas como variables del servicio. `.env` y `data/` están
fuera de Git.

| Variable | Uso | Valor por defecto |
| --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | Token del bot compartido. Obligatoria. | — |
| `LLM_KEY_MASTER_KEY` | Clave maestra AES-256 en base64; debe decodificar a 32 bytes. Obligatoria. | — |
| `CONTROLLER_CONTACT` | Contacto de la persona responsable mostrado en los textos de privacidad. Obligatoria. | — |
| `DATABASE_PATH` | Ruta absoluta de SQLite. En Railway debe estar dentro de `/data`. Obligatoria. | — |
| `MAX_USERS` | Máximo de familias registradas o en alta; entero positivo. | `4` |
| `WEEKLY_SEND_TIME` | Hora de envío con formato `HH:MM`, en `Europe/Madrid`. | `09:00` |
| `GROQ_MODEL` | Modelo usado con la clave de cada familia. | `openai/gpt-oss-20b` |
| `OPENAI_MODEL` | Modelo usado para OpenAI. | `gpt-4o-mini` |
| `CLAUDE_MODEL` | Modelo usado para Claude. | `claude-3-5-haiku-20241022` |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | Opcionales y juntas: registran en Langfuse modelo, tokens y latencia de cada llamada a IA, sin texto de preguntas ni datos de la familia. `LANGFUSE_BASE_URL` debe ser https (región UE: `https://cloud.langfuse.com`; EE. UU.: `https://us.cloud.langfuse.com`). Sin ellas el consumo se sigue sumando en la base del bot, pero no se envía a Langfuse. | vacío |
| `GEMINI_MODEL` | Modelo usado para Gemini. | `gemini-2.0-flash-001` |

Con Docker Compose: copia `.env.example` a `.env`, rellénalo y ejecuta
`docker compose up -d --build`. Compose inyecta `.env` y fija `DATABASE_PATH`
dentro del volumen `bot-data`.

Si falta una variable obligatoria o su formato es inválido, el proceso termina
antes de conectarse a Telegram. El error nombra la variable, nunca el valor.
No existen `TELEGRAM_CHAT_ID`, `GROQ_API_KEY`, `GROQ_ENABLED` ni
`DELIVERY_LOG_PATH`: pertenecían al despliegue local de una sola familia.

## Perfil y alta

No hay un `config/profiles.yml`. Cada chat privado crea su perfil en SQLite tras
aceptar la información básica. El alta pregunta distrito y franja de edad. Los
campos que no pregunta salen de `config/profile_defaults.yml`, que contiene
solo valores restrictivos y ningún dato real.

`config/privacy_notice.yml` es la única fuente de los textos básico, completo y
específico de Groq, OpenAI, Claude y Gemini. Su `version` se guarda con cada
consentimiento. Si cambia el sentido del texto, incrementa la versión. El alta
solo admite una clave de una cuenta comercial con DPA vigente y mecanismo de
transferencia internacional aplicable.

## Base de datos

SQLite guarda:

- cuenta, estado del alta, distrito y franjas de edad por `chat_id`;
- actividades guardadas en la agenda personal, con fecha, lugar y enlace;
- consentimientos con versión, fecha y proveedor;
- proveedor activo o pendiente y una única clave cifrada, con IV aleatorio y
  el `chat_id` como dato asociado;
- último `update_id`, límite de preguntas y registros de envíos por familia;
- datos bloqueados por supresión o rectificación;
- totales diarios de consumo de IA en `llm_usage_daily` (migración
  `005_add_llm_usage_daily.sql`): una fila por día, proveedor y resultado, con
  llamadas, latencia, tokens y coste estimado, sin `chat_id`, texto, clave ni
  modelo. Se registran con o sin las variables `LANGFUSE_*`;
- catálogo de actividades de cada agenda en `activity_catalog` (migración
  `006_add_activity_catalog.sql`), sin datos de las familias. Incluye el público,
  los días de la semana y las fechas excluidas que publica la agenda (migración
  `008_add_activity_audience_and_sessions.sql`).

Las migraciones numeradas están en
`src/family_activities/infrastructure/sqlite/migrations/` y se aplican al
arrancar. El directorio padre de `DATABASE_PATH` debe existir y ser escribible:
el proceso no lo crea para evitar una base efímera si falta el volumen.
La migración `002_add_llm_provider.sql` asigna Groq a las cuentas que ya tenían
su clave o consentimiento y lleva las altas incompletas a elegir proveedor.

Conservación:

- envíos y huellas: 56 días;
- altas sin completar: 7 días;
- catálogo de actividades de las agendas: 7 días;
- totales de consumo de IA: 90 días;
- datos bloqueados: 3 años. Al cambiar o quitar el proveedor, la clave anterior,
  su ciphertext y su IV se destruyen; solo se bloquean el proveedor, la evidencia
  del consentimiento y una huella irreversible de la clave.

## Ficheros versionados

- `config/areas.yml`: los 21 distritos, los 131 barrios administrativos y alias
  vecinales de uso habitual.
- `config/search_policy.yml`: política de búsqueda.
- `config/profile_defaults.yml`: preferencias restrictivas por defecto.
- `config/privacy_notice.yml`: textos y versión de consentimientos.
- `config/llm_prices.yml`: precios en dólares por millón de tokens de entrada y
  de salida, por proveedor y modelo, con la fuente y la fecha de consulta en un
  comentario. Una llamada a un modelo que no figura en el fichero, también uno
  cambiado con `GROQ_MODEL`, `OPENAI_MODEL`, `CLAUDE_MODEL` o `GEMINI_MODEL`,
  cuenta como «sin coste» y no suma coste estimado. Si el fichero falta o está
  mal formado, el bot no arranca y sale con código 2. El resumen de consumo no
  lo lee.

Ninguno debe contener identificadores, contactos reales, tokens ni claves.
