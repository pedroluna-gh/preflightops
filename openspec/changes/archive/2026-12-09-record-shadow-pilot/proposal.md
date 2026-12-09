## Why

El protocolo del piloto define qué medir. Al primer participante le falta un recorrido para registrar un cambio autorizado, conservar la etiqueta ciega y anotar qué ocurrió después del despliegue.

## What Changes

- Incorporar un registro voluntario accesible por terminal o desde una sesión personal de la aplicación en loopback.
- Explicar el recorrido desde una evaluación o un workflow de GitHub Actions hasta el registro privado. Publicar el procedimiento y el alcance de la revisión de diciembre en el README y en la página del proyecto.

## Capabilities

### Modified Capabilities

- `advisory-pilot`: registrar y retirar observaciones privadas para el contrato de análisis v1.

## Impact

El custodio controla los datos, la retención y el acceso al archivo local. El cambio es aditivo para la evaluación, la Action y los informes. Se excluyen la recolección central, la inscripción automática, una nueva release y cualquier decisión sobre el despliegue. Para volver al flujo anterior se deja de recoger observaciones y se aplica la retención consentida.
