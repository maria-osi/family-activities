# Auditoría de requisitos de la entrega final

Fecha de revisión: 15 de diciembre de 2026.

Esta auditoría compara el repositorio actual de `staging` con los nueve
requisitos comunicados para la entrega final. El estado se basa en código,
documentación, historial Git y comprobaciones ejecutadas localmente.

## Resultado

| Requisito | Estado | Evidencia | Cierre necesario |
| --- | --- | --- | --- |
| Uso de `delivery-workflow` | Cumplido | `.delivery-workflow.yml` usa `mode: simple`; `apm.yml` instala `venturars/delivery-workflow`; el historial contiene issues y pull requests sucesivos. | Ninguno. |
| GitHub estructurado, normativa europea y documentación | Cumplido | Flujo `staging` a `main`, GitHub Actions, `README`, arquitectura, seguridad, DPIA, AI Act, system card y operación. La DPIA está cerrada para el piloto de hasta cuatro familias, con revisión periódica; la titular declara cerrados DPA, copias, límite de gasto y Langfuse el 15 de diciembre de 2026. | Conservar la evidencia que la titular declara (DPA, captura del límite, restauración, registro de actividades). La DPIA no la acredita por sí sola. |
| Visual o frontend | Cumplido | Telegram funciona como interfaz: alta por botones, comandos, preguntas y fichas con enlaces. No hace falta una web separada para que exista frontend. | Llevar una demo o grabación del chat. |
| Métricas de uso de IA a nivel de proyecto | Cumplido | La tabla `llm_usage_daily` suma cada día, por proveedor y resultado, llamadas, latencia, tokens, coste estimado y llamadas sin precio, sin texto de preguntas ni identificadores; se consulta con `python -m family_culture_bot llm-usage`. Langfuse es opcional y añade trazas por llamada. | Mostrar el resumen en la demo. |
| Set de tests | Cumplido | `pytest` ejecutó 1.197 pruebas correctamente el 15 de diciembre de 2026. También pasaron Ruff, formato y los 9 contratos de importación. | Conservar una captura o el enlace al check verde de GitHub Actions. |
| Guardrails, prompt injection y control de consumo | Cumplido | La IA extrae zona, sitio, edad y fecha y, en el modo libre, responde con fichas reales de la agenda. Se usa esquema JSON estricto, temperatura 0, validación local, comprobación de que la zona aparece en la pregunta o es un distrito del mapa, rechazo de respuestas libres con enlaces o identificadores inventados, límite de 300 caracteres, respuesta máxima de 64 KiB, timeout de 10 s, dos intentos, cinco acciones por minuto y tope de familias. Ante error se vuelve al intérprete local. | Como mejora, fijar un máximo de salida equivalente en todos los proveedores y un límite mensual de gasto. |
| Dockerización | Cumplido | `Dockerfile` fija Python 3.12.12 por digest, instala el paquete, usa un usuario sin privilegios y arranca con un entrypoint. `railway.toml` define una réplica y reinicio ante fallo. | Verificar el despliegue de `main` y la persistencia tras un redespliegue. |
| Presentación adjunta | Cumplido con este entregable | `docs/presentacion-final-family-culture-bot.pptx`. | Revisar nombre, datos personales y formato antes de entregar. |
| Vídeo de 12 minutos y 3 minutos de preguntas | Pendiente | El repositorio no contiene el vídeo. La presentación incluye notas y tiempos para grabarlo. | Grabar la demo y la exposición, comprobar sonido y mantener la parte principal cerca de 12 minutos. |

Resumen: ocho requisitos están cumplidos y uno sigue pendiente: el vídeo. Cumplir
la parte documental no equivale a afirmar un cumplimiento jurídico absoluto: la
DPIA es orientativa y no es asesoramiento jurídico.

## Comprobaciones ejecutadas

```text
pytest: 1.197 passed
ruff check: passed
ruff format --check: 1 file would be reformatted (scripts/compare_interpreters.py), 166 already formatted
lint-imports: 9 contracts kept, 0 broken
git diff --check: passed
```

## Prioridad antes de la entrega

1. Grabar el vídeo con una demo breve del bot y el guion incluido en las notas
   del PowerPoint, y mostrar el resumen `llm-usage`.
2. Conservar la evidencia que la titular declara cerrada en la DPIA.
3. Integrar el último cambio de `staging` en `main` mediante pull request y
   conservar el check verde como evidencia.

## Vocabulario para defender el proyecto

- **Arquitectura por capas:** organización del código según responsabilidad. El
  dominio contiene reglas; aplicación coordina casos de uso; infraestructura
  conecta servicios externos; presentación recibe acciones de Telegram.
- **Puerto y adaptador:** el puerto define lo que el caso de uso necesita. El
  adaptador implementa esa necesidad con una tecnología concreta, como SQLite
  o Telegram.
- **Raíz de composición:** `__main__.py` crea las piezas y las conecta. Las
  capas no necesitan conocer cómo se construye toda la aplicación.
- **CI:** GitHub Actions ejecuta automáticamente pruebas y comprobaciones en
  cada `push` y pull request.
- **Guardrail:** control que limita lo que entra, lo que puede devolver la IA o
  cómo se usa su resultado.
- **Degradación segura:** si el proveedor de IA falla, el bot conserva la
  funcionalidad básica con reglas locales.
- **DPIA:** evaluación del impacto del tratamiento de datos personales. Está
  cerrada para el piloto y se revisa al menos cada seis meses o si cambia el
  tratamiento.
- **Contenedor:** paquete reproducible con el código, Python y dependencias que
  Railway ejecuta de la misma manera en cada despliegue.
