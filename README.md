# Family Culture Bot

Bot de Telegram para que varias familias descubran actividades culturales
infantiles. Cada chat privado completa su alta, mantiene su propio perfil y
puede elegir Groq, OpenAI, Claude o Gemini y aportar una clave cifrada para
interpretar preguntas difíciles. También puede usar solo la interpretación local.

El servicio se ejecuta en Railway con una sola réplica, long polling y SQLite
en un volumen persistente. No necesita un Mac encendido ni un servidor HTTP.

## Requisitos

- Python 3.12 o posterior.
- Una cuenta y un bot de Telegram.
- Para producción, un proyecto de Railway con un volumen montado en `/data`.

## Desarrollo local

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Exporta las variables obligatorias y arranca el paquete:

```bash
export TELEGRAM_BOT_TOKEN="..."
export LLM_KEY_MASTER_KEY="..."
export CONTROLLER_CONTACT="..."
export DATABASE_PATH="$PWD/data/family-culture-bot.sqlite3"
mkdir -p data
python -m family_culture_bot
```

`LLM_KEY_MASTER_KEY` debe contener 32 bytes codificados en base64. Puede
generarse sin imprimir otros secretos con:

```bash
python -c 'import base64, os; print(base64.b64encode(os.urandom(32)).decode())'
```

Las variables opcionales son `MAX_USERS` (4), `WEEKLY_SEND_TIME` (`09:00`),
`GROQ_MODEL` (`openai/gpt-oss-20b`), `OPENAI_MODEL` (`gpt-4o-mini`),
`CLAUDE_MODEL` (`claude-3-5-haiku-20241022`) y `GEMINI_MODEL`
(`gemini-2.0-flash-001`). La referencia completa está en
[`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).

## Uso

El primer mensaje de un chat privado inicia el alta. La persona adulta acepta
la información básica de privacidad, elige distrito, indica la franja de edad
y decide con botones si quiere usar OpenAI, Gemini, Claude, Groq u omitir la IA
y quedarse con la interpretación local. Para usar un proveedor confirma que su
cuenta comercial tiene un DPA vigente, acepta su aviso y añade su propia clave. Al terminar ve un
resumen sin secretos de su zona, edades, proveedor y estado de clave. Después
puede preguntar en lenguaje natural y recibe el resumen semanal cada viernes.

Comandos principales:

- `/privacidad`: muestra la información completa y los datos guardados.
- `/configuracion`: muestra distrito, edades y proveedor, y permite cambiarlos.
- `/agenda`: muestra las actividades guardadas y permite quitarlas o vaciar la lista.
- `/perfil`: sustituye distrito y franja de edad.
- `/clave`: cambia o elimina el proveedor y la clave de IA.
- `/exportar`: envía tus datos en JSON, sin la clave.
- `/limitar` y `/reanudar`: conserva tus datos sin usarlos, o levanta la limitación.
- `/borrar`: retira los consentimientos y suprime los datos de uso.

Consulta [`docs/USAGE.md`](docs/USAGE.md) para el flujo completo.

## Comprobaciones

```bash
python -m pytest
ruff check .
ruff format --check .
lint-imports
git diff --check
```

GitHub Actions ejecuta las mismas comprobaciones. Railway despliega desde
`main` cuando el commit integrado las supera.

## Despliegue

La imagen se define en `Dockerfile` y la política del proceso en
`railway.toml`. El volumen se configura en Railway, no en ese fichero. La guía
de despliegue, copias, restauración e incidentes está en
[`docs/operations.md`](docs/operations.md).

## Documentación

- [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md): variables y configuración.
- [`docs/USAGE.md`](docs/USAGE.md): alta, preguntas y envío semanal.
- [`docs/operations.md`](docs/operations.md): operación en Railway.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): capas y persistencia.
- [`docs/security.md`](docs/security.md): amenazas y mitigaciones.
- [`docs/dpia.md`](docs/dpia.md): evaluación de protección de datos.
- [`docs/system-card.md`](docs/system-card.md): uso previsto y límites.
- [`docs/ROADMAP.md`](docs/ROADMAP.md): estado y entregas pendientes.

## Licencia

Consulta [`LICENSE`](LICENSE) y [`NOTICE`](NOTICE).
