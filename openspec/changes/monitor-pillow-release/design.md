## Context

El monitor de disponibilidad necesita red. El importador de seguridad conserva su operación local. GitHub ejecuta los horarios solo desde la rama predeterminada.

## Goals / Non-Goals

Mantener el horario de las 09:00 de Montevideo y poder repetir la consulta manualmente. La publicación de un archivo no certifica la corrección de la vulnerabilidad ni la compatibilidad de todas las plataformas.

## Decisions

| Alternativa | Ventaja | Límite |
| --- | --- | --- |
| Tarea local | Acceso al entorno de desarrollo | Depende del equipo |
| GitHub Actions | Runner independiente y registro verificable | Requiere flujo activo en la rama predeterminada |
| Servicio externo | Puede coordinar varios proyectos | Exige administrar acceso adicional |

Se elige GitHub Actions. La comprobación usa Python estándar sin instalar paquetes ni descargar el código del repositorio. Solo consulta metadatos de PyPI y escribe estados acotados. El resultado de una consulta fallida es indeterminado.

## Risks / Trade-offs

El horario admite retrasos, el servicio remoto puede fallar y los workflows programados públicos pueden desactivarse por inactividad. La confirmación de disponibilidad debe ir seguida por la validación del lock, inventario, tests y CI obligatoria en PreflightOps.

## Migration Plan

Probar el monitor y comprobar la ejecución en GitHub. Mantener el respaldo local mientras el horario remoto no esté activo. Deshabilitar el workflow para detener el monitoreo. No afecta al paquete.
