# Operación en Railway

El bot se ejecuta como un servicio siempre activo, sin puerto público, con long
polling de Telegram, una réplica y un volumen SQLite montado en `/data`.

## Estado comprobado el 14 de diciembre de 2026

- plan Hobby;
- una réplica en `europe-west4`;
- imagen construida con `Dockerfile`;
- volumen de 5 GB, listo y montado en `/data`;
- política `ON_FAILURE`, hasta 10 reinicios;
- despliegue CLI del código de esta entrega en estado activo;
- la conexión posterior de GitHub intentó desplegar el `main` antiguo y falló;
  al integrar esta entrega, `main` ya incluirá el Dockerfile y la configuración.

El plan Hobby tiene un compromiso mínimo de 5 USD al mes e incluye 5 USD de
uso; el exceso se cobra aparte. La medición inicial del proyecto fue inferior a
un céntimo y aún no representa una semana completa. La titular declaró el 15 de
diciembre de 2026 que activó un límite de uso del workspace y conserva la
captura como evidencia.

Fuentes consultadas el 14 de diciembre de 2026:

- [precios de Railway](https://railway.com/pricing);
- [cómo se calcula la factura](https://docs.railway.com/pricing/understanding-your-bill);
- [referencia de despliegues](https://docs.railway.com/deployments/reference).

## Configuración del servicio

El bot de producción es `@MoranFamilyActivitiesBot`, con el nombre visible
`Family_activities`. Su token existe solo en la variable secreta
`TELEGRAM_BOT_TOKEN` de Railway: no se copia en el repositorio, comandos,
registros ni capturas. Rotar esa variable provoca un nuevo despliegue del
servicio.

Para verificar la identidad después de una rotación, llama al método `getMe` de
Telegram desde el entorno de Railway y muestra únicamente `id`, `username` y
`first_name`. El comando o script debe leer `TELEGRAM_BOT_TOKEN` del entorno sin
imprimirlo ni interpolarlo en una salida visible.

1. Conecta `maria-osi/family-culture-bot`, rama `main`.
2. Selecciona la región europea y conserva una sola réplica.
3. Monta un volumen en `/data`.
4. Crea `TELEGRAM_BOT_TOKEN`, `LLM_KEY_MASTER_KEY`, `CONTROLLER_CONTACT` y
   `DATABASE_PATH=/data/family-culture-bot.sqlite3`.
5. Si procede, crea `MAX_USERS`, `WEEKLY_SEND_TIME` y `GROQ_MODEL`.
6. Desactiva cualquier webhook del mismo bot: long polling y webhook no pueden
   consumir actualizaciones a la vez.
7. Configura el despliegue automático de `main` solo después de los checks de
   GitHub Actions.

No copies valores de Railway a Git, logs, capturas ni incidencias.

## Despliegue

`Dockerfile` instala el paquete y ejecuta `python -m family_culture_bot`.
`railway.toml` selecciona Dockerfile, una réplica y reinicio ante fallo. La
región y el volumen son recursos del proyecto y se verifican en Railway.

La imagen base está fijada por versión y digest. El entrypoint arranca como root
solo para ajustar el propietario del volumen, que Railway monta como root, y
baja inmediatamente al usuario `bot` antes de ejecutar Python. Por eso el
Dockerfile no puede terminar con `USER bot` sin romper el volumen.

## Comprobación posterior

Tras integrar en `main`:

1. comprueba que GitHub Actions queda verde;
2. abre el deployment y verifica Dockerfile, una réplica y región europea;
3. revisa que el volumen sigue montado y que el proceso está activo;
4. envía `/configuracion` y una pregunta desde una familia ya registrada;
5. reinicia o redespliega y repite la consulta para confirmar persistencia;
6. comprueba que no hay otro proceso o webhook usando el mismo token.

## Copias y restauración

Railway permite copias manuales y programadas de volúmenes. Para un volumen
SQLite no hay calendario por defecto; la titular declaró el 15 de diciembre de
2026 que decidió el suyo. Las copias diarias se conservan 6 días,
las semanales 27 y las mensuales 89 según la documentación consultada. Activa
solo el calendario que la titular haya decidido y registra la fecha de cada
restauración.

Al restaurar una copia, los datos bloqueados deben seguir fuera de uso. Ejecuta
el bot para aplicar migraciones y purgas, consulta `/exportar` desde los chats
de prueba y vuelve a aplicar cualquier solicitud de supresión posterior a la
fecha de la copia antes de reabrir el servicio. Si no puede garantizarse, no se
restaura esa copia.

La base también guarda el catálogo de actividades de las agendas, sin datos
personales. Tras restaurar una copia, el catálogo antiguo se sustituye en la
siguiente lectura correcta de cada agenda.

Fuente: [copias de volúmenes](https://docs.railway.com/volumes/backups),
consultada el 14 de diciembre de 2026.

## Registros e incidentes

El plan Hobby conserva logs 7 días. El código emite eventos técnicos sin
`chat_id`, texto de mensajes ni claves: `update_failed`,
`reply_delivery_failed`, `weekly_delivery_failed`,
`weekly_delivery_rejected` y `activity_catalog_failed`, que indica que no se
pudo guardar, leer o depurar el catálogo de actividades. Revisa despliegues
reiniciados, errores repetidos y fallos de descifrado o entrega.

Ante un incidente:

1. detén el servicio si seguir procesando aumenta el riesgo;
2. rota `TELEGRAM_BOT_TOKEN` o `LLM_KEY_MASTER_KEY` cuando corresponda;
3. conserva solo la evidencia técnica necesaria, sin copiar datos personales;
4. evalúa alcance y obligaciones de notificación: si hay riesgo para las
   familias, avisa a la Agencia Española de Protección de Datos en un máximo de
   72 horas y, si el riesgo es alto, a las familias afectadas; anota toda
   brecha en el registro de incidentes de la titular;
5. redespliega y verifica el flujo con una cuenta de prueba.

## Consumo de IA

Para ver el resumen de consumo de IA, abre una consola en el contenedor del
servicio en Railway y ejecuta:

```sh
docker-entrypoint.sh python -m family_culture_bot llm-usage --days 7
```

El entrypoint baja al usuario `bot` antes de lanzar Python. Ejecutado
directamente como `root`, SQLite podría crear ficheros de la base con `root`
como propietario y el bot dejaría de poder escribirlos. El comando solo
necesita `DATABASE_PATH`, que ya está en el entorno del servicio, y no arranca
un segundo consumidor de Telegram. Qué muestra y el rango de `--days` están en
[USAGE.md](USAGE.md#resumen-de-consumo-de-ia).

Si `llm-usage` muestra muchas llamadas sin precio, añade el precio de ese modelo
en `config/llm_prices.yml`, con su fuente y fecha, y redespliega. El nuevo
precio solo se aplica a las llamadas posteriores: el coste se estima al
registrar cada llamada.

Fuente: [retención de logs](https://docs.railway.com/observability/logs),
consultada el 14 de diciembre de 2026.
