<!-- setup-compliance sha256=11d56a9502bd873a84b83bf97406e50673a1bb126c6f5897123a72aeff278123 -->
# Clasificación según el AI Act

Reglamento (UE) 2024/1689, CELEX 32024R1689. Fecha: 2026-12-04.

## Sistema evaluado

- **Descripción:** el bot de Telegram busca, filtra y ordena actividades culturales infantiles. El resumen semanal y las respuestas del chat se componen con plantillas. El chat interpreta las preguntas primero con reglas locales fijas, sin sistema de IA. Si la familia configura Groq, OpenAI, Claude o Gemini, el modelo elegido interpreta las preguntas en las que el intérprete local pide aclarar la zona o la fecha. La clasificación evalúa ese uso y la redacción opcional de explicaciones breves a partir de resultados normalizados, prevista para otra entrega.
- **Rol de la persona responsable:** proveedora y responsable del despliegue del bot integrado. Groq, OpenAI, Anthropic o Google proporciona el modelo de terceros que elige cada familia.

Fuente: docs/USAGE.md; docs/CONFIGURATION.md; docs/ROADMAP.md; config/search_policy.yml; entrevista

## Categoría propuesta

- **Categoría:** riesgo limitado.
- **Motivo:** el sistema no encaja en una práctica prohibida ni en los casos de alto riesgo, pero interactúa directamente con personas y genera texto mediante IA.
- **Artículos y anexos:** Reglamento (UE) 2024/1689, arts. 5, 6 y 50.1-2; anexo III.

Fuente: entrevista

## Recorrido de la clasificación

| Paso | Pregunta | Respuesta | Artículo |
| --- | --- | --- | --- |
| 1 | Prácticas prohibidas | No usa manipulación perjudicial, puntuación de personas, biometría, reconocimiento de emociones ni las demás prácticas enumeradas. | art. 5 |
| 2 | Producto del anexo I | No es un producto regulado ni un componente de seguridad sujeto a evaluación de conformidad de terceros. | art. 6.1, anexo I |
| 3 | Ámbito del anexo III | No decide sobre educación, empleo, servicios esenciales, justicia, migración, infraestructuras críticas, biometría ni cumplimiento del Derecho. | art. 6.2, anexo III |
| 4 | Excepciones | No aplica porque el sistema no entra en un caso del anexo III. | arts. 6.3 y 6.4 |
| 5 | Transparencia | Con un proveedor de IA configurado, el chat interpreta algunas preguntas de las familias mediante IA. La redacción prevista podrá generar explicaciones sintéticas en texto. | arts. 50.1 y 50.2 |

Fuente: docs/USAGE.md; docs/CONFIGURATION.md; docs/ROADMAP.md; docs/CONSTITUTION.md, secciones «Objetivo» y «Alcance»; entrevista

## Obligaciones asociadas

- El sistema debe informar de forma clara y accesible, como máximo en la primera interacción, de que usa IA para generar parte de sus respuestas.
- El proveedor debe revisar si las salidas sintéticas necesitan una marca legible por máquina y aplicar una solución técnicamente adecuada cuando corresponda.
- La información sobre el uso de IA debe distinguirse del contenido de la recomendación.
- Las obligaciones deben revisarse de nuevo si cambia el uso previsto o el papel del proyecto en la cadena de suministro.

Fuente: Reglamento (UE) 2024/1689, arts. 50.1, 50.2, 50.5 y 50.6

En la interpretación, cada respuesta construida a partir de los campos normalizados del proveedor (fichas, sin coincidencias, agenda vacía, fallo de la agenda o petición de aclaración) termina con una línea fija, separada del contenido, que avisa de que la pregunta se interpretó con un modelo de IA. Las respuestas que usan solo reglas locales no la llevan. La interpretación no lleva marcado legible por máquina. El alta informa del proveedor elegido antes del consentimiento y de la clave; la activación exige las comprobaciones de la [DPIA](dpia.md#railway-proveedores-de-ia-y-transferencias-internacionales).

**Decisión sobre el marcado legible por máquina (15 de diciembre de 2026).** La redacción generativa prevista no se activa en este piloto: todas las respuestas se componen con plantillas a partir de campos normalizados, y el modelo solo extrae zona y fecha, sin generar texto que se muestre a la familia. Por eso no se aplica marcado legible por máquina ahora. Activar la redacción generativa exige, antes, aplicar una solución de marcado técnicamente adecuada (art. 50.2) o documentar por qué no procede, y repetir esta clasificación. Hasta entonces la línea visible de aviso de IA del apartado anterior es la única medida de transparencia. Decisión orientativa, no asesoramiento jurídico.

## Siguiente revisión

Se repetirá la clasificación si el sistema empieza a puntuar o perfilar personas, toma decisiones sobre acceso a servicios, añade biometría o reconocimiento de emociones, genera audio, imágenes o vídeo, se publica en otro contexto o cambia de proveedor o modelo.

Fuente: entrevista

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
