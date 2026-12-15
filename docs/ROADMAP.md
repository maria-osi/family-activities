# Hoja de ruta de Family Culture Bot

## Entregado

- catálogo de actividades municipales y de bibliotecas;
- catálogo persistente en SQLite, actualizado en cada lectura correcta y usado
  cuando una agenda falla;
- filtros por fecha, zona, distancia y franja de edad;
- preguntas en lenguaje natural con intérprete local y Groq, OpenAI, Claude o
  Gemini opcionales;
- alta multiusuario con consentimientos separados;
- perfiles, claves cifradas e historial aislados por familia;
- `/privacidad`, `/perfil`, `/clave` y `/borrar`;
- envío semanal por familia en `Europe/Madrid`;
- SQLite con migraciones, retención y datos bloqueados;
- contenedor, GitHub Actions y despliegue en Railway con volumen europeo.

## Cierre operativo de la entrega en la nube

- observar una semana completa de consumo y confirmar el límite mensual;
- configurar un límite de uso del workspace;
- decidir y probar el calendario de copias del volumen;
- comprobar dos familias reales y un redespliegue desde `main`;
- revisar con asesoría la base del plazo de tres años si cambia la normativa o
  la finalidad de conservación;
- revisar periódicamente los DPA, mecanismos de transferencia y subencargados de
  Railway y de los proveedores de IA habilitados.

## Siguientes entregas

1. Más fuentes culturales con el mismo contrato verificable.
2. Alertas operativas sin datos personales.
3. Exportación estructurada para portabilidad y flujo de limitación/oposición.
4. Evaluación de calidad continua para interpretación y recomendaciones.

Cada entrega mantiene separación por familia, minimización de datos, enlaces
verificables y degradación local cuando un tercero falla.
