# independent-installation

## Purpose

Permitir una instalación de evaluación verificable con permisos mínimos, inventario de licencias y recuperación ensayable.

## Requirements

### Requirement: Instalación controlada

El consumidor SHALL poder comprobar la integridad de una distribución local y evaluar sin credenciales de publicación.

#### Scenario: Archivos alterados

- **WHEN** cambie un archivo o falte un componente del conjunto aprobado
- **THEN** se rechaza la instalación antes de ejecutar el evaluador

#### Scenario: Licencia pendiente

- **WHEN** el inventario esté disponible pero falte aprobación vigente
- **THEN** la publicación permanece bloqueada sin perder la capacidad de ensayar

### Requirement: Consumo de sólo lectura

El consumidor SHALL poder seleccionar la revisión y reutilizar datos del cambio sin inventar controles.

#### Scenario: Revisión provisional

- **WHEN** falten datos del plan de validación y recuperación
- **THEN** el borrador identifica la ausencia y no acredita controles inexistentes

#### Scenario: Retirada

- **WHEN** se retire el flujo de evaluación
- **THEN** se conserva la decisión humana y se puede restaurar la revisión aprobada anterior

### Requirement: Ejemplos de Marketplace y evaluación

La documentación SHALL identificar la versión publicada antes de presentar la compilación en evaluación y fijar una revisión inmutable por canal.

#### Scenario: Instalación desde Marketplace

- **WHEN** un consumidor copie el primer flujo del README
- **THEN** ejecutará la Action publicada con entradas compatibles, permisos de lectura y sin secretos de integración

#### Scenario: Evaluación de una revisión nueva

- **WHEN** se actualicen las referencias del flujo de evaluación, la guía, la aplicación local o la CLI
- **THEN** los ejemplos de evaluación apuntarán a la misma revisión y seguirán identificados como pendientes de publicación
