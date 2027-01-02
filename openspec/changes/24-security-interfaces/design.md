## Context

La clasificación de la etapa 23 puede necesitar revisión incluso cuando el cambio operativo sea de bajo riesgo. El filtrado de resultados pertenece al importador.

## Goals / Non-Goals

Ofrecer un resumen local verificable y una señal útil en CI. Quedan fuera la ejecución de herramientas, el acceso a alertas remotas y la aprobación de despliegues.

## Decisions

Se descarta modificar risk-report-v1 porque cambiaría los consumidores existentes. Un comando dedicado y una entrada de manifiesto conservan una única implementación de severidad. Los colectores remotos agregarían permisos sin garantizar la completitud del análisis.

La CLI crea un archivo privado nuevo y escribe tres etiquetas acotadas. La Action mantiene los resultados operativos y aplica una condición adicional de seguridad. El umbral de riesgo operativo no permite omitir la revisión de seguridad solicitada.

## Risks / Trade-offs

Un archivo desactualizado puede parecer completo. El productor debe validar procedencia, revisión y alcance, y reservar una carpeta privada por evaluación. Un resultado limpio solo describe las fuentes declaradas. El resumen no registra una autorización humana.

## Migration Plan

Usar primero ejemplos sintéticos. Mantener separado el envío externo. Retirar el parámetro opcional o volver a la referencia anterior para recuperar el comportamiento previo sin migrar datos.
