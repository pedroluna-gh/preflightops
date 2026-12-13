## Context

Se distribuye una versión de evaluación por revisión de código. La aceptación del paquete, sus excepciones y el despliegue corresponden a autoridades distintas del consumidor.

## Decisions

- Distinguir la versión de desarrollo de la última release sin crear etiquetas ni publicar binarios.
- Mantener el flujo conectado separado de la preparación para un entorno sin red. Validar hashes, identidad y archivos antes de instalar.
- Usar únicamente metadatos mínimos para generar un borrador de cambio. Pedir confirmación explícita para lo que falte.
- Preparar el inventario con evidencia local. Cualquier licencia por resolver queda visible.

## Rollback

Deshabilitar la invocación, restaurar el SHA y entorno anteriores del consumidor, conciliar el inventario y descartar los borradores no autorizados. Conservar el control humano.
