## Why

La revisión diaria de la corrección de Pillow debe poder ejecutarse con la laptop apagada. La disponibilidad de la versión permite retomar la actualización de PreflightOps.

## What Changes

Comprobar en un runner de GitHub la publicación exacta de Pillow 13.1.0 y registrar el resultado. No se instalan paquetes ni se cambia el lock o la política de CI.

## Capabilities

### New Capabilities

- `pillow-release-watch` — comprobar disponibilidad y distinguir errores.

### Modified Capabilities

Ninguna.

## Impact

Flujo operativo independiente del motor y de la etapa 23. Sin cambios en la evaluación, en el PR de producto ni en la distribución. Se revierte deshabilitando el flujo.
