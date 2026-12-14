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
de Groq. Su `version` se guarda con cada consentimiento. Si cambia el sentido
del texto, incrementa la versión.

## Base de datos

SQLite guarda:

- cuenta, estado del alta, distrito y franjas de edad por `chat_id`;
- consentimientos con versión y fecha;
- clave de Groq cifrada, con IV aleatorio y el `chat_id` como dato asociado;
- último `update_id`, límite de mensajes y registros de envíos por familia;
- datos bloqueados por supresión o rectificación.

Las migraciones numeradas están en
`src/family_culture_bot/infrastructure/sqlite/migrations/` y se aplican al
arrancar. El directorio padre de `DATABASE_PATH` debe existir y ser escribible:
el proceso no lo crea para evitar una base efímera si falta el volumen.

Conservación:

- envíos y huellas: 56 días;
- altas sin completar: 7 días;
- datos bloqueados: 3 años, plazo pendiente de validación jurídica.

## Ficheros versionados

- `config/areas.yml`: mapa de distritos y zonas.
- `config/search_policy.yml`: política de búsqueda.
- `config/profile_defaults.yml`: preferencias restrictivas por defecto.
- `config/privacy_notice.yml`: textos y versión de consentimientos.

Ninguno debe contener identificadores, contactos reales, tokens ni claves.
