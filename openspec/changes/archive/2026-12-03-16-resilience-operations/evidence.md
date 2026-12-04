# Verificación del cambio de resiliencia operativa

El [PR #58](https://github.com/pedroluna-gh/preflightops/pull/58) incorpora los límites de espera del proveedor, la telemetría local y la sonda de recuperación. La revisión de implementación comprobada es `f614dd06d38f36f1744abc086f7016080c8a7d44`.

| Verificación de GitHub Actions | Trabajos aprobados |
| --- | --- |
| [CI](https://github.com/pedroluna-gh/preflightops/actions/runs/47234970317) | 11 de 11. Calidad, matriz de plataformas y Python, auditorías de dependencias, contrato de Action y control requerido |
| [Security](https://github.com/pedroluna-gh/preflightops/actions/runs/47234970356) | 2 de 2. CodeQL y revisión de dependencias |
| [Fuzzing](https://github.com/pedroluna-gh/preflightops/actions/runs/47234970819) | 1 de 1. ClusterFuzzLite |

La [verificación local y operativa](../../../../docs/STAGE16_VERIFICATION.md) conserva los resultados de las 1.260 pruebas, la cobertura, la sonda de 100 evaluaciones y los hashes de los dos paquetes reproducibles. Antes del archivo, OpenSpec validó el cambio y 11 especificaciones vigentes en modo estricto. Los cinco archivos de la propuesta activa, la especificación del contrato de proveedores y el informe de verificación coincidían con los objetos publicados en la revisión indicada.

Tras el archivo, `openspec validate --all --strict` validó las 12 especificaciones vigentes. La comprobación de tareas archivadas validó la etapa 16. Su barrido histórico sigue señalando una casilla pendiente en cada una de las etapas 12 a 15, observadas también antes de esta revisión.

Este archivo promueve los requisitos de resiliencia y actualiza el ciclo de vida del contrato de proveedores. Antes de fusionar, el PR debe conservar sus controles verdes en la revisión que incluya el archivo y las actualizaciones de seguridad de la rama base. Los resultados de esa revisión y de la fusión se consultan en el PR.

El límite temporal del proveedor es cooperativo. La sonda utiliza datos sintéticos. Sigue pendiente medir el objetivo del 99,9 % durante 30 días con al menos 1.000 ejecuciones clasificadas. Para recuperar el comportamiento anterior, desactivar `--telemetry-output` o revertir la etapa en un PR verificado y conservar las correcciones de dependencias y flujos de CI. El [runbook operativo](../../../../docs/OPERATIONS_RUNBOOK.md) describe la recuperación por versión e inputs conservados.
