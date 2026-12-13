## Why

El informe habitual de riesgo no sirve por sí solo como primera señal del piloto. Si el revisor ya vio la recomendación se pierde el cegamiento. La evaluación debe diferenciar la exposición del cambio de una corrección pendiente y vincular los informes con la misma ejecución.

## What Changes

- Emitir el contrato en el CLI y la Action bajo solicitud explícita y conservar el informe anterior.
- Vincular la evidencia a la evaluación y separar publicación de evaluación y firma.
- Expresar el significado de confianza y la diferencia entre contexto y controles fallidos.
- Medir utilidad del piloto con agregados privados, incluyendo abstenciones, seguimiento y coste.

## Capabilities

### New Capabilities

- `first-assessment`: Primera evaluación y entrega verificable al proceso de decisión humana.

## Impact

El CLI, la Action, los informes y el registro local adquieren opciones explícitas. Los formatos existentes se conservan. No se incorporan destinos automáticos ni datos reales. Reversión mediante retirada de las opciones nuevas y vuelta a la versión anterior con custodia de las observaciones autorizadas.
