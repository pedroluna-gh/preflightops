## Why

Una ruta configurada pero ausente puede reducir el riesgo comunicado. Un inventario compartido puede acreditar monitores ajenos. Dos fallos de la misma regla pueden impedir emitir un contrato. Los tres problemas comprometen la trazabilidad de lo evaluado.

## What Changes

- Rechazar entradas explícitas ausentes y estados de ejecución imprevistos antes de comunicar éxito.
- Mostrar el alcance que se pudo evaluar y distinguir la detección automática de la evidencia utilizada.
- Limitar la acreditación de monitoreo al cambio y preservar cada instancia de un hallazgo repetido.

## Capabilities

### New Capabilities

- `assessment-coverage`: Identificar controles ejecutados, ausentes o indeterminados y conservar sus hallazgos.

## Impact

Se mantienen las salidas anteriores y el esquema de contrato v1. Se endurece la validación de entradas solicitadas y del inventario de monitoreo. Sin nuevas conexiones, persistencia, envíos ni decisión humana automática. No cambia en esta etapa la política de revisión por criticidad. Para volver atrás, restaurar la revisión anterior y mantener revisión manual de los casos afectados.
