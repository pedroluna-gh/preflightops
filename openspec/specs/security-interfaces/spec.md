# security-interfaces

## Purpose

Ofrecer el mismo resumen local y acotado a operadores de CLI y usuarios de GitHub Actions.

## Requirements

### Requirement: Comando de seguridad local

La CLI SHALL resumir en un archivo nuevo reportes locales de las cinco fuentes admitidas sin ejecutar productores ni publicar entradas.

#### Scenario: Evidencia válida y completa sin hallazgos

- **WHEN** las fuentes declaradas se importan sin hallazgos
- **THEN** la CLI devuelve 0 con NONE, COMPLETE y NO_FINDINGS sin emitir una decisión humana

#### Scenario: Hallazgos o incertidumbre

- **WHEN** una fuente está incompleta o informa hallazgos
- **THEN** la CLI devuelve 1 y una recomendación REVIEW o BLOCK, preservando un crítico conocido

#### Scenario: Error de entrada o escritura

- **WHEN** el manifiesto no es utilizable o el destino no es seguro
- **THEN** la CLI devuelve 2 con un mensaje acotado y sin sobrescribir archivos

### Requirement: Contrato aditivo de Action

La Action SHALL aceptar security-manifest de forma opcional y separar la recomendación de seguridad del riesgo operativo.

#### Scenario: Flujo anterior

- **WHEN** no se solicita importar evidencia
- **THEN** se conserva el comportamiento operativo anterior

#### Scenario: Incertidumbre con riesgo operativo bajo

- **WHEN** una fuente solicitada falla y el cambio operativo está bajo el umbral
- **THEN** el resultado requiere intervención y el job no queda aprobado por el umbral operativo

#### Scenario: Destinos incompatibles

- **WHEN** se combina la evaluación de seguridad con observación privada o envío externo en el mismo paso
- **THEN** se rechaza la configuración antes de publicar evidencia
