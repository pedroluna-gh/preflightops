## Why

Un nivel operativo bajo puede coexistir con hallazgos críticos. Los equipos necesitan incorporar resultados de sus herramientas sin compartir código, secretos o tokens.

## What Changes

- Contratos aditivos para consumir evidencia de CodeQL, Dependabot, Trivy, Gitleaks y otros emisores SARIF.
- Núcleo offline, determinista y de solo lectura. Se preservan los contratos operativos.
- CLI, Action y adopción se reservan para la segunda etapa con CI verde.

## Capabilities

### New Capabilities

- `security-evidence` — normalización limitada y evaluación por fuente.

### Modified Capabilities

Ninguna.

## Impact

Sin dependencias o permisos adicionales. La auditoría previa identificó dos avisos de Docutils 0.23 en el entorno de calidad. Actualizarlo a 0.23.2 exige renovar la revisión de licencias. Retirar el importador revierte la etapa sin migración de datos y permite conservar la actualización de seguridad.
