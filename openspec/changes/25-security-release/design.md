## Context

El commit de una release no puede referenciar su propio SHA en el README. La etiqueta y la ficha pública se habilitan en momentos distintos.

## Goals / Non-Goals

Demostrar la instalación desde cero y facilitar una adopción reversible. Quedan fuera la redistribución de dependencias, el acceso a productores y cualquier aprobación implícita.

## Decisions

Una etiqueta flotante no identifica el código probado. Usar el SHA verificado de integración en los ejemplos de evaluación y, tras publicar, fijar el SHA real en un PR documental. La guía debe distinguir el pin de integración y la versión del paquete. Mantener controles de CI, procedencia y revisión de licencias independientes.

## Risks / Trade-offs

El entorno de cada consumidor puede resolver otras dependencias. El muestreo y las listas de componentes no prueban la licencia de cada binario. Si cambia el lock o el alcance, repetir la revisión antes de promover.

## Migration Plan

Conservar la ruta operativa sin manifiesto. Probar primero con las cinco fuentes sintéticas. Ante una regresión retirar la entrada nueva y volver al SHA verificado de v0.5.0, revisando dependencias antes de restaurar una UI opcional. No mover etiquetas.
