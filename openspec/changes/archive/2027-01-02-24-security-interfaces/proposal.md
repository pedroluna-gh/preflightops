## Why

Quien opera una entrega necesita leer reportes ya producidos y distinguir evidencia incompleta de un análisis sin hallazgos. La etapa 23 verificó el importador en main.

## What Changes

- Exponer el importador local por un comando específico y una entrada opcional de la Action.
- Mantener salidas y estados de seguridad separados de los operativos. Conservar el comportamiento previo cuando se omite la entrada.
- Proveer un ejemplo sintético para reproducir la clasificación sin red.

## Capabilities

### New Capabilities

- `security-interfaces` — evaluación explícita en CLI y Action.

### Modified Capabilities

Ninguna.

## Impact

Sin dependencias, permisos ni servicios nuevos. Los flujos que optan por evaluar seguridad deben revisar también sus resultados. La preparación de versión y la publicación requieren controles posteriores.
