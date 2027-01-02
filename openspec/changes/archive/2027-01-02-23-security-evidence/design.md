## Context

El productor de evidencia controla la revisión analizada y la ejecución completa. Un fichero vacío, un fallo o una exportación parcial no justifican una evaluación limpia.

## Goals / Non-Goals

Importar localmente evidencia acotada. Quedan fuera la ejecución de escáneres, el acceso a repositorios, la verificación de autenticidad y las decisiones humanas.

## Decisions

| Diseño | Ventaja | Coste |
| --- | --- | --- |
| Conservador, solo SARIF | Menos adaptadores | Excluye alertas nativas |
| Balanceado, manifiesto local y adaptadores por formato | Sin secretos ni red, admite reportes existentes | Exige procedencia confiable |
| Enterprise, colectores remotos | Recolección central | Credenciales y disponibilidad adicionales |

Se elige el balanceado. Cada productor declara estado y completitud. Se descartan textos, identificadores originales, rutas y payloads. El resumen representa observaciones por fuente, sin deduplicación entre emisores. El nivel conocido máximo se conserva aun con cobertura parcial.

## Risks / Trade-offs

Un manifiesto falseado, desactualizado o que omite una fuente puede ser engañoso. Generarlo en un paso confiable para la revisión evaluada y proteger la selección de fuentes. Las reglas de normalización no prueban explotabilidad. El presupuesto de 8 MiB por informe puede exigir reducir el alcance en origen y declarar evidencia incompleta.

## Migration Plan

Etapa aditiva sin activar integraciones por defecto. Revertir la revisión de la rama para retirar el núcleo. No se modifican datos externos.
