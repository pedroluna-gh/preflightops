## ADDED Requirements

### Requirement: Adopción verificable

La distribución SHALL identificar la versión del código y preservar los contratos anteriores.

#### Scenario: Prueba antes de publicar

- **WHEN** se usa la guía de evaluación
- **THEN** el usuario puede distinguir la revisión fijada, la versión de la candidata y la release publicada

#### Scenario: Reversión

- **WHEN** se retira la importación opcional
- **THEN** el consumidor puede recuperar el flujo operativo previo sin migrar evidencia

### Requirement: Promoción protegida

La promoción MUST exigir CI satisfactoria, aprobación humana vigente del lock exacto y verificación de los artefactos.

#### Scenario: Revisión pendiente o lock modificado

- **WHEN** falta una decisión vigente o cambian los insumos de distribución
- **THEN** se bloquea la promoción hasta obtener una decisión actualizada

#### Scenario: Distribución publicada

- **WHEN** existe una release estable
- **THEN** la ficha pública, la revisión de la Action y los ejemplos se verifican de manera independiente
