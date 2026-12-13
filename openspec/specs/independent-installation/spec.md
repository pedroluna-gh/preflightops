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
