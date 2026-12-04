## Why

La etapa 16 verificó el comportamiento técnico de PreflightOps. La precisión de las
recomendaciones y el costo de revisión siguen sin medirse en cambios reales. Quien
opera un piloto necesita definir la población y los umbrales antes de ver los resultados.

## What Changes

- Un protocolo de observación con línea base histórica, muestra estratificada, seguimiento
  de resultados y revisión humana. Incluye la definición del tablero, la decisión de
  avanzar o detenerse y una plantilla para registrar lo observado.
- Un schema versionado para validar localmente los registros minimizados antes de
  analizarlos. Las pruebas usan exclusivamente observaciones sintéticas.

## Capabilities

### New Capabilities

- `advisory-pilot`: recolectar y evaluar evidencia autorizada de un piloto en observación.

### Modified Capabilities

Ninguna.

## Impact

El operador elige participar y conserva la custodia de los registros. El proyecto publica
el protocolo y el schema. La implementación, los reportes existentes y los permisos del
producto continúan siendo compatibles. La comparación de opciones se registra en
`design.md`. Para abandonar el piloto se detiene la captura y se aplica la retención
acordada con los participantes.
