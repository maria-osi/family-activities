# Family activities

Bot de Telegram para que las familias encuentren actividades culturales
infantiles en Madrid. Cada familia indica su distrito y las edades, pregunta en
lenguaje natural y recibe cada viernes un resumen. Las actividades que le
interesan se guardan en su agenda con un botón.

<p align="center">
  <img src="docs/assets/bot-telegram.png" width="720" alt="Chat de Telegram: a la pregunta sobre actividades de la semana en Hortaleza, el bot responde con dos fichas agrupadas por día, con hora, lugar, precio, edad recomendada, enlace y un botón para añadir cada una a la agenda">
</p>

- [Presentación del proyecto](docs/ACTUAL-presentacion-10min-v2-family-activities.pptx) (PowerPoint)
- [Guía de uso completa](docs/USAGE.md)
- [Arquitectura](docs/ARCHITECTURE.md)

## Qué se puede hacer

| En el chat | Qué pasa |
| --- | --- |
| Primer mensaje | Alta guiada: privacidad, distrito, edades y, si se quiere, proveedor de IA. |
| «¿Qué hay esta semana en Hortaleza?» | Fichas con fecha, hora, lugar, precio, edad y enlace. |
| Preguntar por un sitio concreto | Actividades a unos 30 minutos andando. Requiere IA activada. |
| «Algo tranquilo para un día de lluvia» | Recomendación en texto libre sobre fichas reales de la agenda. Requiere IA activada. |
| Botón «Añadir» y `/agenda` | Guarda actividades, las ordena por fecha y permite quitarlas. |
| Viernes | Resumen semanal automático, sin repetir lo ya enviado. |
| `/configuracion`, `/clave` | Cambia distrito, edades, proveedor o clave de IA. |
| `/exportar`, `/limitar`, `/borrar` | Exportación, limitación y supresión de los datos. |

## Cómo responde a una pregunta

1. El intérprete local lee la zona, la fecha y la edad.
2. Si no le basta y la familia ha activado la IA, el proveedor elegido (Groq,
   OpenAI, Claude o Gemini) interpreta la pregunta con la clave de esa familia.
3. El bot valida la respuesta con sus propias reglas.
4. Busca en la agenda y filtra por zona, fecha y edad.
5. Contesta con fichas reales y su enlace.

La IA es opcional: sin ella, el bot funciona con la interpretación local.

## Privacidad

- No guarda el texto de las preguntas, nombres ni fechas de nacimiento.
- La clave de IA se cifra con AES-GCM y el mensaje que la contiene se borra del chat.
- El proveedor de IA no recibe el perfil, la edad guardada ni el identificador del chat.

El detalle está en la [evaluación de impacto](docs/dpia.md), la
[clasificación según el AI Act](docs/ai-act.md) y las
[amenazas y mitigaciones](docs/security.md).

## Arrancarlo

Requiere Python 3.12 o posterior y un bot de Telegram.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"

export TELEGRAM_BOT_TOKEN="..."
export CONTROLLER_CONTACT="..."
# 32 bytes en base64
export LLM_KEY_MASTER_KEY="$(python -c 'import base64, os; print(base64.b64encode(os.urandom(32)).decode())')"
export DATABASE_PATH="$PWD/data/family-activities.sqlite3"

mkdir -p data
python -m family_activities
```

Guarda `LLM_KEY_MASTER_KEY`: con otra clave no se pueden descifrar las ya
almacenadas. Las variables opcionales están en
[`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).

En producción se ejecuta en Railway con una sola réplica, long polling y SQLite
en un volumen montado en `/data`. La [guía de operación](docs/operations.md)
cubre despliegue, copias e incidentes.

## Comprobaciones

```bash
python -m pytest        # pruebas
ruff check .            # lint
ruff format --check .   # formato
lint-imports            # fronteras entre capas
```

GitHub Actions ejecuta las mismas comprobaciones y Railway despliega desde
`main` cuando pasan.

## Carpetas

| Carpeta | Qué hay |
| --- | --- |
| `src/family_activities/domain/` | Reglas puras: edades, fechas, distancias, retención. |
| `src/family_activities/application/` | Casos de uso y puertos. |
| `src/family_activities/infrastructure/` | SQLite, cifrado, proveedores de IA, Telegram y agenda. |
| `src/family_activities/presentation/` | Mensajes, comandos, botones y planificador. |
| `config/` | Zonas, precios de IA y políticas en YAML. |
| `tests/` | Pruebas automáticas. |
| `docs/` | Documentación y presentación. |

## Documentos

| Tema | Documentos |
| --- | --- |
| Producto | [Constitución](docs/CONSTITUTION.md), [uso](docs/USAGE.md), [hoja de ruta](docs/ROADMAP.md) |
| Técnica | [Arquitectura](docs/ARCHITECTURE.md), [configuración](docs/CONFIGURATION.md), [operación](docs/operations.md) |
| Cumplimiento | [AI Act](docs/ai-act.md), [DPIA](docs/dpia.md), [seguridad](docs/security.md), [system card](docs/system-card.md) |
| Proyecto | [Contribuir](CONTRIBUTING.md), [licencia](LICENSE), [avisos](NOTICE) |
