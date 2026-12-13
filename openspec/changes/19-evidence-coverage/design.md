## Context

La Action pasa parámetros al CLI, que infiere parte del alcance del manifiesto. El motor v1 aporta hallazgos al adaptador de Assessment Contract. Ninguna capa debe acreditar controles con evidencia que no utilizó.

## Goals / Non-Goals

Cerrar los tres hallazgos de cobertura en la primera etapa de adopción. Conservar entradas realmente opcionales, firmas de las API y separación entre recomendación y decisión. No ampliar las integraciones externas ni publicar una versión.

## Decisions

| Diseño | Alcance | Coste |
| --- | --- | --- |
| Conservador | Advertir en los logs | El consumidor todavía puede confundir omisión con éxito |
| Balanceado | Validar solicitudes explícitas, declarar alcance y asignar instancias deterministas | Algunos inventarios deben declarar sus referencias |
| Enterprise | Inventario central con identidad de recursos y supervisión remota | Requiere servicios, permisos y datos adicionales |

Elegimos el balanceado. Un parámetro ausente por elección sigue siendo opcional. El error de entrada tiene prioridad sobre el umbral de riesgo. Los metadatos de cobertura no contienen rutas ni contenido de archivos. El análisis local sigue sin requerir red.

La política cuenta sólo referencias únicas habilitadas del cambio. Los atributos de ámbito presentes restringen la coincidencia. El inventario legado con identificadores únicos se vincula por referencia explícita. La integridad de los identificadores depende del propietario del inventario.

El adaptador conserva las identidades simples. En colisiones se ordenan instancias por proyecciones acotadas con multiplicidad. El kernel sigue rechazando identificadores de control duplicados en una entrada nativa. Un alcance indeterminado impide recomendar avance.

## Risks / Trade-offs

El endurecimiento puede detener flujos que dependían de archivos inexistentes. Retirar las rutas no utilizadas, declarar monitores habilitados y comparar evaluaciones antes de adoptar. Una detección incompleta necesita supervisión humana. No sustituir un resultado histórico ni reusar su firma con otro contenido.

## Migration Plan

Probar primero sobre ejemplos con integraciones desactivadas. Ante regresión, retirar el paso nuevo, restaurar la revisión previa y verificar manualmente los archivos y monitores. Mantener los informes anteriores y su contexto de evaluación.
